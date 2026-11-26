#!/usr/bin/env bash
# Clés Notch Pay de RECETTE (bac à sable), écrites dans /etc/nevarys/web.env.
#   configurer-paiement.sh CLE_PUBLIQUE CLE_PRIVEE CLE_HACHAGE
# Sans clés : le paiement reste simulé. Seules des clés de test (pk_test., sk_test.,
# hsk_test. ou variantes avec tiret bas) sont acceptées ici ; la production a son propre
# passage (RUNBOOK.md § 3).
# Les valeurs ne sont jamais affichées.
set -Eeuo pipefail
CONFIG=/etc/nevarys
PUB="${1:-}"; PRIV="${2:-}"; HACH="${3:-}"
fichier="$CONFIG/web.env"
fixer() { # fixer VARIABLE VALEUR (VALEUR sans espace ni #)
  if grep -q "^$1=" "$fichier"; then sed -i "s#^$1=.*#$1=$2#" "$fichier"; else printf '%s=%s\n' "$1" "$2" >> "$fichier"; fi
}
if [[ -z "$PUB$PRIV$HACH" ]]; then
  echo "paiement : aucune clé Notch Pay fournie, adaptateur simulé conservé."
  exit 0
fi
for valeur in "$PUB" "$PRIV" "$HACH"; do
  [[ "$valeur" =~ ^[A-Za-z0-9_.]+$ ]] || { echo "paiement : clé Notch Pay mal formée, configuration ignorée." >&2; exit 1; }
done
if [[ ! "$PUB" =~ ^pk_test[._] || ! "$PRIV" =~ ^sk_test[._] || ! "$HACH" =~ ^hsk_test[._] ]]; then
  echo "paiement : seules des clés de test sont acceptées en recette, configuration ignorée." >&2
  exit 1
fi
fixer NOTCHPAY_PUBLIC_KEY "$PUB"
fixer NOTCHPAY_PRIVATE_KEY "$PRIV"
fixer NOTCHPAY_HASH_KEY "$HACH"
fixer NEVARYS_PAIEMENT_ADAPTATEUR notchpay
chmod 600 "$fichier"
echo "paiement : Notch Pay (bac à sable) activé sur la recette."
