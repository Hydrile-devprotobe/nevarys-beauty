#!/usr/bin/env bash
# Suivi du dépôt par la VM : récupère le dernier tag v* distant, construit l'image
# sur la VM et la déploie via deployer.sh. Sans nouveau tag, ne fait rien.
# Lancé par nevarys-depot.timer (toutes les 5 minutes). Ne modifie pas le dépôt distant.
set -euo pipefail

CONFIG=/etc/nevarys/depot.env          # DEPOT_DIR=/opt/nevarys (clone Git sur la VM)
ETAT=/var/lib/nevarys/tag-deploye       # dernier tag déployé avec succès
VERROU=/run/nevarys-depot.lock
DEPLOYER=/opt/nevarys/deploy/scripts/deployer.sh

[[ -r "$CONFIG" ]] || { echo "absent : $CONFIG" >&2; exit 1; }
# shellcheck source=/dev/null
source "$CONFIG"
: "${DEPOT_DIR:?}"

exec 9>"$VERROU"
flock -n 9 || { echo "une exécution est déjà en cours"; exit 0; }

git -C "$DEPOT_DIR" fetch --quiet --tags --prune origin
TAG="$(git -C "$DEPOT_DIR" tag -l 'v*' --sort=-v:refname | head -n 1)"
[[ -n "$TAG" ]] || { echo "aucun tag v* distant : rien à faire"; exit 0; }

DEJA="$(cat "$ETAT" 2>/dev/null || true)"
if [[ "$TAG" == "$DEJA" ]]; then
  echo "tag $TAG déjà déployé"
  exit 0
fi

echo "nouveau tag : $TAG (précédent : ${DEJA:-aucun})"
git -C "$DEPOT_DIR" checkout --quiet --detach "$TAG"
IMAGE_LOCALE="nevarys-local:${TAG}"

# Construction : en cas d'échec, la version en service n'est pas touchée.
docker build --quiet --target runtime -t "$IMAGE_LOCALE" "$DEPOT_DIR" >/dev/null

# Déploiement avec sauvegarde préalable ; deployer.sh revient seul en arrière si les contrôles échouent.
# NOTE : deployer.sh n'accepte aujourd'hui qu'une image @sha256 publiée. L'option pour image locale
# reste à ajouter avant d'activer ce script.
"$DEPLOYER" "$IMAGE_LOCALE" --sauvegarde

install -d -m 0755 "$(dirname "$ETAT")"
printf '%s\n' "$TAG" > "$ETAT"
echo "déployé : $TAG"
