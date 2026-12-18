"""LOT R2 — données FICTIVES complémentaires pour la recette visuelle LOCALE (base jetable uniquement).

    PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings \\
      uv run python manage.py shell -c "exec(open('scripts/r2/donnees_r2.py').read())"

Complète var/responsive/fixtures.json (donnees_audit.py) : affilié actif, lien, client connecté.
Aucun paiement, retrait ni notification réels ; mots de passe de test publics du dépôt.
"""

import json
from pathlib import Path

from django.contrib.auth import get_user_model

from accounts.roles import DIRECTION
from affiliation import comptes, cycle, liens
from affiliation.tests.outils import MDP, ouvrir

ouvrir()
directeur = get_user_model().objects.get(email="direction@nevarys.test")
assert directeur.groups.filter(name=DIRECTION).exists()
from affiliation.models import Affilie  # noqa: E402

a = Affilie.objects.filter(email="r2.affilie@example.com").first()
if a is None:
    a = comptes.candidater(
        email="r2.affilie@example.com",
        mot_de_passe=MDP,
        nom_affiche="Alicia K.",
        telephone="699 11 22 33",
        canal="whatsapp",
        charte=True,
        reseau="r2-reseau-fictif",
    )
    comptes.soumettre(a.pk)
    cycle.decider(a.pk, acteur=directeur, action="valider")
    a.refresh_from_db()
if not a.liens.exists():
    liens.creer_lien(a.pk, produit_slug="", canal="whatsapp")
f = Path("var/responsive/fixtures.json")
d = json.loads(f.read_text())
d.update(affilie_email=a.email, affilie_mdp=MDP, affilie_code=str(a.pk))
f.write_text(json.dumps(d))
print("affilié R2 prêt", a.pk)
