#!/usr/bin/env bash
# E02-B — parcours passkeys dans Chromium : serveur local, base JETABLE (DATABASE_URL), compte fictif, mot de passe
# aléatoire jamais affiché. L'exigence de passkey est active, comme en production.
set -euo pipefail
cd "$(dirname "$0")/../.."
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-nevarys.settings.local}"
PORT="${PORT:-8771}"
MANAGE=(uv run --frozen python manage.py)
MDP=$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')
export MDP
JOURNAL="$(mktemp)"
"${MANAGE[@]}" migrate --noinput -v0
"${MANAGE[@]}" shell --no-imports -c "
import os
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from accounts import mfa
from accounts.roles import DIRECTION, synchroniser_roles
synchroniser_roles()
get_user_model().objects.filter(email='passkey-direction@example.com').exists() and exit('base déjà utilisée')
u = get_user_model().objects.create_user('passkey-direction@example.com', os.environ['MDP'], first_name='Awa',
                                         last_name='Fictive', is_staff=True)
u.groups.add(Group.objects.get(name=DIRECTION)); mfa.ouvrir_fenetre_enrolement(u)
"
NEVARYS_MFA_OBLIGATOIRE=1 NEVARYS_PASSKEY_OBLIGATOIRE=1 "${MANAGE[@]}" runserver "127.0.0.1:$PORT" --noreload \
  >"$JOURNAL" 2>&1 &
SERVEUR=$!
trap 'kill $SERVEUR 2>/dev/null || true; rm -f "$JOURNAL"' EXIT
for _ in $(seq 1 60); do
  curl -fsS -o /dev/null -H "Host: workshop.localhost" "http://127.0.0.1:$PORT/comptes/connexion/" 2>/dev/null && break
  sleep 0.5
done
NODE_PATH="${NODE_PATH:-$PWD/scripts/lot02/node_modules}" WBASE="http://workshop.localhost:$PORT" \
  node scripts/e02/passkeys_navigateur.js || { grep -A25 Traceback "$JOURNAL" | tail -40; exit 1; }
