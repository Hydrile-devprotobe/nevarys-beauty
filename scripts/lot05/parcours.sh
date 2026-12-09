#!/usr/bin/env bash
# LOT 05 — base de recette FICTIVE (jetable), comptes Direction et Finance fictifs et un affilié actif fictif
# (mots de passe aléatoires propres à l'exécution, jamais écrits ni affichés), règle HYPOTHÉTIQUE approuvée, six
# ventes fictives livrées et payées, commissions SIMULÉES ; serveur local puis parcours navigateur des écrans
# WORKSHOP « Commissions » (Finance et Affiliés) et des pages de l'espace affilié du LOT 05 aux 10 largeurs.
# Aucun déploiement, aucun service externe, aucun argent réel, aucune donnée réelle.
# Prérequis : DATABASE_URL vers une base JETABLE, dépendances Python (uv) et Node (scripts/lot02/node_modules).
set -euo pipefail
cd "$(dirname "$0")/../.."
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-nevarys.settings.local}"
PORT="${PORT:-8768}"
SORTIE="${SORTIE:-}"
MANAGE=(uv run --frozen python manage.py)
MDP=$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')
export MDP

"${MANAGE[@]}" migrate --noinput -v0
"${MANAGE[@]}" nevarys_seed_demo >/dev/null
"${MANAGE[@]}" shell --no-imports -c "
import os
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from accounts.roles import DIRECTION, FINANCE, synchroniser_roles
from affiliation import comptes, cycle
from affiliation.models import ParametresAffiliation
from catalog.tests.fabriques import marche_cm, zone
from commissions import services
from commissions.models import ParametresCommission, RegleCommission
from commissions.tests.outils import vente
synchroniser_roles()
U = get_user_model()
def compte(email, role):
    u, _ = U.objects.get_or_create(email=email, defaults={'is_staff': True})
    u.set_password(os.environ['MDP']); u.is_staff = True; u.save(); u.groups.add(Group.objects.get(name=role))
    return u
d = compte('recette-direction@example.com', DIRECTION)
f = compte('recette-finance@example.com', FINANCE)
p = ParametresAffiliation.courants(); p.candidatures_ouvertes = True; p.capture_publique = False; p.save()
a = comptes.candidater(email='recette-affilie@example.com', mot_de_passe=os.environ['MDP'], nom_affiche='Recette A.',
    telephone='699 00 20 01', canal='whatsapp', charte=True, reseau='recette-l05')
comptes.soumettre(a.pk); cycle.decider(a.pk, acteur=d, action='valider')
RegleCommission.objects.create(version='H-RECETTE', taux_pour_dix_mille=500, delai_validation_jours=14,
    effet_le=timezone.now() - timedelta(days=90), motif='Hypothèse fictive de recette, non décision commerciale',
    proposee_par=f, approuvee_par=d, approuvee_le=timezone.now() - timedelta(days=91), statut='approuvee')
pc = ParametresCommission.courants(); pc.programme_actif = True; pc.save()
for i in range(6):
    c, _a = vente(marche_cm(), zone(marche_cm()), a, quand=timezone.now() - timedelta(days=5 + 5 * i))
    services.traiter_commande(c.pk)
print('Données fictives prêtes')
"
NEVARYS_MFA_OBLIGATOIRE=0 NEVARYS_BEAUTY_URL="http://beauty.localhost:$PORT" "${MANAGE[@]}" runserver "127.0.0.1:$PORT" --noreload \
  >/tmp/nevarys-lot05-serveur.log 2>&1 &
SERVEUR=$!
trap 'kill $SERVEUR 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do
  curl -fsS -o /dev/null -H "Host: beauty.localhost" "http://127.0.0.1:$PORT/" && break
  sleep 1
done
NODE_PATH="$PWD/scripts/lot02/node_modules" BASE="http://beauty.localhost:$PORT" WBASE="http://workshop.localhost:$PORT" \
  SORTIE="$SORTIE" node scripts/lot05/commissions_lot05.js
