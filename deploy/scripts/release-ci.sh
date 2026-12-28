#!/usr/bin/env bash
# Exécuté sur la VM par .github/workflows/deploiement-vm.yml (root via sudo).
#   release-ci.sh IMAGE HOTE_BEAUTY HOTE_WORKSHOP TLS DONNEES_DEMO UTILISATEUR_GHCR [gs://bucket/postgres] [mfa 1|0] [image Caddy@sha256:…]
# Sur l'entrée standard, dans l'ordre : jeton GHCR, puis clés Notch Pay de test
# (vides si absentes). L'entrée est détachée ensuite pour que docker compose ne lise rien d'autre.
set -Eeuo pipefail
IMAGE="$1"; BEAUTY="$2"; WORKSHOP="$3"; TLS="$4"; DEMO="$5"; GHCR_UTILISATEUR="$6"; BUCKET="${7:-}"; MFA="${8:-1}"; CADDY="${9:-}"
read -r GHCR_TOKEN
read -r NOTCHPAY_PUB || true
read -r NOTCHPAY_PRIV || true
read -r NOTCHPAY_HACH || true
exec </dev/null
DEPOT="$(cd "$(dirname "$0")" && pwd)"

command -v docker >/dev/null || "$DEPOT/deploy/scripts/installer-vm.sh" ghcr.io
"$DEPOT/deploy/scripts/initialiser-recette.sh" "$BEAUTY" "$WORKSHOP" "$TLS" "$MFA"
"$DEPOT/deploy/scripts/configurer-paiement.sh" "${NOTCHPAY_PUB:-}" "${NOTCHPAY_PRIV:-}" "${NOTCHPAY_HACH:-}"
mkdir -p /opt/nevarys /var/lib/nevarys/application && cp -r "$DEPOT/deploy" /opt/nevarys/

# Mémoire d'échange de 1 Gio (amortit un pic, ne masque pas un dépassement durable).
if ! swapon --show | grep -q /swapfile; then
  [[ -f /swapfile ]] || { fallocate -l 1G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null; }
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  sysctl -q -w vm.swappiness=10 && echo 'vm.swappiness=10' > /etc/sysctl.d/90-nevarys.conf
  echo "mémoire d'échange de 1 Gio activée"
fi

# Sauvegardes hors VM (bucket préparé par deploy/gcp/preparer-gcp.sh).
if [[ -n "$BUCKET" ]]; then
  command -v gcloud >/dev/null || snap install google-cloud-cli --classic >/dev/null
  if grep -q '^NEVARYS_SAUVEGARDE_DESTINATION=' /etc/nevarys/compose.env; then
    sed -i "s#^NEVARYS_SAUVEGARDE_DESTINATION=.*#NEVARYS_SAUVEGARDE_DESTINATION=$BUCKET#" /etc/nevarys/compose.env
  else
    echo "NEVARYS_SAUVEGARDE_DESTINATION=$BUCKET" >> /etc/nevarys/compose.env
  fi
  echo "sauvegardes quotidiennes vers $BUCKET"
  # Agent de supervision Google (journaux et métriques système → alertes).
  if ! systemctl is-active --quiet google-cloud-ops-agent 2>/dev/null; then
    curl -sSfo /tmp/ops-agent.sh https://dl.google.com/cloudagents/add-google-cloud-ops-agent-repo.sh &&
      bash /tmp/ops-agent.sh --also-install >/dev/null 2>&1 && echo "agent de supervision Google installé" ||
      echo "AVERTISSEMENT : agent de supervision non installé"
  fi
fi
# Ancien suivi du dépôt par la VM (abandonné le 2026-12-28) : une seule chaîne de déploiement.
systemctl disable --now nevarys-depot.timer >/dev/null 2>&1 || true
rm -f /etc/systemd/system/nevarys-depot.{service,timer} /opt/nevarys/deploy/systemd/nevarys-depot.{service,timer} \
  /opt/nevarys/deploy/scripts/suivre-depot.sh /etc/nevarys/depot.env
cp /opt/nevarys/deploy/systemd/*.service /opt/nevarys/deploy/systemd/*.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now nevarys-sauvegarde.timer nevarys-verif-sauvegarde.timer nevarys-etat.timer nevarys-invariants.timer

printf '%s' "$GHCR_TOKEN" | docker login ghcr.io -u "$GHCR_UTILISATEUR" --password-stdin >/dev/null 2>&1
unset GHCR_TOKEN
trap 'docker logout ghcr.io >/dev/null 2>&1 || true' EXIT

# Image Caddy publiée par la même chaîne, par digest : rien n'est compilé sur la VM.
if [[ -n "$CADDY" ]]; then
  [[ "$CADDY" =~ @sha256:[0-9a-f]{64}$ ]] || { echo "image Caddy : digest obligatoire" >&2; exit 1; }
  docker pull -q "$CADDY" >/dev/null
  sed -i '/^CADDY_IMAGE=/d' /etc/nevarys/compose.env
  echo "CADDY_IMAGE=$CADDY" >> /etc/nevarys/compose.env
fi

compose() { docker compose -p nevarys -f /opt/nevarys/deploy/compose.prod.yml --env-file /etc/nevarys/compose.env "$@"; }
# Le catalogue peut être vide (marché pas encore configuré, données fictives à
# charger) : la release contrôle le service sans lui, puis tout est revérifié.
NEVARYS_CONTROLE_CATALOGUE=0 /opt/nevarys/deploy/scripts/deployer.sh "$IMAGE" --sauvegarde
# Caddy relit sa configuration (Caddyfile ou mode TLS éventuellement changés).
compose up -d --no-build --no-deps --force-recreate --wait caddy >/dev/null

if [[ "$DEMO" == "true" ]]; then
  vide="$(compose exec -T web python manage.py shell -c "from catalog.models import Produit; print(Produit.objects.count() == 0)" | tail -1)"
  if [[ "$vide" == "True" ]]; then
    compose exec -T web python manage.py nevarys_seed_demo
  else
    echo "catalogue déjà présent : données fictives non rechargées"
  fi
fi
# Catalogue réel de départ (photos de la direction) : création seulement, une
# fiche déjà présente n'est jamais modifiée (prix et stock saisis dans WORKSHOP
# conservés) ; les fiches de démonstration sont archivées.
compose exec -T web python manage.py nevarys_catalogue_initial --publier --remplacer-demo ||
  echo "catalogue initial non importé (marché ou zones à configurer)"

# shellcheck disable=SC1091
source /opt/nevarys/deploy/scripts/lib.sh  # journal, controles_fonctionnels

# Comptes FICTIFS de recette (un par rôle + un client) : mots de passe temporaires renouvelés à chaque release,
# écrits seulement dans un fichier lisible par root sur la VM (jamais dans les journaux du workflow).
if [[ "$DEMO" == "true" ]]; then
  install -d -m 0700 /var/lib/nevarys/acces
  ( umask 077; compose exec -T web python manage.py nevarys_comptes_recette > /var/lib/nevarys/acces/comptes-recette.txt ) &&
    journal "comptes de recette renouvelés : sudo cat /var/lib/nevarys/acces/comptes-recette.txt" ||
    journal "comptes de recette non créés"
fi

# Contrôles complets (catalogue compris) après chargement éventuel.
set +u
controles_fonctionnels || { journal "contrôles complets en échec : voir ci-dessus"; exit 1; }
set -u
journal "contrôles complets : conformes"
if [[ -n "$BUCKET" ]]; then
  # Premier envoi vérifié tout de suite : un droit manquant se voit maintenant, pas demain.
  /opt/nevarys/deploy/scripts/sauvegarder.sh && /opt/nevarys/deploy/scripts/verifier-sauvegarde.sh ||
    journal "AVERTISSEMENT : sauvegarde vers $BUCKET impossible (droits ou accès de la VM : relancer preparer-gcp.sh)"
fi
/opt/nevarys/deploy/scripts/etat-vm.sh 2>&1 | head -30 || true
