#!/usr/bin/env bash
# Export quotidien de PostgreSQL hors VM (timer systemd nevarys-sauvegarde).
#
#   sauvegarder.sh
#
# NEVARYS_SAUVEGARDE_DESTINATION : gs://<bucket de sauvegardes>/postgres
# (production : compte de service de la VM avec roles/storage.objectCreator
# seulement, sans droit de suppression ; rétention de 14 jours par règle de
# cycle de vie du bucket) ou un dossier local (recette).
# NEVARYS_SAUVEGARDE_CLE_GPG (facultatif) : clé publique ; l'export est alors chiffré avant de quitter la VM.
source "$(dirname "$0")/lib.sh"

DESTINATION="$(destination)"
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
fichier="$(chiffrer "$fichier")"
nom="$(basename "$fichier")"
empreinte="$(sha256sum "$fichier" | cut -d' ' -f1)"
migration="$(compose exec -T db sh -c 'psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT app || chr(46) || name FROM django_migrations ORDER BY applied DESC, id DESC LIMIT 1"')"
cat > "$fichier.json" <<JSON
{"fichier": "$nom", "horodatage": "$horodatage", "octets": $(stat -c %s "$fichier"), "sha256": "$empreinte",
 "image": "$(image_courante)", "derniere_migration": "$migration", "duree_secondes": $(( $(date +%s) - debut ))}
JSON

transmettre "$fichier" "$fichier.json"

# Médias : seulement avec l'adaptateur local (recette). En production, Cloud Storage et ses versions.
# Exportés après la base : tout fichier qu'elle référence existe déjà, sauf suppression entre les deux.
stockage="$(valeur NEVARYS_MEDIA_STOCKAGE "$NEVARYS_CONFIG/web.env" || true)"
if [[ "${stockage:-media.stockage.StockageLocal}" == media.stockage.StockageLocal ]]; then
  medias="$NEVARYS_SAUVEGARDES/nevarys-medias-${horodatage}.tar.gz"
  # Dans le conteneur en service : « compose run » recréerait le réseau si compose.prod.yml vient de changer.
  if [[ -n "$(compose ps -q --status running web 2>/dev/null)" ]]; then lecteur=(exec -T web); else lecteur=(run --rm --no-deps -T web); fi
  compose "${lecteur[@]}" tar -C /data -czf - medias medias-public > "$medias.partiel"
  mv "$medias.partiel" "$medias"
  nombre="$(tar -tzf "$medias" | grep -vc '/$' || true)"
  medias="$(chiffrer "$medias")"
  printf '{"fichier": "%s", "horodatage": "%s", "octets": %s, "sha256": "%s", "fichiers": %s}\n' \
    "$(basename "$medias")" "$horodatage" "$(stat -c %s "$medias")" "$(sha256sum "$medias" | cut -d' ' -f1)" \
    "$nombre" > "$medias.json"
  transmettre "$medias" "$medias.json"
  journal "médias $(basename "$medias") : $nombre fichier(s)"
fi
# Dossier de recette : même rétention de 14 jours que le bucket.
[[ "$DESTINATION" == gs://* ]] ||
  find "$DESTINATION" -maxdepth 1 \( -name 'nevarys-*.dump*' -o -name 'nevarys-medias-*' \) -mtime +14 -delete

# Copies locales de plus de 2 jours retirées du disque de la VM (la rétention
# de 14 jours s'applique hors VM, dans le bucket).
find "$NEVARYS_SAUVEGARDES" -maxdepth 1 \( -name 'nevarys-*.dump*' -o -name 'nevarys-medias-*' \) -mtime +2 -delete
date -u +%Y-%m-%dT%H:%M:%SZ > "$NEVARYS_ETAT/derniere-sauvegarde"
journal "sauvegarde $nom ($(stat -c %s "$fichier") octets, sha256 ${empreinte:0:12}…) envoyée vers $DESTINATION en $(( $(date +%s) - debut )) s"
resoudre service-nevarys-sauvegarde
