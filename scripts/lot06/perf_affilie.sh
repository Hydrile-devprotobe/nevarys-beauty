#!/usr/bin/env bash
# LOT 06 — LCP de l'espace affilié authentifié en réseau dégradé ÉMULÉ, profil « statiques de production » (gzip WhiteNoise),
# mêmes conditions que les LOTS 04 et 05. Base JETABLE (DATABASE_URL), données fictives, mot de passe aléatoire non affiché.
set -euo pipefail
cd "$(dirname "$0")/../.."
MANAGE=(uv run --frozen python manage.py)
export NEVARYS_PERF_STATIC_ROOT="${NEVARYS_PERF_STATIC_ROOT:-$(mktemp -d)}"
MDP=$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')
export MDP EMAIL="recette-affilie@example.com"
DJANGO_SETTINGS_MODULE=nevarys.settings.local "${MANAGE[@]}" migrate --noinput -v0
DJANGO_SETTINGS_MODULE=nevarys.settings.local "${MANAGE[@]}" shell --no-imports -c "
import os
from affiliation import comptes
from affiliation.models import Affilie
from retraits.tests.outils import preparer
class T: pass
t = T(); preparer(t, solde=80000)
comptes.changer_mot_de_passe(t.a1.pk, os.environ['MDP'])
Affilie.objects.filter(pk=t.a1.pk).update(email=os.environ['EMAIL'])
"
DJANGO_SETTINGS_MODULE=nevarys.settings.perf "${MANAGE[@]}" collectstatic --noinput -v0
NEVARYS_RETRAITS_SIMULATION=1 DJANGO_SETTINGS_MODULE=nevarys.settings.perf "${MANAGE[@]}" runserver 127.0.0.1:8783 --noreload --nostatic \
  >/tmp/nevarys-perf-lot06.log 2>&1 &
S=$!
trap 'kill $S 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do curl -fsS -o /dev/null -H "Host: beauty.localhost" "http://127.0.0.1:8783/affilies/" && break; sleep 1; done
NODE_PATH="$PWD/scripts/lot02/node_modules" BASE="http://beauty.localhost:8783" PROFIL="statiques-production (gzip WhiteNoise), authentifié" \
  node scripts/lot06/perf_affilie.js
