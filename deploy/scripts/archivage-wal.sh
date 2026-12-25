#!/usr/bin/env bash
# Archivage des journaux de transactions PostgreSQL (restauration à un instant). DÉSACTIVÉ par défaut.
#
#   archivage-wal.sh activer | desactiver | etat
#
# L'activation redémarre la base (quelques secondes d'interruption) : à faire en maintenance. Ensuite, activer les
# timers nevarys-wal (expédition toutes les 5 min) et nevarys-base (sauvegarde de base hebdomadaire).
# NEVARYS_ARCHIVE_DELAI (secondes, 300 par défaut) : un journal incomplet est clos au plus tard après ce délai.
# Perte maximale visée en cas de sinistre : ce délai + l'intervalle d'expédition, soit 10 minutes par défaut.
source "$(dirname "$0")/lib.sh"

WAL=/var/lib/postgresql/wal
DELAI="${NEVARYS_ARCHIVE_DELAI:-300}"
[[ "$DELAI" =~ ^[0-9]+$ ]] || echec "NEVARYS_ARCHIVE_DELAI doit être un nombre de secondes."

sql() { compose exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -At -U "$POSTGRES_USER" -d "$POSTGRES_DB"'; }
redemarrer() {
  compose restart db
  until compose exec -T db sh -c 'pg_isready -q -U "$POSTGRES_USER" -d "$POSTGRES_DB"'; do sleep 1; done
}

case "${1:-etat}" in
  activer)
    compose up -d --wait db
    compose exec -T -u root db chown postgres:postgres "$WAL"
    sql <<SQL
ALTER SYSTEM SET archive_mode = on;
ALTER SYSTEM SET archive_command = 'if [ -f $WAL/%f.gz ]; then gunzip -c $WAL/%f.gz | cmp -s - %p; else gzip -c %p > $WAL/%f.gz.partiel && mv $WAL/%f.gz.partiel $WAL/%f.gz; fi';
ALTER SYSTEM SET archive_timeout = '${DELAI}s';
SQL
    redemarrer
    # Point de départ de la surveillance : sans expédition dans les 30 min, etat-vm.sh alerte.
    mkdir -p "$NEVARYS_ETAT"; date -u +%Y-%m-%dT%H:%M:%SZ > "$NEVARYS_ETAT/dernier-wal"
    journal "archivage activé (délai ${DELAI} s). Lancer maintenant sauvegarder-base.sh." ;;
  desactiver)
    sql <<'SQL'
ALTER SYSTEM RESET archive_mode;
ALTER SYSTEM RESET archive_command;
ALTER SYSTEM RESET archive_timeout;
SQL
    redemarrer
    rm -f "$NEVARYS_ETAT/dernier-wal"
    journal "archivage désactivé." ;;
  etat)
    sql <<'SQL'
SELECT 'archive_mode=' || current_setting('archive_mode') || ' delai=' || current_setting('archive_timeout');
SELECT 'archivés=' || archived_count || ' échecs=' || failed_count || ' dernier=' || coalesce(last_archived_time::text, '-')
FROM pg_stat_archiver;
SQL
    ;;
  *) echec "usage : $0 activer | desactiver | etat" ;;
esac
