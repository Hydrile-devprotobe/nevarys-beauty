#!/usr/bin/env bash
# Configuration de RECETTE générée sur la VM elle-même (premier déploiement).
# Les secrets (clé Django, mot de passe PostgreSQL, jeton de contrôle) sont
# tirés au hasard ici et ne quittent jamais la VM. Fichiers existants conservés.
#
#   sudo initialiser-recette.sh <hôte BEAUTY> <hôte WORKSHOP> <e-mail ACME ou « internal »>
#
# Recette : prestataire de paiement SIMULÉ, médias sur disque, données fictives.
# Passage en production : RUNBOOK.md § 3 (clés Notch Pay réelles, buckets, SMTP).
set -Eeuo pipefail
[[ $EUID -eq 0 ]] || { echo "à lancer en root" >&2; exit 1; }
BEAUTY="${1:?hôte BEAUTY}"; WORKSHOP="${2:?hôte WORKSHOP}"; TLS="${3:?e-mail ACME ou internal}"
CONFIG=/etc/nevarys
install -d -m 0700 "$CONFIG" "$CONFIG/releases"
install -d -m 0755 /var/lib/nevarys/etat /var/lib/nevarys/sauvegardes /var/lib/nevarys/export
aleatoire() { head -c 64 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c "$1"; }

if [[ ! -f "$CONFIG/db.env" ]]; then
  umask 077
  MDP="$(aleatoire 32)"
  printf 'POSTGRES_DB=nevarys\nPOSTGRES_USER=nevarys\nPOSTGRES_PASSWORD=%s\n' "$MDP" > "$CONFIG/db.env"
  cat > "$CONFIG/web.env" <<ENV
NEVARYS_ENV=recette
DJANGO_SECRET_KEY=$(aleatoire 64)
NEVARYS_BEAUTY_HOST=$BEAUTY
NEVARYS_WORKSHOP_HOST=$WORKSHOP
DATABASE_URL=postgres://nevarys:$MDP@db:5432/nevarys
NEVARYS_PAIEMENT_ADAPTATEUR=simule
ENV
  echo "web.env et db.env créés (secrets générés sur la VM)."
fi
if [[ ! -f "$CONFIG/compose.env" ]]; then
  umask 077
  cat > "$CONFIG/compose.env" <<ENV
IMAGE=
NEVARYS_BEAUTY_HOST=$BEAUTY
NEVARYS_WORKSHOP_HOST=$WORKSHOP
NEVARYS_TLS=$TLS
NEVARYS_JETON_CONTROLE=$(aleatoire 48)
GUNICORN_WORKERS=2
# Recette : export quotidien sur le disque de la VM. Avant toute donnée réelle,
# pointer vers gs://<bucket de sauvegardes>/postgres (RUNBOOK.md § 2).
NEVARYS_SAUVEGARDE_DESTINATION=/var/lib/nevarys/export
ENV
  echo "compose.env créé."
fi
# Mode TLS (paramètre non secret) aligné à chaque déploiement : passage de
# « internal » à Let's Encrypt dès que NEVARYS_ACME_EMAIL est fourni.
if ! grep -qx "NEVARYS_TLS=$TLS" "$CONFIG/compose.env"; then
  sed -i "s#^NEVARYS_TLS=.*#NEVARYS_TLS=$TLS#" "$CONFIG/compose.env"
  echo "mode TLS mis à jour : $TLS"
fi
chmod 600 "$CONFIG"/*.env
