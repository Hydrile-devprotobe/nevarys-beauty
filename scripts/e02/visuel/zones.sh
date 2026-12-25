#!/usr/bin/env bash
# E02 partie 03 V02 (C08) — zones contractuelles des 24 écrans, reproductibles : base neuve, données FICTIVES dans
# l'ordre complet (donnees_workshop.py compris : sans lui, un bandeau de codes de secours décale W02 et W08),
# captures au format natif des maquettes puis mesure. Base créée puis supprimée, serveur local arrêté à la fin.
#   NEVARYS_BASE_ADMIN=postgres://utilisateur:motdepasse@127.0.0.1:5432/postgres \
#     scripts/e02/visuel/zones.sh <dossier des 24 maquettes> <dossier de sortie neuf>
# La mesure lit des images : elle demande NumPy et Pillow, hors des dépendances du projet (PY_IMAGES, python3).
# Code de retour : 0 seulement si les 24 écrans sont mesurés et toutes leurs zones présentes avec IoU >= 0,5.
# Ne pas lancer en même temps qu'un autre contrôle navigateur : ils partagent var/responsive/fixtures*.json.
set -Eeuo pipefail
[ "$#" = 2 ] || { echo "usage : $0 <maquettes> <sortie>" >&2; exit 2; }
REFS="$(realpath "$1")"; mkdir -p "$2"; SORTIE="$(realpath "$2")"
cd "$(dirname "$0")/../../.."
PY_IMAGES="${PY_IMAGES:-python3}"
"$PY_IMAGES" -c 'import numpy, PIL' 2>/dev/null ||
  { echo "NumPy et Pillow requis : désignez un interpréteur qui les a avec PY_IMAGES" >&2; exit 2; }
: "${NEVARYS_BASE_ADMIN:?adresse PostgreSQL locale avec droit de créer des bases requise}"
case "$NEVARYS_BASE_ADMIN" in *@127.0.0.1*|*@localhost*) ;; *) echo "base locale uniquement" >&2; exit 2 ;; esac
globaux="$(npm root -g)"
export NODE_PATH="${NODE_PATH:+$NODE_PATH:}$globaux"
export PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings UV_FROZEN=1
export NEVARYS_RETRAITS_SIMULATION=1 NEVARYS_MFA_OBLIGATOIRE=0 PORT_AUDIT="${PORT_AUDIT:-8006}"
T="$(mktemp -d)"; BASE="nevarys_zones_$$"; PID=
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
  [ -z "$PID" ] || kill -- "-$PID" 2>/dev/null || true
  base supprimer "$BASE" || true
  rm -f var/responsive/fixtures*.json var/responsive/sessions/*-"$PORT_AUDIT".json
  cp -p "$T"/fixtures*.json var/responsive/ 2>/dev/null || true
  rm -rf "$T"
}
mkdir -p var/responsive/sessions; cp -p var/responsive/fixtures*.json "$T"/ 2>/dev/null || true
trap fin EXIT
manage() { uv run python manage.py "$@"; }

base creer "$BASE"; export DATABASE_URL="${NEVARYS_BASE_ADMIN%/*}/$BASE"
manage migrate --noinput -v0
rm -f var/responsive/sessions/*-"$PORT_AUDIT".json
for f in scripts/responsive/donnees_audit.py scripts/responsive/donnees_v7.py scripts/r2/donnees_r2.py \
  scripts/e02/visuel/donnees.py scripts/e02/visuel/donnees_workshop.py; do
  manage shell -c "exec(open('$f').read())" >"$T/donnees.log" 2>&1 ||
    { echo "données : $f en échec" >&2; tail -5 "$T/donnees.log" >&2; exit 1; }
done
manage shell <scripts/e02/visuel/reassort.py >/dev/null
manage collectstatic --noinput -v0
setsid uv run python manage.py runserver "127.0.0.1:$PORT_AUDIT" --noreload >"$T/serveur.log" 2>&1 &
PID=$!
for _ in $(seq 1 60); do curl -s -o /dev/null -H "Host: beauty.localhost" "http://127.0.0.1:$PORT_AUDIT/" && break; sleep 0.5; done
mkdir -p "$SORTIE/captures" "$SORTIE/mesures"
timeout 600 node scripts/e02/visuel/captures.js "$SORTIE/captures" >"$SORTIE/captures.log" 2>&1 ||
  { echo "captures en échec" >&2; tail -5 "$SORTIE/captures.log" >&2; exit 1; }
{ echo "Commit $(git rev-parse HEAD), $(date -u '+%F %H:%M UTC'), base neuve, données fictives"
  timeout 300 "$PY_IMAGES" scripts/e02/visuel/mesurer.py "$REFS" "$SORTIE/captures" "$SORTIE/mesures"
} >"$SORTIE/zones.txt" 2>&1 || { echo "mesure en échec" >&2; tail -5 "$SORTIE/zones.txt" >&2; exit 1; }
uv run python - "$SORTIE/mesures/mesures.json" <<'PY'
import json
import sys

lignes = json.load(open(sys.argv[1], encoding="utf-8"))
total = sum(r["zones"] for r in lignes)
bonnes = sum(r["zones_iou_05"] for r in lignes)
presentes = sum(r["zones_presentes"] for r in lignes)
sous = [(r["id"], f"{r['zones_iou_05']}/{r['zones']}") for r in lignes if r["zones_iou_05"] < r["zones"]]
print(f"écrans {len(lignes)} ; zones {total} ; présentes {presentes} ; IoU >= 0,5 : {bonnes} ; sous le seuil : {sous}")
sys.exit(0 if len(lignes) == 24 and presentes == bonnes == total else 1)
PY
