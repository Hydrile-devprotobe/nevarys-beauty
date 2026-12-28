#!/usr/bin/env bash
# Suivi du dépôt par la VM : suit la branche « release » distante. Quand son commit change,
# construit l'image sur la VM et la déploie via deployer.sh. Sans changement, ne fait rien.
# Valider une version = faire avancer la branche « release » sur le commit voulu.
# Lancé par nevarys-depot.timer (toutes les 5 minutes). Ne modifie pas le dépôt distant.
set -euo pipefail

CONFIG=/etc/nevarys/depot.env          # DEPOT_DIR=/opt/nevarys (clone Git sur la VM)
ETAT=/var/lib/nevarys/commit-deploye    # dernier commit de « release » déployé avec succès
VERROU=/run/nevarys-depot.lock
DEPLOYER=/opt/nevarys/deploy/scripts/deployer.sh

[[ -r "$CONFIG" ]] || { echo "absent : $CONFIG" >&2; exit 1; }
# shellcheck source=/dev/null
source "$CONFIG"
: "${DEPOT_DIR:?}"

exec 9>"$VERROU"
flock -n 9 || { echo "une exécution est déjà en cours"; exit 0; }

git -C "$DEPOT_DIR" fetch --quiet --prune origin release
CIBLE="$(git -C "$DEPOT_DIR" rev-parse origin/release)"

DEJA="$(cat "$ETAT" 2>/dev/null || true)"
if [[ "$CIBLE" == "$DEJA" ]]; then
  echo "commit ${CIBLE:0:12} déjà déployé"
  exit 0
fi

PRECEDENT="${DEJA:0:12}"
echo "nouveau commit de release : ${CIBLE:0:12} (précédent : ${PRECEDENT:-aucun})"
git -C "$DEPOT_DIR" checkout --quiet --detach "$CIBLE"
IMAGE_LOCALE="nevarys-local:rel-${CIBLE:0:12}"

# Construction : en cas d'échec, la version en service n'est pas touchée.
docker build --quiet --target runtime -t "$IMAGE_LOCALE" "$DEPOT_DIR" >/dev/null

# Déploiement avec sauvegarde préalable ; deployer.sh revient seul en arrière si les contrôles échouent.
"$DEPLOYER" "$IMAGE_LOCALE" --locale --sauvegarde

install -d -m 0755 "$(dirname "$ETAT")"
printf '%s\n' "$CIBLE" > "$ETAT"
echo "déployé : ${CIBLE:0:12}"
