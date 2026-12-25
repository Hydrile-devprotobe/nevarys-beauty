#!/usr/bin/env bash
# Sauvegarde physique complète : point de départ d'une restauration à un instant (avec les journaux archivés).
# Hebdomadaire (timer nevarys-base) et après l'activation de l'archivage.
source "$(dirname "$0")/lib.sh"

DESTINATION="$(destination)"
mkdir -p "$NEVARYS_SAUVEGARDES" "$NEVARYS_ETAT"
horodatage="$(date -u +%Y%m%dT%H%M%SZ)"
fichier="$NEVARYS_SAUVEGARDES/nevarys-base-${horodatage}.tar.gz"
debut=$(date +%s)

compose exec -T db sh -c 'pg_basebackup -U "$POSTGRES_USER" -D - -Ft -z -X fetch' > "$fichier.partiel"
mv "$fichier.partiel" "$fichier"
[[ -s "$fichier" ]] || echec "sauvegarde de base vide"
fichier="$(chiffrer "$fichier")"
printf '{"fichier": "%s", "horodatage": "%s", "octets": %s, "sha256": "%s", "duree_secondes": %s}\n' \
  "$(basename "$fichier")" "$horodatage" "$(stat -c %s "$fichier")" "$(sha256sum "$fichier" | cut -d' ' -f1)" \
  "$(( $(date +%s) - debut ))" > "$fichier.json"
transmettre "$fichier" "$fichier.json"
[[ "$DESTINATION" == gs://* ]] || find "$DESTINATION" -maxdepth 1 -name 'nevarys-base-*' -mtime +28 -delete
find "$NEVARYS_SAUVEGARDES" -maxdepth 1 -name 'nevarys-base-*' -mtime +2 -delete
journal "sauvegarde de base $(basename "$fichier") ($(stat -c %s "$fichier") octets) en $(( $(date +%s) - debut )) s"
