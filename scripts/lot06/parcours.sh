#!/usr/bin/env bash
# LOT 06 — base de recette FICTIVE (jetable), comptes Direction / Finance / Finance 2 et un affilié actif fictifs (mots de
# passe aléatoires propres à l'exécution, jamais écrits ni affichés), retraits simulés ACTIVÉS pour la démonstration locale
# (NEVARYS_RETRAITS_SIMULATION=1), un retrait réussi et un retrait d'issue incertaine ; serveur local puis parcours navigateur
# aux 10 largeurs. Aucun déploiement, aucun service externe, aucun argent réel, aucune donnée réelle.
set -euo pipefail
cd "$(dirname "$0")/../.."
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-nevarys.settings.local}"
PORT="${PORT:-8769}"
SORTIE="${SORTIE:-}"
MANAGE=(uv run --frozen python manage.py)
MDP=$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')
NEVARYS_PAYOUT_SECRET_SIMULE=$(python3 -c 'import secrets; print(secrets.token_hex(16))')
export MDP NEVARYS_PAYOUT_SECRET_SIMULE

"${MANAGE[@]}" migrate --noinput -v0
"${MANAGE[@]}" shell --no-imports -c "
import os
from affiliation import comptes
from retraits import services
from retraits.models import BeneficiaireRetrait
from retraits.tests.outils import beneficiaire_verifie, preparer
class T: pass
t = T(); preparer(t, solde=80000, numero='+237655000000')
for u in t.e.values():
    u.set_password(os.environ['MDP']); u.save()
comptes.changer_mot_de_passe(t.a1.pk, os.environ['MDP'])
from affiliation.models import Affilie
Affilie.objects.filter(pk=t.a1.pk).update(email=\"recette-affilie@example.com\")
for u, e in ((t.e['direction'], 'recette-direction@example.com'), (t.e['finance'], 'recette-finance@example.com')):
    u.email = e; u.save()
f, f2, d = t.e['finance'], t.e['finance2'], t.e['direction']
def lancer(cle, montant):
    r, _c = services.demander_retrait(t.a1.pk, montant, cle)
    services.revoir(r.pk, acteur=f, accepter=True); services.approuver(r.pk, acteur=d, accepter=True)
    return services.soumettre(r.pk, acteur=f2)
assert lancer('rec-1', 10000).statut == 'reussi'
BeneficiaireRetrait.objects.filter(affilie=t.a1).update(statut='remplace')
beneficiaire_verifie(t.a1, '+237655000004')
assert lancer('rec-2', 8000).statut == 'incertain'
r, _c = services.demander_retrait(t.a1.pk, 5000, 'rec-3')
services.revoir(r.pk, acteur=f, accepter=True)
print('Données fictives prêtes')
"
NEVARYS_RETRAITS_SIMULATION=1 NEVARYS_MFA_OBLIGATOIRE=0 NEVARYS_BEAUTY_URL="http://beauty.localhost:$PORT" "${MANAGE[@]}" runserver "127.0.0.1:$PORT" --noreload \
  >/tmp/nevarys-lot06-serveur.log 2>&1 &
SERVEUR=$!
trap 'kill $SERVEUR 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do
  curl -fsS -o /dev/null -H "Host: beauty.localhost" "http://127.0.0.1:$PORT/" && break
  sleep 1
done
NODE_PATH="$PWD/scripts/lot02/node_modules" BASE="http://beauty.localhost:$PORT" WBASE="http://workshop.localhost:$PORT" \
  SORTIE="$SORTIE" node "${SCRIPT_JS:-scripts/lot06/retraits_lot06.js}"
