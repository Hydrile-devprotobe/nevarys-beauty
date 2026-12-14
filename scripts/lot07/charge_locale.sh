#!/usr/bin/env bash
# LOT 07 — charge LOCALE limitée et reproductible (jamais vers un service externe) : consultations du catalogue BEAUTY
# (accueil, boutique, fiches, images) par N utilisateurs virtuels pendant D secondes, puis dernier article en concurrence
# (aucun survente), contre gunicorn (3 travailleurs) sur 127.0.0.1, statiques compressés (profil perf), base JETABLE
# (DATABASE_URL), données fictives. Rapporte p50/p95, erreurs 5xx et mémoire des processus. Aucun argent, aucune donnée réelle.
set -euo pipefail
cd "$(dirname "$0")/../.."
UTILISATEURS="${UTILISATEURS:-20}"; DUREE="${DUREE:-60}"; PORT="${PORT:-8771}"; SORTIE="${SORTIE:-/tmp/nevarys-charge-lot07}"
mkdir -p "$SORTIE"
export NEVARYS_PERF_STATIC_ROOT="${NEVARYS_PERF_STATIC_ROOT:-$(mktemp -d)}"
MANAGE=(uv run --frozen python manage.py)
DJANGO_SETTINGS_MODULE=nevarys.settings.local "${MANAGE[@]}" migrate --noinput -v0
DJANGO_SETTINGS_MODULE=nevarys.settings.local "${MANAGE[@]}" nevarys_seed_demo >/dev/null
DJANGO_SETTINGS_MODULE=nevarys.settings.perf "${MANAGE[@]}" collectstatic --noinput -v0
DJANGO_SETTINGS_MODULE=nevarys.settings.perf uv run --frozen gunicorn nevarys.wsgi:application \
  --workers 3 --bind "127.0.0.1:$PORT" --access-logfile /dev/null --error-logfile "$SORTIE/gunicorn.log" &
G=$!
trap 'kill $G 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do
  curl -fsS -o /dev/null -H "Host: beauty.localhost" "http://127.0.0.1:$PORT/" && break
  sleep 1
done
python3 scripts/charge.py consultations --base "http://beauty.localhost:$PORT" --resoudre 127.0.0.1 \
  --utilisateurs "$UTILISATEURS" --duree "$DUREE" --json "$SORTIE/consultations.json"
echo "Mémoire résidente des processus gunicorn (Ko) :"
ps -o rss= --ppid "$G" | awk '{s+=$1; n++} END {print n " travailleurs, total " s " Ko"}'
