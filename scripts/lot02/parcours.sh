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

"${MANAGE[@]}" runserver "127.0.0.1:$PORT" --noreload >/tmp/nevarys-parcours-serveur.log 2>&1 &
SERVEUR=$!
trap 'kill $SERVEUR 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do
  curl -fsS -o /dev/null -H "Host: beauty.localhost" "http://127.0.0.1:$PORT/" && break
  sleep 1
done

(cd scripts/lot02 && BASE="http://beauty.localhost:$PORT" SLUG="$SLUG" SKU="$SKU" SORTIE="$SORTIE" node parcours_reservation.js)
"${MANAGE[@]}" shell --no-imports -c "
from reservations import services as rs
e = rs.verifier_invariants(); assert not e, e
print('Invariants de stock : OK')
"
