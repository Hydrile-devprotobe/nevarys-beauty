#!/usr/bin/env bash
# Configuration de RECETTE générée sur la VM elle-même (premier déploiement).
# Les secrets (clé Django, mot de passe PostgreSQL, jeton de contrôle) sont
# tirés au hasard ici et ne quittent jamais la VM. Fichiers existants conservés.
#
#   sudo initialiser-recette.sh <hôte BEAUTY> <hôte WORKSHOP> <acme | internal | e-mail ACME> [mfa 1|0]
#   (mfa 0 : mot de passe seul sur WORKSHOP, recette uniquement)
#
# Recette : prestataire de paiement SIMULÉ, médias sur disque, données fictives.
# Passage en production : RUNBOOK.md § 3 (clés Notch Pay réelles, buckets, SMTP).
set -Eeuo pipefail
[[ $EUID -eq 0 ]] || { echo "à lancer en root" >&2; exit 1; }
BEAUTY="${1:?hôte BEAUTY}"; WORKSHOP="${2:?hôte WORKSHOP}"; TLS="${3:-acme}"; MFA="${4:-1}"
[[ "$MFA" == 0 ]] || MFA=1
case "$TLS" in
  internal) MODE=internal; COURRIEL="" ;;
  *@*) MODE=courriel; COURRIEL="$TLS" ;;
  *) MODE=acme; COURRIEL="" ;;
esac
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
NEVARYS_TLS_MODE=$MODE
NEVARYS_ACME_EMAIL=$COURRIEL
NEVARYS_JETON_CONTROLE=$(aleatoire 48)
GUNICORN_WORKERS=2
# Recette : export quotidien sur le disque de la VM. Avant toute donnée réelle,
# pointer vers gs://<bucket de sauvegardes>/postgres (RUNBOOK.md § 2).
NEVARYS_SAUVEGARDE_DESTINATION=/var/lib/nevarys/export
ENV
  echo "compose.env créé."
fi
# Paramètres non secrets alignés à chaque déploiement : mode TLS et noms d'hôtes
# (un changement de nom ou le passage à Let's Encrypt ne demande aucune action
# sur la VM). Les secrets générés ne sont jamais modifiés.
fixer() { # fixer FICHIER VARIABLE VALEUR
  if grep -q "^$2=" "$1"; then sed -i "s#^$2=.*#$2=$3#" "$1"; else printf '%s=%s\n' "$2" "$3" >> "$1"; fi
}
sed -i '/^NEVARYS_TLS=/d' "$CONFIG/compose.env"  # ancien format
fixer "$CONFIG/compose.env" NEVARYS_TLS_MODE "$MODE"
fixer "$CONFIG/compose.env" NEVARYS_ACME_EMAIL "$COURRIEL"
for fichier in "$CONFIG/compose.env" "$CONFIG/web.env"; do
  fixer "$fichier" NEVARYS_BEAUTY_HOST "$BEAUTY"
  fixer "$fichier" NEVARYS_WORKSHOP_HOST "$WORKSHOP"
done
fixer "$CONFIG/web.env" NEVARYS_MFA_OBLIGATOIRE "$MFA"
# P03 V02 D1 : plafond de commandes impayées, recette seulement (production : 0, valeur commerciale non arbitrée).
fixer "$CONFIG/web.env" NEVARYS_COMMANDES_IMPAYEES_MAX 3
# E02-A A02 : clé HMAC de limitation, générée une seule fois sur la VM (y compris sur une installation antérieure) et jamais
# remplacée ici : sa rotation suit docs/production/PROCEDURE_LIMITES_V03.txt. Sans elle, Django refuse de démarrer.
if ! grep -q '^NEVARYS_CLE_LIMITES=.' "$CONFIG/web.env"; then
  fixer "$CONFIG/web.env" NEVARYS_CLE_LIMITES "$(aleatoire 64)"
  fixer "$CONFIG/web.env" NEVARYS_EPOQUE_LIMITES 1
  echo "clé de limitation générée (valeur non affichée)."
fi
# Recette PRIVÉE (LOT 08) : accès restreint aux adresses de /etc/nevarys/acces-ips (écrit par le workflow depuis la variable
# NEVARYS_ACCES_IPS) ; sans ce fichier, tout accès est refusé (défaut fermé de Caddy).
MODE_ACCES="$(cat "$CONFIG/acces-mode" 2>/dev/null || echo restreint)"
[[ "$MODE_ACCES" == ouvert ]] || MODE_ACCES=restreint
fixer "$CONFIG/compose.env" NEVARYS_ACCES "$MODE_ACCES"
if [[ -s "$CONFIG/acces-ips" ]]; then fixer "$CONFIG/compose.env" NEVARYS_ACCES_IPS "$(tr -s '\n\r\t ,' ' ' < "$CONFIG/acces-ips" | sed 's/ *$//')"; fi
echo "hôtes : $BEAUTY, $WORKSHOP ; TLS : $MODE ; second facteur WORKSHOP : $([[ $MFA == 1 ]] && echo exigé || echo désactivé)"
chmod 600 "$CONFIG"/*.env
