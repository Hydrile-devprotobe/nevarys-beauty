#!/usr/bin/env bash
# Préparation d'une VM GCP Debian 12 ou Ubuntu 22.04/24.04 (e2-medium : 2 vCPU, 4 Go, disque 30 Go).
# À lancer une fois, en root, sur la VM — action réservée à une instruction
# distincte (RUNBOOK.md § Installation). Idempotent.
#
#   sudo ./installer-vm.sh [<region>-docker.pkg.dev]
# Sans argument (ou ghcr.io) : registre GitHub, identifiants courts fournis
# par le workflow de déploiement à chaque release.
set -Eeuo pipefail
[[ $EUID -eq 0 ]] || { echo "à lancer en root" >&2; exit 1; }
REGISTRE="${1:-ghcr.io}"
DEPOT="$(cd "$(dirname "$0")/../.." && pwd)"

# Paquets : Docker Engine et Compose (dépôt officiel Docker), outils Google Cloud.
apt-get update -q
apt-get install -y -q ca-certificates curl gnupg jq unattended-upgrades
install -m 0755 -d /etc/apt/keyrings
# Debian ou Ubuntu : dépôt Docker de la distribution détectée.
# shellcheck disable=SC1091
. /etc/os-release
case "$ID" in debian|ubuntu) ;; *) echo "distribution non prise en charge : $ID" >&2; exit 1 ;; esac
curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/$ID $VERSION_CODENAME stable" \
  > /etc/apt/sources.list.d/docker.list
curl -fsSL https://packages.cloud.google.com/apt/doc/apt-key.gpg | gpg --dearmor --yes -o /etc/apt/keyrings/cloud.google.gpg
echo "deb [signed-by=/etc/apt/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" \
  > /etc/apt/sources.list.d/google-cloud-sdk.list
apt-get update -q
apt-get install -y -q docker-ce docker-ce-cli containerd.io docker-compose-plugin google-cloud-cli

# Journaux Docker bornés par défaut, mises à jour de sécurité automatiques.
cat > /etc/docker/daemon.json <<'JSON'
{"log-driver": "json-file", "log-opts": {"max-size": "10m", "max-file": "5"}, "live-restore": true}
JSON
systemctl restart docker
dpkg-reconfigure -f noninteractive unattended-upgrades

# Échange de 1 Gio : amortit un pic mémoire sans masquer un dépassement durable.
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 1G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
  sysctl -w vm.swappiness=10 && echo 'vm.swappiness=10' > /etc/sysctl.d/90-nevarys.conf
fi

# Artifact Registry : authentification par le compte de service de la VM (aucune clé).
if [[ "$REGISTRE" == *docker.pkg.dev ]]; then gcloud auth configure-docker "$REGISTRE" --quiet; fi

# Arborescence : configuration secrète (0700), état et sauvegardes locales.
install -d -m 0700 /etc/nevarys /etc/nevarys/releases
install -d -m 0755 /var/lib/nevarys /var/lib/nevarys/etat /var/lib/nevarys/sauvegardes
install -d -m 0755 /opt/nevarys
cp -r "$DEPOT/deploy" /opt/nevarys/
# Configuration : initialiser-recette.sh (recette) ou modèles deploy/*.env.example
# copiés et renseignés à la main (production). Jamais écrasée ici.

# Timers : export quotidien et contrôle horaire de l'âge de la sauvegarde.
cp /opt/nevarys/deploy/systemd/*.service /opt/nevarys/deploy/systemd/*.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now nevarys-sauvegarde.timer nevarys-verif-sauvegarde.timer nevarys-etat.timer nevarys-retraits.timer nevarys-rapprochement.timer nevarys-depot.timer

echo "VM préparée. Configuration : /etc/nevarys/{compose,web,db}.env ; release : /opt/nevarys/deploy/scripts/deployer.sh <image@sha256:…>"
