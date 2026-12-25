#!/usr/bin/env bash
# Restauration à un instant dans un environnement ISOLÉ (réseau interne, aucun processus applicatif).
#
#   restaurer-instant.sh <nevarys-base-….tar.gz[.gpg]> <dossier des journaux copiés> ["AAAA-MM-JJ HH:MM:SS+00"]
#
# Sans instant : rejoue tous les journaux disponibles. L'application à la production reste une décision manuelle
# (RUNBOOK.md § Sinistre) : ce script n'écrit jamais dans la base en service.
source "$(dirname "$0")/lib.sh"

BASE="${1:-}"; JOURNAUX="${2:-}"; INSTANT="${3:-}"
[[ -f "$BASE" && -d "$JOURNAUX" ]] || echec "usage : $0 <base .tar.gz[.gpg]> <dossier des journaux> [instant]"
[[ -z "$INSTANT" || "$INSTANT" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}\ [0-9:.]+\+00$ ]] || echec "instant attendu : AAAA-MM-JJ HH:MM:SS+00"
PROJET="nevarys-instant-$(date -u +%Y%m%d%H%M%S)"
IMAGE_PG="${POSTGRES_IMAGE:-postgres:17-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325}"
TRAVAIL="$(mktemp -d)"
# Base et journaux sont déchiffrés dans TRAVAIL : effacés à la fin, réussite ou échec. L'environnement isolé (qui
# contient la base) n'est gardé qu'en cas de réussite ; « cree » évite d'effacer des ressources d'un autre essai.
cree=non; reussite=non
nettoyer() {
  rm -rf "$TRAVAIL"
  [[ "$cree" == oui && "$reussite" != oui ]] || return 0
  docker rm -f "${PROJET}-db" >/dev/null 2>&1 || true
  docker volume rm "${PROJET}_pgdata" >/dev/null 2>&1 || true
  docker network rm "${PROJET}_isole" >/dev/null 2>&1 || true
  journal "environnement isolé « ${PROJET} » effacé (restauration non aboutie)."
}
trap nettoyer EXIT
debut=$(date +%s)
etape() { journal "[$(( $(date +%s) - debut )) s] $*"; }

# 1. Intégrité, déchiffrement des journaux et de la base.
if [[ -f "$BASE.json" ]]; then
  attendu="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$BASE.json")"
  [[ "$(sha256sum "$BASE" | cut -d' ' -f1)" == "$attendu" ]] || echec "empreinte SHA-256 différente du manifeste"
fi
mkdir -p "$TRAVAIL/wal"
cp "$BASE" "$TRAVAIL/"
BASE="$(dechiffrer "$TRAVAIL/$(basename "$BASE")")"
for f in "$JOURNAUX"/*.gz "$JOURNAUX"/*.gz.gpg; do
  [[ -e "$f" ]] || continue
  cp "$f" "$TRAVAIL/wal/"
  dechiffrer "$TRAVAIL/wal/$(basename "$f")" >/dev/null
done
# PostgreSQL prend un journal illisible ou absent pour la fin des archives et démarre quand même : données perdues
# sans erreur. On refuse avant : intégrité de chaque journal, puis suite sans trou depuis le début de la base.
for f in "$TRAVAIL"/wal/*.gz; do
  [[ -e "$f" ]] || continue
  gzip -t "$f" 2>/dev/null || echec "journal corrompu : $(basename "$f")"
done
python3 -I - "$BASE" "$TRAVAIL/wal" <<'PY' || echec "journaux incomplets : restauration refusée"
import re
import sys
import tarfile
from pathlib import Path

with tarfile.open(sys.argv[1]) as archive:
    dans_la_base = [Path(n).name for n in archive.getnames()]
    etiquette = archive.extractfile("backup_label").read().decode()
debut = re.search(r"\(file ([0-9A-F]{24})\)", etiquette).group(1)
journaux = [p.name.removesuffix(".gz") for p in Path(sys.argv[2]).glob("*.gz")]
# Segments de 16 Mio (défaut) de la chronologie de la base : 256 par unité de poids fort.
presents = {
    int(n[8:16], 16) * 256 + int(n[16:], 16)
    for n in dans_la_base + journaux
    if re.fullmatch(r"[0-9A-F]{24}", n) and n[:8] == debut[:8]
}
depart = int(debut[8:16], 16) * 256 + int(debut[16:], 16)
trous = [r for r in range(depart, max(presents, default=depart) + 1) if r not in presents]
if trous:
    sys.exit(f"{len(trous)} journal(aux) manquant(s) après le début de la base, à partir du segment n° {trous[0]}")
PY
chmod -R a+rX "$TRAVAIL/wal"
etape "base et journaux récupérés, journaux complets"

# 2. Base isolée : extraction puis consigne de récupération.
docker volume inspect "${PROJET}_pgdata" >/dev/null 2>&1 && echec "volume ${PROJET}_pgdata déjà présent"
cree=oui
docker network create --internal "${PROJET}_isole" >/dev/null
docker volume create "${PROJET}_pgdata" >/dev/null
docker run --rm -i -v "${PROJET}_pgdata:/var/lib/postgresql/data" "$IMAGE_PG" sh -ec \
  'tar -xzf - -C /var/lib/postgresql/data && chown -R postgres:postgres /var/lib/postgresql/data && chmod 700 /var/lib/postgresql/data' < "$BASE"
docker run --rm -i -v "${PROJET}_pgdata:/var/lib/postgresql/data" "$IMAGE_PG" sh -ec \
  'cat >> /var/lib/postgresql/data/postgresql.auto.conf && touch /var/lib/postgresql/data/recovery.signal && chown postgres:postgres /var/lib/postgresql/data/recovery.signal' <<CONF
archive_mode = off
restore_command = 'gunzip -c /wal/%f.gz > %p'
recovery_target_action = 'promote'
${INSTANT:+recovery_target_time = '$INSTANT'}
CONF
docker run -d --name "${PROJET}-db" --network "${PROJET}_isole" -v "${PROJET}_pgdata:/var/lib/postgresql/data" \
  -v "$TRAVAIL/wal:/wal:ro" "$IMAGE_PG" >/dev/null

# 3. Fin de la récupération.
for _ in $(seq 1 600); do
  if [[ "$(docker inspect -f '{{.State.Running}}' "${PROJET}-db")" != true ]]; then
    docker logs --tail 15 "${PROJET}-db" >&2
    if docker logs "${PROJET}-db" 2>&1 | grep -q 'recovery ended before configured recovery target'; then
      echec "instant demandé postérieur au dernier journal disponible : restauration refusée (choisir un instant antérieur)"
    fi
    echec "récupération interrompue (journaux insuffisants ?)"
  fi
  [[ "$(docker exec "${PROJET}-db" psql -U nevarys -d nevarys -Atc 'select pg_is_in_recovery()' 2>/dev/null || true)" == f ]] && break
  sleep 1
done
[[ "$(docker exec "${PROJET}-db" psql -U nevarys -d nevarys -Atc 'select pg_is_in_recovery()')" == f ]] || echec "récupération non terminée après 600 s"
etape "récupération terminée"
reussite=oui
journal "RESTAURATION À UN INSTANT RÉUSSIE en $(( $(date +%s) - debut )) s (environnement « ${PROJET} » conservé)."
journal "Effacement après inspection : docker rm -f ${PROJET}-db && docker volume rm ${PROJET}_pgdata && docker network rm ${PROJET}_isole"
