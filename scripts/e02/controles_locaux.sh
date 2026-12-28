#!/usr/bin/env bash
# E02-N — équivalent local de .github/workflows/ci.yml : mêmes commandes, sur la machine, sans GitHub ni dépense.
#   NEVARYS_BASE_ADMIN=postgres://utilisateur:motdepasse@127.0.0.1:5432/postgres scripts/e02/controles_locaux.sh [job…]
# Jobs : mobile deploiement tests navigateur interface image (tous par défaut). Code retour 1 si une étape échoue.
# Prérequis : uv, Node 22, Docker, shellcheck, Chromium de Playwright déjà installé (ce script n'en installe pas).
# Variables : SHELLCHECK (binaire), SANS_INSTALL=1 (garder les dépendances installées),
#   BUILD_SECRET (valeur de --secret pour docker build, si le réseau impose sa propre autorité de certification).
# Données fictives, bases PostgreSQL locales jetables, conteneurs et volumes supprimés à la fin.
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
: "${NEVARYS_BASE_ADMIN:?adresse PostgreSQL locale avec droit de créer des bases requise}"
case "$NEVARYS_BASE_ADMIN" in *@127.0.0.1*|*@localhost*) ;; *) echo "base locale uniquement" >&2; exit 2 ;; esac
SHELLCHECK="${SHELLCHECK:-shellcheck}"
export UV_FROZEN=1
T="$(mktemp -d)"; SUFFIXE="ci_local_$$"; BASES=(); ECHECS=()
IMAGE_LOCALE="nevarys:$SUFFIXE"; CONTENEUR="nevarys-web-$SUFFIXE"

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
url() { echo "${NEVARYS_BASE_ADMIN%/*}/$1"; }
fin() {
  docker rm -f "$CONTENEUR" >/dev/null 2>&1 || true
  docker volume rm "medias-$SUFFIXE" "medias-public-$SUFFIXE" >/dev/null 2>&1 || true
  docker image rm "$IMAGE_LOCALE" >/dev/null 2>&1 || true
  for b in "${BASES[@]}"; do base supprimer "$b" || true; done
  rm -rf "$T"
}
trap fin EXIT
etape() { # nom commande… : une étape en échec n'arrête pas les autres, comme des jobs distincts
  local nom=$1; shift
  echo "== $nom"
  if "$@"; then echo "OK     $nom"; else echo "ÉCHEC  $nom"; ECHECS+=("$nom"); return 1; fi
}
nouvelle_base() { BASES+=("$1"); base creer "$1"; }
dans() { (cd "$1" && shift && "$@"); }

job_mobile() {
  [ -n "${SANS_INSTALL:-}" ] || etape "mobile : npm ci" dans mobile npm ci || return
  etape "mobile : npm run typecheck" dans mobile npm run typecheck
  etape "mobile : npm test" dans mobile npm test
}

compose_de_production() {
  mkdir -p "$T/etc" && cp deploy/web.env.example "$T/etc/web.env" && cp deploy/db.env.example "$T/etc/db.env" || return
  sed -e 's#^IMAGE=.*#IMAGE=registre.invalid/nevarys@sha256:0000000000000000000000000000000000000000000000000000000000000000#' \
      -e 's#^NEVARYS_JETON_CONTROLE=.*#NEVARYS_JETON_CONTROLE=ci#' deploy/.env.example >"$T/compose.env" || return
  NEVARYS_CONFIG="$T/etc" docker compose -f deploy/compose.prod.yml --env-file "$T/compose.env" config --quiet
}
job_deploiement() {
  etape "deploiement : shellcheck" "$SHELLCHECK" -x -S warning deploy/scripts/*.sh scripts/e02/*.sh
  etape "deploiement : compose de production" compose_de_production
  etape "deploiement : image Caddy" docker build ${BUILD_SECRET:+--secret "$BUILD_SECRET"} -t localhost/nevarys-caddy:2.11.9-n1 deploy/caddy-image
  etape "deploiement : Caddyfile" docker run --rm -v "$PWD/deploy/Caddyfile:/etc/caddy/Caddyfile:ro" \
    -e NEVARYS_BEAUTY_HOST=boutique.ci.nevarys.cm -e NEVARYS_WORKSHOP_HOST=atelier.ci.nevarys.cm \
    -e NEVARYS_TLS_MODE=internal -e NEVARYS_JETON_CONTROLE=ci \
    localhost/nevarys-caddy:2.11.9-n1 caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
  etape "deploiement : accès restreint appliqué par Caddy" scripts/e02/verifier_acces_caddy.sh
  etape "deploiement : image de la répétition" construire || return
  etape "deploiement : release répétée sur une pile ancienne" scripts/e02/exercice_mise_a_niveau.sh "$IMAGE_LOCALE"
}

job_tests() {
  [ -n "${SANS_INSTALL:-}" ] || etape "tests : uv sync --frozen" uv sync --frozen || return
  etape "tests : ruff check ." uv run ruff check .
  etape "tests : ruff format --check ." uv run ruff format --check .
  nouvelle_base "nevarys_tests_$SUFFIXE" || return
  local -x DATABASE_URL DJANGO_SETTINGS_MODULE=nevarys.settings.test
  DATABASE_URL="$(url "nevarys_tests_$SUFFIXE")"
  etape "tests : manage.py check --fail-level WARNING" uv run python manage.py check --fail-level WARNING
  etape "tests : makemigrations --check --dry-run" uv run python manage.py makemigrations --check --dry-run
  etape "tests : migrate --noinput" uv run python manage.py migrate --noinput -v0
  etape "tests : coverage run manage.py test --noinput" uv run coverage run manage.py test --noinput
  etape "tests : coverage report --skip-covered --fail-under=85" uv run coverage report --skip-covered --fail-under=85
}

job_navigateur() {
  [ -n "${SANS_INSTALL:-}" ] || etape "navigateur : dépendances" dans scripts/lot02 npm ci || return
  local -x DATABASE_URL DJANGO_SETTINGS_MODULE=nevarys.settings.local SORTIE
  nouvelle_base "nevarys_resa_$SUFFIXE" || return
  DATABASE_URL="$(url "nevarys_resa_$SUFFIXE")"; SORTIE="$T/captures"
  etape "navigateur : parcours réservation et WORKSHOP" bash scripts/lot02/parcours.sh
  nouvelle_base "nevarys_passkeys_$SUFFIXE" || return
  DATABASE_URL="$(url "nevarys_passkeys_$SUFFIXE")"; SORTIE="$T/captures/passkeys"
  etape "navigateur : passkeys WORKSHOP" bash scripts/e02/passkeys_navigateur.sh
}

job_interface() {
  [ -n "${SANS_INSTALL:-}" ] || etape "interface : dépendances" dans scripts/lot02 npm ci || return
  [ -n "${SANS_INSTALL:-}" ] || etape "interface : npm ci (mobile)" dans mobile npm ci || return
  etape "interface : gestes, barres, tableaux, recette mobile" env NEVARYS_BASE_ADMIN="$NEVARYS_BASE_ADMIN" \
    NODE_PATH="$PWD/scripts/lot02/node_modules" AXE="$PWD/scripts/lot02/node_modules/axe-core/axe.min.js" \
    scripts/e02/controles_navigateur.sh --mobile
}

construire() { # seul le contenu du commit entre dans l'image, comme après un checkout neuf
  git archive HEAD | docker build ${BUILD_SECRET:+--secret "$BUILD_SECRET"} --target runtime --tag "$IMAGE_LOCALE" -
}
refus_sans_configuration() {
  if docker run --rm "$IMAGE_LOCALE" python manage.py check >/dev/null 2>&1; then
    echo "La production a démarré sans secrets ni hôtes." >&2; return 1
  fi
}
configuration_ephemere() {
  {
    echo "DJANGO_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(64))')"
    echo "NEVARYS_CLE_LIMITES=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
    echo "NEVARYS_PROXY_COUNT=0"
    echo "NEVARYS_ENV=recette"
    echo "NEVARYS_BEAUTY_HOST=boutique.ci.nevarys.cm"
    echo "NEVARYS_WORKSHOP_HOST=atelier.ci.nevarys.cm"
    echo "DATABASE_URL=$(url "nevarys_image_$SUFFIXE")"
  } >"$T/ci.env" && chmod 600 "$T/ci.env"
}
servir_image() {
  local run=(docker run --rm --network host --env-file "$T/ci.env")
  "${run[@]}" "$IMAGE_LOCALE" python manage.py check --deploy --fail-level WARNING || return
  "${run[@]}" "$IMAGE_LOCALE" python manage.py migrate --noinput -v0 || return
  "${run[@]}" -v "medias-$SUFFIXE:/data/medias" -v "medias-public-$SUFFIXE:/data/medias-public" "$IMAGE_LOCALE" \
    python manage.py nevarys_seed_demo >/dev/null || return
  docker run -d --name "$CONTENEUR" --network host --env-file "$T/ci.env" -v "medias-$SUFFIXE:/data/medias" \
    -v "medias-public-$SUFFIXE:/data/medias-public" "$IMAGE_LOCALE" >/dev/null || return
  for _ in $(seq 1 60); do
    [ "$(docker inspect -f '{{.State.Health.Status}}' "$CONTENEUR")" = healthy ] && return 0
    sleep 2
  done
  return 1
}
job_image() {
  etape "image : construction" construire || return
  etape "image : démarrage refusé sans configuration" refus_sans_configuration
  nouvelle_base "nevarys_image_$SUFFIXE" || return
  configuration_ephemere || return
  etape "image : check --deploy, migrations puis Gunicorn" servir_image || return
  etape "image : recette HTTP de production" python3 scripts/verifier_http.py --production --catalogue --achat --campagnes \
    --beauty boutique.ci.nevarys.cm --workshop atelier.ci.nevarys.cm
  [ -n "${SANS_INSTALL:-}" ] || [ -d mobile/node_modules ] || etape "image : npm ci" dans mobile npm ci || return
  etape "image : recette du client mobile (npm run test:recette)" env NEVARYS_RECETTE_API=https://boutique.ci.nevarys.cm/api \
    NEVARYS_RECETTE_MANAGE="docker exec $CONTENEUR python manage.py" bash -c 'cd mobile && npm run test:recette'
  docker logs "$CONTENEUR" 2>&1 | tail -20
  docker image inspect "$IMAGE_LOCALE" --format 'Image : {{.Size}} octets'
}

JOBS=("$@"); [ ${#JOBS[@]} -gt 0 ] || JOBS=(mobile deploiement tests navigateur interface image)
for j in "${JOBS[@]}"; do
  case "$j" in mobile|deploiement|tests|navigateur|interface|image) "job_$j" ;; *) echo "job inconnu : $j" >&2; exit 2 ;; esac
done
echo "BILAN : ${#ECHECS[@]} étape(s) en échec"
for e in "${ECHECS[@]}"; do echo "  - $e"; done
[ ${#ECHECS[@]} -eq 0 ]
