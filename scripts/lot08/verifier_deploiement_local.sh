#!/usr/bin/env bash
# LOT 08 — répétition LOCALE du déploiement sûr, sur base JETABLE et données fictives (aucun service externe, aucun secret réel) :
#  1. migrations avec le SEUL rôle propriétaire ; 2. pose du rôle applicatif non propriétaire (SCRAM) ; 3. `check --deploy --database default`
#  en production AVEC l'identité applicative : doit passer ; 4. même contrôle avec l'identité propriétaire : nevarys.E061 DOIT refuser ;
#  5. droits recontrôlés après migration (journaux append-only, privilèges de colonne).
# Variables : DATABASE_URL_PROPRIETAIRE (superutilisateur ou propriétaire, base jetable existante vide), HOTE_PG, PORT_PG.
set -euo pipefail
cd "$(dirname "$0")/../.."
: "${DATABASE_URL_PROPRIETAIRE:?base jetable du propriétaire requise}"
BASE="${BASE_JETABLE:-nevarys_l08_copie}"
MDP_APP=$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')
CLE=$(python3 -c 'import secrets; print(secrets.token_urlsafe(60))')
PROP="${DATABASE_URL_PROPRIETAIRE%/*}/$BASE"
HOTE="${PROP#*@}"; HOTE="${HOTE%/*}"
export NEVARYS_ROLE_APP_MOT_DE_PASSE="$MDP_APP"
MANAGE=(uv run --frozen python manage.py)
COMMUN=(DJANGO_SECRET_KEY="$CLE" NEVARYS_BEAUTY_HOST=boutique.recette-fictive.cm NEVARYS_WORKSHOP_HOST=atelier.recette-fictive.cm
  NOTCHPAY_PUBLIC_KEY=pk_fictive NOTCHPAY_HASH_KEY=hsk_fictive NEVARYS_MEDIA_STOCKAGE=media.stockage.StockageGCS
  NEVARYS_GCS_BUCKET_PRIVE=fictif-prive NEVARYS_GCS_BUCKET_PUBLIC=fictif-public NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE=1
  NEVARYS_CLE_LIMITES="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')" NEVARYS_PROXIES_APPROUVES=10.89.17.10
  NEVARYS_ENV=production DJANGO_SETTINGS_MODULE=nevarys.settings.production)
echo "1. migrations avec le rôle propriétaire"
env DATABASE_URL="$PROP" DJANGO_SETTINGS_MODULE=nevarys.settings.local "${MANAGE[@]}" migrate --noinput -v0
echo "2. rôle applicatif non propriétaire"
env DATABASE_URL="$PROP" DATABASE_URL_PROPRIETAIRE="$PROP" DJANGO_SETTINGS_MODULE=nevarys.settings.local "${MANAGE[@]}" roles_sql --appliquer
APP="postgres://nevarys_app:${MDP_APP}@${HOTE}/${BASE}"
echo "3. check --deploy avec l'identité applicative (doit passer)"
env "${COMMUN[@]}" DATABASE_URL="$APP" "${MANAGE[@]}" check --deploy --database default --fail-level ERROR
echo "4. check --deploy avec l'identité propriétaire (E061 doit refuser)"
if env "${COMMUN[@]}" DATABASE_URL="$PROP" "${MANAGE[@]}" check --deploy --database default --fail-level ERROR >/tmp/l08-e061.txt 2>&1; then
  echo "ÉCHEC : l'identité propriétaire n'a pas été refusée" >&2; exit 1
fi
grep -q "nevarys.E061" /tmp/l08-e061.txt || { echo "ÉCHEC : refus sans E061" >&2; exit 1; }
echo "5. droits recontrôlés (identité applicative réelle)"
env DATABASE_URL="$PROP" DATABASE_URL_PROPRIETAIRE="$PROP" DJANGO_SETTINGS_MODULE=nevarys.settings.local DATABASE_URL_APPLICATIF="$APP" "${MANAGE[@]}" roles_sql --verifier
echo "Répétition locale réussie : rôle applicatif conforme, E061 effectif."
