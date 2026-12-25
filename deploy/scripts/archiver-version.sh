#!/usr/bin/env bash
# Archivage COMPLET de la version actuellement déployée, avant tout remplacement ou retour arrière (LOT 08 / V1.1).
#
#   sudo archiver-version.sh <étiquette> [--autoriser-donnees-non-fictives] [--sans-copie-externe]
#
# Archive sous /var/lib/nevarys/archives/<étiquette>-<UTC> (root seul, 700) : image(s) et digests immuables, révision Git (étiquette OCI),
# export PostgreSQL (pg_dump -Fc) + état des migrations + dépendances figées (pip freeze), médias, configurations (secrets
# INCLUS, fichier root 600, jamais affichés, jamais dans GitHub), procédure de redémarrage. L'export est VÉRIFIÉ : restauration
# d'essai dans un PostgreSQL jetable (comptages). Une copie indépendante de la VM est envoyée vers le bucket de sauvegarde déjà
# configuré (NEVARYS_SAUVEGARDE_DESTINATION=gs://… dans /etc/nevarys/compose.env) ; sans bucket, l'archivage ÉCHOUE
# (sauf --sans-copie-externe). Si la base contient des données qui ne semblent pas fictives, l'archivage ÉCHOUE sans
# --autoriser-donnees-non-fictives (décision du propriétaire) : rien n'est jamais transféré vers un autre environnement.
# Ne supprime rien et ne modifie aucune donnée.
set -Eeuo pipefail
ETIQUETTE="${1:?étiquette requise}"; shift || true
DONNEES_OK=0; SANS_EXTERNE=0
for o in "$@"; do case "$o" in --autoriser-donnees-non-fictives) DONNEES_OK=1;; --sans-copie-externe) SANS_EXTERNE=1;; *) echo "option inconnue : $o" >&2; exit 2;; esac; done
[[ "$(id -u)" == 0 ]] || { echo "root requis (sudo)" >&2; exit 2; }
CONF=/etc/nevarys
ARCH="/var/lib/nevarys/archives/${ETIQUETTE}-$(date -u +%Y%m%dT%H%M%SZ)"
umask 077; mkdir -p "$ARCH"
journal() { printf '%s [archive] %s\n' "$(date -u +%H:%M:%SZ)" "$*"; }

DB="$(docker ps --format '{{.Names}}' | grep -E '(^|[-_])db([-_]|$)' | head -1 || true)"
WEB="$(docker ps --format '{{.Names}}' | grep -E '(^|[-_])web([-_]|$)' | head -1 || true)"
[[ -n "$DB" && -n "$WEB" ]] || { echo "ÉCHEC : conteneurs db/web introuvables (rien d'archivé)." >&2; exit 1; }
journal "base : $DB ; application : $WEB"

# 1. Images et révision (références immuables)
{
  echo "# Images en cours d'exécution (identifiant local immuable ; condensé de registre si connu)"
  docker ps --format '{{.Names}} {{.Image}}' | while read -r nom image; do
    id="$(docker inspect -f '{{.Image}}' "$nom")"; dig="$(docker image inspect -f '{{join .RepoDigests ","}}' "$id" 2>/dev/null || true)"
    echo "$nom | $image | $id | ${dig:-sans condensé}"
  done
  echo "# Révision Git (étiquette OCI) de l'application"
  docker inspect -f '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$WEB" || true
} > "$ARCH/images.txt"
REVISION="$(docker inspect -f '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$WEB" 2>/dev/null || true)"
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}' > "$ARCH/conteneurs.txt"
docker volume ls --format '{{.Name}}' > "$ARCH/volumes.txt"

# 2. Base de données : export, migrations, dépendances
docker exec "$DB" sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -Z 6 --no-owner --no-privileges' > "$ARCH/base.dump"
[[ -s "$ARCH/base.dump" ]] || { echo "ÉCHEC : export vide." >&2; exit 1; }
docker exec "$DB" sh -c 'psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT app||chr(46)||name FROM django_migrations ORDER BY 1"' > "$ARCH/migrations.txt" || true
docker exec "$WEB" python -m pip freeze > "$ARCH/dependances.txt" 2>/dev/null || docker exec "$WEB" sh -c 'pip freeze' > "$ARCH/dependances.txt" 2>/dev/null || true
docker exec "$WEB" python -c 'import django;print("django", django.get_version())' >> "$ARCH/dependances.txt" 2>/dev/null || true

# 3. Données suspectes de ne pas être fictives (comptage seulement ; aucune donnée lue ni copiée)
REEL="$(docker exec "$DB" sh -c 'psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*) FROM customers_client WHERE email NOT LIKE '"'"'%@nevarys.test'"'"' AND email NOT LIKE '"'"'%@example.%'"'"'"' 2>/dev/null || echo 0)"
echo "clients_non_fictifs_suspectes=${REEL:-0}" > "$ARCH/donnees.txt"
if [[ "${REEL:-0}" != 0 && "$DONNEES_OK" != 1 ]]; then
  echo "ARRÊT : ${REEL} client(s) dont l'adresse ne semble pas fictive. Aucun remplacement sans décision du propriétaire (option --autoriser-donnees-non-fictives). L'archive reste en place." >&2; exit 3
fi

# 4. Médias (volumes dont le nom contient « media »)
for vol in $(grep -i media "$ARCH/volumes.txt" || true); do
  docker run --rm -v "$vol":/d:ro -v "$ARCH":/sortie busybox:1.37 tar czf "/sortie/media-$vol.tar.gz" -C /d . || echo "avertissement : médias $vol non archivés" >&2
done

# 5. Configurations (SECRETS : fichier root 600, jamais affiché) et procédures
tar czf "$ARCH/configuration-secrets.tar.gz" -C / etc/nevarys opt/nevarys/deploy 2>/dev/null || tar czf "$ARCH/configuration-secrets.tar.gz" -C / etc/nevarys
chmod 600 "$ARCH"/*
cat > "$ARCH/RESTAURATION.txt" <<TXT
Archive ${ETIQUETTE} — $(date -u +%Y-%m-%dT%H:%M:%SZ) — révision Git : ${REVISION:-inconnue}
Redémarrage de l'ancienne version : retrouver l'image dans images.txt (condensé immuable), la placer dans IMAGE= de /etc/nevarys/compose.env, puis
docker compose -p nevarys -f /opt/nevarys/deploy/compose.prod.yml --env-file /etc/nevarys/compose.env up -d.
Restauration des données (décision du propriétaire, perte des écritures récentes) : pg_restore dans une base NEUVE (jamais par-dessus), après
sauvegarde de la version active ; médias : tar xzf media-*.tar.gz dans le volume ; configuration : configuration-secrets.tar.gz (root, secrets).
TXT

# 6. Vérification : restauration d'essai dans un PostgreSQL jetable (comptages), puis nettoyage
TEST="nevarys-archive-test-$$"
docker run -d --rm --name "$TEST" -e POSTGRES_PASSWORD=essai -e POSTGRES_DB=essai --network none postgres:17-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325 >/dev/null
for _ in $(seq 1 30); do docker exec "$TEST" pg_isready -U postgres -d essai >/dev/null 2>&1 && break; sleep 2; done
docker cp "$ARCH/base.dump" "$TEST:/tmp/base.dump"
docker exec "$TEST" pg_restore -U postgres -d essai --no-owner --exit-on-error /tmp/base.dump
TABLES="$(docker exec "$TEST" psql -At -U postgres -d essai -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")"
MIGR="$(docker exec "$TEST" psql -At -U postgres -d essai -c "SELECT count(*) FROM django_migrations")"
docker rm -f "$TEST" >/dev/null 2>&1 || true
[[ "${TABLES:-0}" -gt 10 && "${MIGR:-0}" -gt 10 ]] || { echo "ÉCHEC : l'export ne se restaure pas correctement (tables=$TABLES migrations=$MIGR)." >&2; exit 1; }
echo "restauration_essai=OK tables=$TABLES migrations=$MIGR" >> "$ARCH/donnees.txt"
( cd "$ARCH" && sha256sum ./* > SHA256SUMS && chmod 600 SHA256SUMS )

# 7. Copie indépendante de la VM
DEST="$(grep -E '^NEVARYS_SAUVEGARDE_DESTINATION=' "$CONF/compose.env" 2>/dev/null | cut -d= -f2- || true)"
EXTERNE="non"
if [[ "$DEST" == gs://* ]]; then
  BUCKET="${DEST%%/postgres*}"
  gsutil -q cp -r "$ARCH" "${BUCKET}/archives/" && EXTERNE="${BUCKET}/archives/$(basename "$ARCH")"
fi
if [[ "$EXTERNE" == non && "$SANS_EXTERNE" != 1 ]]; then
  echo "ARRÊT : aucune copie indépendante de la VM possible (NEVARYS_SAUVEGARDE_DESTINATION gs://… absent ou inaccessible). Archive locale conservée : $ARCH" >&2; exit 4
fi
echo "ARCHIVE_OK dossier=$ARCH revision=${REVISION:-inconnue} tables=$TABLES migrations=$MIGR clients_suspects=${REEL:-0} copie_externe=$EXTERNE"
