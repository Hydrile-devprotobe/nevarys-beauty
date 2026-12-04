#!/usr/bin/env bash
# LOT 02 — prépare une base de recette FICTIVE, active le parcours de réservation, lance le serveur local
# et exécute le parcours navigateur. Aucun déploiement, aucun service externe, aucune donnée réelle.
# Prérequis : PostgreSQL joignable via DATABASE_URL (base jetable), dépendances Python (uv) et Node installées.
set -euo pipefail
cd "$(dirname "$0")/../.."
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-nevarys.settings.local}"
PORT="${PORT:-8765}"
SORTIE="${SORTIE:-}"
MANAGE=(uv run --frozen python manage.py)

"${MANAGE[@]}" migrate --noinput -v0
"${MANAGE[@]}" nevarys_seed_demo >/dev/null
CIBLE=$("${MANAGE[@]}" shell --no-imports -c "
from reservations import services as rs
from catalog.models import Variante
rs.modifier_parametres({'mode_actif': True}, acteur=None)
v = next(v for v in Variante.objects.select_related('produit').order_by('pk') if rs.reservable(v))
print(v.produit.slug, v.sku)
")
read -r SLUG SKU <<<"$CIBLE"
echo "Article de recette : $SLUG ($SKU)"
# Compte WORKSHOP de recette fictif (Direction), mot de passe aléatoire propre à cette exécution.
COMPTE="recette-resa@example.com"
MDP=$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')
COMPTE="$COMPTE" MDP="$MDP" "${MANAGE[@]}" shell --no-imports -c "
import os
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from accounts.roles import DIRECTION, synchroniser_roles
synchroniser_roles()
u, _ = get_user_model().objects.get_or_create(email=os.environ['COMPTE'], defaults={'is_staff': True})
u.set_password(os.environ['MDP']); u.is_staff = True; u.save()
u.groups.add(Group.objects.get(name=DIRECTION))
"

# MFA désactivée pour CE serveur local de recette seulement (refusée en production par les réglages).
NEVARYS_MFA_OBLIGATOIRE=0 NEVARYS_BEAUTY_URL="http://beauty.localhost:$PORT" "${MANAGE[@]}" runserver "127.0.0.1:$PORT" --noreload >/tmp/nevarys-parcours-serveur.log 2>&1 &
SERVEUR=$!
trap 'kill $SERVEUR 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do
  curl -fsS -o /dev/null -H "Host: beauty.localhost" "http://127.0.0.1:$PORT/" && break
  sleep 1
done

(cd scripts/lot02 && BASE="http://beauty.localhost:$PORT" SLUG="$SLUG" SKU="$SKU" SORTIE="$SORTIE" node parcours_reservation.js)
(cd scripts/lot02 && BASE="http://beauty.localhost:$PORT" WBASE="http://workshop.localhost:$PORT" SKU="$SKU" \
  COMPTE="$COMPTE" MDP="$MDP" SORTIE="$SORTIE" node workshop_reservations.js)
"${MANAGE[@]}" shell --no-imports -c "
from reservations import services as rs
e = rs.verifier_invariants(); assert not e, e
print('Invariants de stock : OK')
"
