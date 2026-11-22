#!/usr/bin/env bash
# Préparation d'une VM GCP Debian 12 (e2-medium : 2 vCPU, 4 Go, disque 30 Go).
# À lancer une fois, en root, sur la VM — action réservée à une instruction
# distincte (RUNBOOK.md § Installation). Idempotent.
#
#   sudo ./installer-vm.sh <region-docker.pkg.dev>
set -Eeuo pipefail
[[ $EUID -eq 0 ]] || { echo "à lancer en root" >&2; exit 1; }
REGISTRE="${1:?usage : $0 <region>-docker.pkg.dev}"
DEPOT="$(cd "$(dirname "$0")/../.." && pwd)"

# Paquets : Docker Engine et Compose (dépôt officiel Docker), outils Google Cloud.
apt-get update -q
apt-get install -y -q ca-certificates curl gnupg jq unattended-upgrades
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian bookworm stable" \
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

# Authentification au registre par le compte de service de la VM (aucune clé).
gcloud auth configure-docker "$REGISTRE" --quiet

# Arborescence : configuration secrète (0700), état et sauvegardes locales.
install -d -m 0700 /etc/nevarys /etc/nevarys/releases
install -d -m 0755 /var/lib/nevarys /var/lib/nevarys/etat /var/lib/nevarys/sauvegardes
install -d -m 0755 /opt/nevarys
cp -r "$DEPOT/deploy" /opt/nevarys/
for modele in .env:compose.env web.env:web.env db.env:db.env; do
  source_modele="/opt/nevarys/deploy/${modele%%:*}.example"
  cible="/etc/nevarys/${modele##*:}"
  [[ -f "$cible" ]] || install -m 0600 "$source_modele" "$cible"
done

# Timers : export quotidien et contrôle horaire de l'âge de la sauvegarde.
cp /opt/nevarys/deploy/systemd/*.service /opt/nevarys/deploy/systemd/*.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now nevarys-sauvegarde.timer nevarys-verif-sauvegarde.timer nevarys-etat.timer

echo "VM préparée. Renseigner /etc/nevarys/{compose,web,db}.env puis : /opt/nevarys/deploy/scripts/deployer.sh <image@sha256:…>"
