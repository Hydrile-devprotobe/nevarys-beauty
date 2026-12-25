#!/usr/bin/env bash
# LOT 08 — recette LOCALE isolée, données FICTIVES, accessible UNIQUEMENT depuis cet ordinateur (ports liés à 127.0.0.1).
# Ce n'est PAS une recette en ligne : rien n'est joignable depuis un téléphone ni depuis Internet.
#
#   scripts/lot08/recette_locale.sh demarrer       construit et démarre (migrations, catalogue fictif, simulations activées)
#   scripts/lot08/recette_locale.sh profils        crée/rafraîchit les profils de test (mots de passe aléatoires affichés UNE fois ICI)
#   scripts/lot08/recette_locale.sh arreter        arrête sans effacer les données
#   scripts/lot08/recette_locale.sh reinitialiser  arrête ET efface la base et les volumes de recette (données fictives seulement)
#
# Adresses : BEAUTY http://beauty.localhost:8000 · WORKSHOP http://workshop.localhost:8000 · AFFILIÉS http://beauty.localhost:8000/affilies/
#            courriels capturés http://localhost:8025. Option MFA=0 : désactive le second facteur (local fictif seulement).
# Aucun paiement, retrait, SMS ni e-mail réel : prestataire simulé, canaux simulés, aucune sortie réseau de paiement.
set -euo pipefail
cd "$(dirname "$0")/../.."
export NEVARYS_RETRAITS_SIMULATION=1 NEVARYS_COMMISSIONS_AFFILIES_SIMULATION=1 NEVARYS_COD_SIMULATION=1 NEVARYS_AFFILIE_CANAL=simule
if [ "${MFA:-1}" = 0 ]; then NEVARYS_MFA_OBLIGATOIRE=0; else NEVARYS_MFA_OBLIGATOIRE=1; fi
export NEVARYS_MFA_OBLIGATOIRE
DC=(docker compose)

profils() {
  MDP_PROFILS=$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')
  "${DC[@]}" exec -T -e MDP_PROFILS="$MDP_PROFILS" web python manage.py shell --no-imports -c "
import os
from accounts import mfa, personnes
from accounts.models import PersonneEquipe, User
from accounts.roles import DIRECTION, FINANCE, LOGISTIQUE, VENTES, synchroniser_roles
from django.contrib.auth.models import Group
from django.conf import settings
if settings.NEVARYS_ENV not in ('local', 'test', 'recette'):
    raise SystemExit('Profils de recette refusés hors environnements local, test et recette.')
mdp = os.environ['MDP_PROFILS']
synchroniser_roles()
profils = [('direction1', DIRECTION), ('direction2', DIRECTION), ('finance1', FINANCE), ('finance2', FINANCE),
           ('ventes1', VENTES), ('logistique1', LOGISTIQUE)]
for nom, role in profils:
    email = f'recette.{nom}@nevarys.test'
    u, _c = User.objects.get_or_create(email=email, defaults={'first_name': nom.capitalize(), 'last_name': 'Recette'})
    u.set_password(mdp); u.is_active = u.is_staff = True; u.save()  # sans is_staff, WORKSHOP refuse la connexion
    u.groups.add(Group.objects.get(name=role))
    if not mfa.a_mfa_actif(u):
        mfa.ouvrir_fenetre_enrolement(u)  # 24 h pour activer le second facteur, comme à la création dans WORKSHOP
    p = PersonneEquipe.objects.filter(libelle=f'Personne fictive {nom}').first() or PersonneEquipe.objects.create(libelle=f'Personne fictive {nom}', cree_par=u)
    if not p.liens.filter(statut='approuve').exists() and not u.liens_personne.filter(statut__in=['propose','approuve']).exists():
        personnes.amorcer_lien(u, p, motif='Amorçage de recette locale fictive (aucune identité réelle)')
print('profils prêts')
"
  cat <<TXT

Profils de test (identifiant = adresse ; MÊME mot de passe pour les six, affiché une seule fois, à ne pas conserver) :
  recette.direction1@nevarys.test  recette.direction2@nevarys.test  (Direction)
  recette.finance1@nevarys.test    recette.finance2@nevarys.test    (Finance)
  recette.ventes1@nevarys.test     (Ventes)       recette.logistique1@nevarys.test (Logistique)
  Mot de passe : $MDP_PROFILS
Trois personnes distinctes pour un retrait : revue = finance1, approbation = direction1, soumission = finance2.
Second facteur : TOTP à la première connexion WORKSHOP (dans les 24 h ; relancer « profils » rouvre ce délai), puis
passkey pour la Direction et la Finance (MFA=0 au démarrage désactive les deux, en local seulement).
Espace affilié : créez une candidature sur http://beauty.localhost:8000/affilies/ puis validez-la avec direction1 (WORKSHOP › Affiliés).
Les retraits simulés restent FERMÉS tant qu'une activation à quatre yeux n'est pas faite (WORKSHOP › Finance › Retraits › Paramètres).
TXT
}

case "${1:-}" in
  demarrer)
    "${DC[@]}" up --build -d
    for _ in $(seq 1 90); do curl -fsS -o /dev/null -H "Host: beauty.localhost" http://127.0.0.1:8000/ && break; sleep 2; done
    "${DC[@]}" exec -T web python manage.py nevarys_seed_demo
    echo "Recette locale prête : http://beauty.localhost:8000 · http://workshop.localhost:8000 · http://beauty.localhost:8000/affilies/"
    echo "Étape suivante : scripts/lot08/recette_locale.sh profils" ;;
  profils) profils ;;
  arreter) "${DC[@]}" down ;;
  reinitialiser) "${DC[@]}" down -v; echo "Base et volumes de recette locale effacés (données fictives)." ;;
  *) sed -n 2,13p "$0"; exit 2 ;;
esac
