#!/usr/bin/env bash
# LOT 03 — base de recette FICTIVE, comptes de recette fictifs par rôle (mots de passe aléatoires propres à cette
# exécution, jamais écrits ni affichés), serveur local, puis parcours WORKSHOP dans Chromium aux 10 largeurs.
# Aucun déploiement, aucun service externe, aucune donnée réelle. Encaissement à la livraison SIMULÉ (drapeau local).
# Prérequis : DATABASE_URL vers une base JETABLE, dépendances Python (uv) et Node (scripts/lot02/node_modules).
set -euo pipefail
cd "$(dirname "$0")/../.."
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-nevarys.settings.local}"
PORT="${PORT:-8766}"
SORTIE="${SORTIE:-}"
MANAGE=(uv run --frozen python manage.py)
MDP=$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')
export MDP

"${MANAGE[@]}" migrate --noinput -v0
"${MANAGE[@]}" nevarys_seed_demo >/dev/null
"${MANAGE[@]}" shell --no-imports -c "
import os
from datetime import time
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from accounts.roles import DIRECTION, VENTES, FINANCE, LOGISTIQUE, synchroniser_roles
from catalog.models import Variante
from reservations import services as rs
from reservations.models import PlageHoraire
synchroniser_roles()
for email, role in [('recette-direction@example.com', DIRECTION), ('recette-ventes@example.com', VENTES),
                    ('recette-finance@example.com', FINANCE), ('recette-logistique@example.com', LOGISTIQUE)]:
    u, _ = get_user_model().objects.get_or_create(email=email, defaults={'is_staff': True})
    u.set_password(os.environ['MDP']); u.is_staff = True; u.save()
    u.groups.add(Group.objects.get(name=role))
rs.modifier_parametres({'mode_actif': True}, acteur=None)
for j in range(7):
    PlageHoraire.objects.get_or_create(jour=j, ouverture=time(0), fermeture=time(23, 59))
v = next(v for v in Variante.objects.select_related('produit').order_by('pk') if rs.reservable(v))
for tel in ('699007001', '699007002'):
    rs.creer_demande(rs.DonneesDemande(sku=v.sku, quantite=1, telephone=tel, prenom='Ines', nom='Fictive',
                     ville='Douala', quartier='Akwa'), canal='en_ligne', cle_idempotence=None, reseau='203.0.113.9')
print('Données fictives prêtes')
"
NEVARYS_MFA_OBLIGATOIRE=0 NEVARYS_COD_SIMULATION=1 "${MANAGE[@]}" runserver "127.0.0.1:$PORT" --noreload \
  >/tmp/nevarys-lot03-serveur.log 2>&1 &
SERVEUR=$!
trap 'kill $SERVEUR 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do
  curl -fsS -o /dev/null -H "Host: workshop.localhost" "http://127.0.0.1:$PORT/comptes/connexion/" && break
  sleep 1
done
NODE_PATH="$PWD/scripts/lot02/node_modules" WBASE="http://workshop.localhost:$PORT" SORTIE="$SORTIE" \
  node scripts/lot03/workshop_lot03.js
