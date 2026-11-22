#!/usr/bin/env bash
# Export quotidien de PostgreSQL hors VM (timer systemd nevarys-sauvegarde).
#
#   sauvegarder.sh
#
# NEVARYS_SAUVEGARDE_DESTINATION : gs://<bucket de sauvegardes>/postgres
# (production : compte de service de la VM avec roles/storage.objectCreator
# seulement, sans droit de suppression ; rétention de 14 jours par règle de
# cycle de vie du bucket) ou un dossier local (recette).
source "$(dirname "$0")/lib.sh"

DESTINATION="${NEVARYS_SAUVEGARDE_DESTINATION:-$(valeur NEVARYS_SAUVEGARDE_DESTINATION "$COMPOSE_ENV" 2>/dev/null || true)}"
[[ -n "$DESTINATION" ]] || echec "NEVARYS_SAUVEGARDE_DESTINATION non définie (compose.env)."
mkdir -p "$NEVARYS_SAUVEGARDES" "$NEVARYS_ETAT"
horodatage="$(date -u +%Y%m%dT%H%M%SZ)"
nom="nevarys-${horodatage}.dump"
fichier="$NEVARYS_SAUVEGARDES/$nom"
debut=$(date +%s)

# Format personnalisé (compressé, restauration sélective possible), cohérent
# à l'instant du début (instantané MVCC), sans arrêter le service.
compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -Z 6 --no-owner --no-privileges' > "$fichier.partiel"
mv "$fichier.partiel" "$fichier"
[[ -s "$fichier" ]] || echec "export vide"
empreinte="$(sha256sum "$fichier" | cut -d' ' -f1)"
migration="$(compose exec -T db sh -c 'psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT app || chr(46) || name FROM django_migrations ORDER BY applied DESC, id DESC LIMIT 1"')"
cat > "$fichier.json" <<JSON
{"fichier": "$nom", "horodatage": "$horodatage", "octets": $(stat -c %s "$fichier"), "sha256": "$empreinte",
 "image": "$(image_courante)", "derniere_migration": "$migration", "duree_secondes": $(( $(date +%s) - debut ))}
JSON

case "$DESTINATION" in
  gs://*)
    gcloud storage cp --quiet "$fichier" "$fichier.json" "$DESTINATION/" ;;
  *)
    mkdir -p "$DESTINATION"
    cp "$fichier" "$fichier.json" "$DESTINATION/"
    # Dossier de recette : même rétention de 14 jours que le bucket.
    find "$DESTINATION" -maxdepth 1 -name 'nevarys-*.dump*' -mtime +14 -delete ;;
esac

# Copies locales de plus de 2 jours retirées du disque de la VM (la rétention
# de 14 jours s'applique hors VM, dans le bucket).
find "$NEVARYS_SAUVEGARDES" -maxdepth 1 -name 'nevarys-*.dump*' -mtime +2 -delete
date -u +%Y-%m-%dT%H:%M:%SZ > "$NEVARYS_ETAT/derniere-sauvegarde"
journal "sauvegarde $nom ($(stat -c %s "$fichier") octets, sha256 ${empreinte:0:12}…) envoyée vers $DESTINATION en $(( $(date +%s) - debut )) s"
