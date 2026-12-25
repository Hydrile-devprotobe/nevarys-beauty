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
trap 'rm -rf "$TRAVAIL"' EXIT   # base et journaux y sont déchiffrés : effacés à la fin, réussite ou échec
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
chmod -R a+rX "$TRAVAIL/wal"
etape "base et journaux récupérés"

# 2. Base isolée : extraction puis consigne de récupération.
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
  [[ "$(docker inspect -f '{{.State.Running}}' "${PROJET}-db")" == true ]] ||
    { docker logs --tail 15 "${PROJET}-db" >&2; echec "récupération interrompue (journaux insuffisants ?)"; }
  [[ "$(docker exec "${PROJET}-db" psql -U nevarys -d nevarys -Atc 'select pg_is_in_recovery()' 2>/dev/null || true)" == f ]] && break
  sleep 1
done
[[ "$(docker exec "${PROJET}-db" psql -U nevarys -d nevarys -Atc 'select pg_is_in_recovery()')" == f ]] || echec "récupération non terminée après 600 s"
etape "récupération terminée"
journal "RESTAURATION À UN INSTANT RÉUSSIE en $(( $(date +%s) - debut )) s (environnement « ${PROJET} » conservé)."
journal "Effacement après inspection : docker rm -f ${PROJET}-db && docker volume rm ${PROJET}_pgdata && docker network rm ${PROJET}_isole"
