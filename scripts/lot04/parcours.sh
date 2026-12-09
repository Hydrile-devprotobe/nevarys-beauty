#!/usr/bin/env bash
# LOT 04 — base de recette FICTIVE, un affilié actif fictif et un compte Direction fictif (mots de passe aléatoires
# propres à cette exécution, jamais écrits ni affichés), serveur local, puis parcours navigateur de l'espace affilié
# et de la rubrique WORKSHOP « Affiliés » aux 10 largeurs. Aucun déploiement, aucun service externe, aucune donnée réelle.
# Prérequis : DATABASE_URL vers une base JETABLE, dépendances Python (uv) et Node (scripts/lot02/node_modules).
set -euo pipefail
cd "$(dirname "$0")/../.."
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-nevarys.settings.local}"
PORT="${PORT:-8767}"
SORTIE="${SORTIE:-}"
MANAGE=(uv run --frozen python manage.py)
MDP=$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')
export MDP

"${MANAGE[@]}" migrate --noinput -v0
"${MANAGE[@]}" nevarys_seed_demo >/dev/null
"${MANAGE[@]}" shell --no-imports -c "
import os
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from accounts.roles import DIRECTION, synchroniser_roles
from affiliation import comptes, cycle, liens
from affiliation.models import ParametresAffiliation
synchroniser_roles()
u, _ = get_user_model().objects.get_or_create(email='recette-direction@example.com', defaults={'is_staff': True})
u.set_password(os.environ['MDP']); u.is_staff = True; u.save()
u.groups.add(Group.objects.get(name=DIRECTION))
p = ParametresAffiliation.courants()
p.candidatures_ouvertes = True; p.capture_publique = False; p.save()
for i, (e, t) in enumerate([('recette-affilie@example.com', '699 00 10 01'), ('recette-candidat@example.com', '699 00 10 02')]):
    a = comptes.candidater(email=e, mot_de_passe=os.environ['MDP'], nom_affiche=f'Recette {i}', telephone=t,
                           canal='whatsapp', charte=True, reseau=f'recette-{i}')
    comptes.soumettre(a.pk)
    if i == 0:
        cycle.decider(a.pk, acteur=u, action='valider')
        liens.creer_lien(a.pk, produit_slug='', canal='whatsapp')
print('Données fictives prêtes')
"
NEVARYS_MFA_OBLIGATOIRE=0 NEVARYS_BEAUTY_URL="http://beauty.localhost:$PORT" "${MANAGE[@]}" runserver "127.0.0.1:$PORT" --noreload \
  >/tmp/nevarys-lot04-serveur.log 2>&1 &
SERVEUR=$!
trap 'kill $SERVEUR 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do
  curl -fsS -o /dev/null -H "Host: beauty.localhost" "http://127.0.0.1:$PORT/" && break
  sleep 1
done
NODE_PATH="$PWD/scripts/lot02/node_modules" BASE="http://beauty.localhost:$PORT" WBASE="http://workshop.localhost:$PORT" \
  SORTIE="$SORTIE" node scripts/lot04/affilies_lot04.js
