#!/usr/bin/env bash
# Copie hors VM les journaux de transactions archivés (timer nevarys-wal, toutes les 5 min), chiffrés si une clé est
# configurée, dans le sous-dossier « wal » de la destination. Un journal n'est retiré du disque de la VM qu'après sa
# copie. Signale un archivage en échec.
source "$(dirname "$0")/lib.sh"

WAL=/var/lib/postgresql/wal
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
sql() { compose exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -At -U "$POSTGRES_USER" -d "$POSTGRES_DB"'; }

if [[ "$(sql <<<"SHOW archive_mode")" != on ]]; then
  [[ "$(reglage NEVARYS_ARCHIVAGE_REQUIS)" != 1 ]] || echec "archivage des journaux requis mais désactivé (archivage-wal.sh activer)"
  journal "archivage désactivé : rien à expédier"
  exit 0
fi
if [[ "$(sql <<<"SELECT last_failed_time IS NOT NULL AND (last_archived_time IS NULL OR last_failed_time > last_archived_time) FROM pg_stat_archiver")" == t ]]; then
  alerte archivage "archivage des journaux PostgreSQL en échec (pg_stat_archiver)" critique
else
  resoudre archivage
fi

nombre=0
for nom in $(compose exec -T db sh -c "cd $WAL && ls" | grep -E '^[0-9A-F.]+[a-z]*\.gz$' || true); do
  compose cp "db:$WAL/$nom" "$tmp/$nom" >/dev/null 2>&1 || echec "copie du journal $nom impossible"
  fichier="$(chiffrer "$tmp/$nom")"
  SOUS_DOSSIER=/wal transmettre "$fichier"
  compose exec -T db rm -f "$WAL/$nom"
  rm -f "$fichier"
  nombre=$((nombre + 1))
done
mkdir -p "$NEVARYS_ETAT"
date -u +%Y-%m-%dT%H:%M:%SZ > "$NEVARYS_ETAT/dernier-wal"
journal "journaux expédiés : $nombre"
resoudre service-nevarys-wal
