#!/usr/bin/env bash
# Exécuté sur la VM par .github/workflows/deploiement-vm.yml (root via sudo).
#   release-ci.sh IMAGE HOTE_BEAUTY HOTE_WORKSHOP TLS DONNEES_DEMO UTILISATEUR_GHCR
# Le jeton GHCR arrive sur l'entrée standard (première ligne), puis l'entrée
# est détachée pour que docker compose ne lise rien d'autre.
set -Eeuo pipefail
IMAGE="$1"; BEAUTY="$2"; WORKSHOP="$3"; TLS="$4"; DEMO="$5"; GHCR_UTILISATEUR="$6"
read -r GHCR_TOKEN
exec </dev/null
DEPOT="$(cd "$(dirname "$0")" && pwd)"

command -v docker >/dev/null || "$DEPOT/deploy/scripts/installer-vm.sh" ghcr.io
"$DEPOT/deploy/scripts/initialiser-recette.sh" "$BEAUTY" "$WORKSHOP" "$TLS"
mkdir -p /opt/nevarys && cp -r "$DEPOT/deploy" /opt/nevarys/
cp /opt/nevarys/deploy/systemd/*.service /opt/nevarys/deploy/systemd/*.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now nevarys-sauvegarde.timer nevarys-verif-sauvegarde.timer nevarys-etat.timer

printf '%s' "$GHCR_TOKEN" | docker login ghcr.io -u "$GHCR_UTILISATEUR" --password-stdin >/dev/null 2>&1
unset GHCR_TOKEN
trap 'docker logout ghcr.io >/dev/null 2>&1 || true' EXIT

compose() { docker compose -p nevarys -f /opt/nevarys/deploy/compose.prod.yml --env-file /etc/nevarys/compose.env "$@"; }
# Le catalogue peut être vide (marché pas encore configuré, données fictives à
# charger) : la release contrôle le service sans lui, puis tout est revérifié.
NEVARYS_CONTROLE_CATALOGUE=0 /opt/nevarys/deploy/scripts/deployer.sh "$IMAGE" --sauvegarde
# Caddy relit sa configuration (mode TLS éventuellement changé).
compose up -d --wait caddy >/dev/null

if [[ "$DEMO" == "true" ]]; then
  vide="$(compose exec -T web python manage.py shell -c "from catalog.models import Produit; print(Produit.objects.count() == 0)" | tail -1)"
  if [[ "$vide" == "True" ]]; then
    compose exec -T web python manage.py nevarys_seed_demo
  else
    echo "catalogue déjà présent : données fictives non rechargées"
  fi
fi

# Contrôles complets (catalogue compris) après chargement éventuel.
# shellcheck disable=SC1091
source /opt/nevarys/deploy/scripts/lib.sh
set +u
controles_fonctionnels || { journal "contrôles complets en échec : voir ci-dessus"; exit 1; }
set -u
journal "contrôles complets : conformes"
/opt/nevarys/deploy/scripts/etat-vm.sh 2>&1 | head -30 || true
