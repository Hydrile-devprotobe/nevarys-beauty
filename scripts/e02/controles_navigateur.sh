#!/usr/bin/env bash
# E02-N (R-145, R-147) — contrôles navigateur à lancer avant livraison, hors CI distante : gestes.js, barres.js,
# tables.js et, avec --mobile, la recette de l'application (export web) natif.js avec son audit d'accessibilité.
# Données fictives, bases PostgreSQL créées puis supprimées par ce script, serveurs locaux arrêtés à la fin.
#   NEVARYS_BASE_ADMIN=postgres://utilisateur:motdepasse@127.0.0.1:5432/postgres scripts/e02/controles_navigateur.sh [--mobile]
# Prérequis : uv sync ; Playwright et Chromium ; pour --mobile : npm ci dans mobile/, ports 80 et 443 libres,
# AXE=<chemin de axe.min.js> (axe-core 4.10.3, comme scripts/lot02/package.json).
set -Eeuo pipefail
cd "$(dirname "$0")/../.."
: "${NEVARYS_BASE_ADMIN:?adresse PostgreSQL locale avec droit de créer des bases requise}"
case "$NEVARYS_BASE_ADMIN" in *@127.0.0.1*|*@localhost*) ;; *) echo "base locale uniquement" >&2; exit 2 ;; esac
MOBILE=; [ "${1:-}" = --mobile ] && MOBILE=1
globaux="$(npm root -g)"
export NODE_PATH="${NODE_PATH:+$NODE_PATH:}$globaux"
if [ -n "$MOBILE" ]; then
  AXE="${AXE:-$(node -p "require.resolve('axe-core/axe.min.js')" 2>/dev/null || true)}"
  [ -f "$AXE" ] || { echo "AXE introuvable : la recette mobile exige son audit d'accessibilité" >&2; exit 2; }
  export AXE
fi

T="$(mktemp -d)"; BASE="nevarys_nav_$$"; BASE_MOB="nevarys_mob_nav_$$"; PIDS=()  # donnees_mobile.py exige nevarys_mob…
export PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings UV_FROZEN=1
export NEVARYS_RETRAITS_SIMULATION=1 NEVARYS_MFA_OBLIGATOIRE=0
export NEVARYS_MEDIA_ROOT="$T/media" NEVARYS_MEDIA_PUBLIC_ROOT="$T/media-public"
base() { uv run python - "$NEVARYS_BASE_ADMIN" "$@" <<'PY'
import sys
import psycopg

admin, action, nom = sys.argv[1:4]
with psycopg.connect(admin, autocommit=True) as c:
    c.execute(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)')
    if action == "creer":
        c.execute(f'CREATE DATABASE "{nom}"')
PY
}
fin() {
  for p in "${PIDS[@]}"; do kill -- "-$p" 2>/dev/null || true; done
  base supprimer "$BASE" || true; [ -z "$MOBILE" ] || base supprimer "$BASE_MOB" || true
  rm -f var/responsive/fixtures*.json; cp -p "$T"/fixtures*.json var/responsive/ 2>/dev/null || true
  rm -rf "$T"
}
# Les scripts de données écrivent var/responsive/fixtures*.json pour la base jetable : le jeu local est mis de côté
# avant, puis remis en place à la fin (sinon il désigne des commandes et une clé qui n'existent plus).
mkdir -p var/responsive; cp -p var/responsive/fixtures*.json "$T"/ 2>/dev/null || true
trap fin EXIT
url() { echo "${NEVARYS_BASE_ADMIN%/*}/$1"; }
manage() { uv run python manage.py "$@"; }
script() { manage shell -c "exec(open('$1').read())"; }
servir() { # port [variables…] : serveur dans son propre groupe de processus
  local port=$1; shift
  env "$@" setsid uv run python manage.py runserver "127.0.0.1:$port" --noreload >"$T/serveur-$port.log" 2>&1 &
  PIDS+=($!)
  for _ in $(seq 1 60); do curl -s -o /dev/null -H "Host: beauty.localhost" "http://127.0.0.1:$port/" && return; sleep 0.5; done
  echo "serveur $port non démarré" >&2; tail -5 "$T/serveur-$port.log" >&2; return 1
}
KO=0
controle() { local nom=$1; shift; if "$@" >"$T/$nom.log" 2>&1; then echo "OK    $nom : $(tail -1 "$T/$nom.log")"; else KO=$((KO+1)); echo "ÉCHEC $nom"; grep -E "KO|✘|Error" "$T/$nom.log" | head -10; fi; }

PORT="${PORT_AUDIT:-8010}"
base creer "$BASE"; export DATABASE_URL; DATABASE_URL="$(url "$BASE")"
manage migrate --noinput -v0
mkdir -p var/responsive/sessions; rm -f var/responsive/sessions/*-"$PORT".json
for f in scripts/responsive/donnees_audit.py scripts/responsive/donnees_v7.py scripts/r2/donnees_r2.py scripts/e02/visuel/donnees.py; do
  script "$f" >"$T/donnees.log" 2>&1 || { echo "données : $f en échec" >&2; tail -5 "$T/donnees.log" >&2; exit 1; }
done
manage collectstatic --noinput -v0
servir "$PORT"
export PORT_AUDIT="$PORT"
controle gestes timeout 300 node scripts/e02/visuel/gestes.js
controle barres timeout 300 node scripts/e02/visuel/barres.js
controle tables timeout 600 node scripts/e02/visuel/tables.js

if [ -n "$MOBILE" ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=beauty.localhost -addext "subjectAltName=DNS:beauty.localhost" \
    -keyout "$T/tls.key" -out "$T/tls.crt" 2>/dev/null
  (cd mobile && EXPO_NO_TELEMETRY=1 EXPO_OFFLINE=1 CI=1 EXPO_PUBLIC_API_URL=https://beauty.localhost/api \
    EXPO_PUBLIC_PAYMENT_HOSTS=beauty.localhost EXPO_PUBLIC_RECETTE_WEB=1 \
    timeout 900 npx --no-install expo export --clear --platform web --output-dir "$T/web") >"$T/export.log" 2>&1 ||
    { echo "export mobile en échec" >&2; tail -10 "$T/export.log" >&2; exit 1; }
  base creer "$BASE_MOB"; DATABASE_URL="$(url "$BASE_MOB")"
  export NEVARYS_BEAUTY_URL=https://beauty.localhost
  manage migrate --noinput -v0
  manage nevarys_seed_demo >/dev/null
  script scripts/e02/visuel/donnees_mobile.py >/dev/null
  servir 8005
  DIST="$T/web" TLS_DIR="$T" ORIGINE_PORT=8005 setsid node mobile/tests/web-recette/proxy.js >"$T/proxy.log" 2>&1 &
  PIDS+=($!); sleep 1
  mkdir -p "$T/captures"
  controle natif env AUDIT=1 timeout 400 node mobile/tests/web-recette/natif.js "$T/captures"
fi
echo "BILAN : $KO contrôle(s) en échec"; [ "$KO" = 0 ]
