#!/usr/bin/env bash
# LOT 05 (R-60) — deux profils, mêmes conditions réseau que le LOT 04 :
#  1. « lot04 » : serveur de développement, fichiers statiques NON compressés (référence du LOT 04) ;
#  2. « statiques-production » : WhiteNoise, fichiers compressés gzip et empreintes (nevarys.settings.perf).
# Base JETABLE (DATABASE_URL) ; aucune donnée réelle ; aucun service externe.
set -euo pipefail
cd "$(dirname "$0")/../.."
MANAGE=(uv run --frozen python manage.py)
export NEVARYS_PERF_STATIC_ROOT="${NEVARYS_PERF_STATIC_ROOT:-$(mktemp -d)}"
DJANGO_SETTINGS_MODULE=nevarys.settings.local "${MANAGE[@]}" migrate --noinput -v0
attendre() { for _ in $(seq 1 60); do curl -fsS -o /dev/null -H "Host: beauty.localhost" "http://127.0.0.1:$1/affilies/" && return 0; sleep 1; done; return 1; }

DJANGO_SETTINGS_MODULE=nevarys.settings.local "${MANAGE[@]}" runserver 127.0.0.1:8781 --noreload >/tmp/nevarys-perf-lot04.log 2>&1 &
S1=$!
trap 'kill $S1 ${S2:-} 2>/dev/null || true' EXIT
attendre 8781
NODE_PATH="$PWD/scripts/lot02/node_modules" BASE="http://beauty.localhost:8781" PROFIL="lot04 (statiques non compressés)" \
  node scripts/lot05/perf_reseau_lent.js
kill $S1

DJANGO_SETTINGS_MODULE=nevarys.settings.perf "${MANAGE[@]}" collectstatic --noinput -v0
DJANGO_SETTINGS_MODULE=nevarys.settings.perf "${MANAGE[@]}" runserver 127.0.0.1:8782 --noreload --nostatic \
  >/tmp/nevarys-perf-prod.log 2>&1 &
S2=$!
attendre 8782
NODE_PATH="$PWD/scripts/lot02/node_modules" BASE="http://beauty.localhost:8782" PROFIL="statiques-production (gzip WhiteNoise)" \
  node scripts/lot05/perf_reseau_lent.js
