#!/usr/bin/env bash
# Deux serveurs d'audit sur la même base locale jetable :
#   :8000 second facteur désactivé (parcours WORKSHOP), :8001 second facteur exigé (écrans MFA).
# PostgreSQL local : prévoir max_connections ≥ 200 (6 navigateurs en parallèle).
set -Eeuo pipefail
cd "$(dirname "$0")/../.."
mkdir -p var/responsive
pkill -f "runserver 127.0.0.1:800" || true; sleep 1
export PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings
uv run python manage.py collectstatic --noinput -v0
(NEVARYS_MFA_OBLIGATOIRE=0 nohup uv run python manage.py runserver 127.0.0.1:8000 --noreload >var/responsive/serveur-8000.log 2>&1 &)
(NEVARYS_MFA_OBLIGATOIRE=1 nohup uv run python manage.py runserver 127.0.0.1:8001 --noreload >var/responsive/serveur-8001.log 2>&1 &)
for _ in $(seq 1 30); do curl -s -o /dev/null -H "Host: beauty.localhost" http://127.0.0.1:8000/ && break; sleep 1; done
echo "serveurs d'audit prêts"
