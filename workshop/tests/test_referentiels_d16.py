"""D16 — le formulaire d'édition d'un référentiel est prérempli (régression trouvée en parcours Chromium)."""

from django.test import TestCase

from accounts.roles import CATALOGUE
from accounts.tests.outils import client_workshop, connecter, creer_compte
from catalog.models import Marque
from catalog.tests.fabriques import marche_cm, zone


class PrechargementTests(TestCase):
    def test_formulaire_d_edition_prerempli(self):
        zone(marche_cm())
        marque = Marque.objects.create(nom="Maison A", slug="maison-a", ordre=3, actif=False)
        nav = client_workshop()
        connecter(nav, creer_compte(email="c@nevarys.test", role=CATALOGUE))
        page = nav.get(f"/referentiels/marque/{marque.pk}/").content.decode()
        self.assertIn('value="Maison A"', page)
        self.assertIn('value="3"', page)
        self.assertNotIn("checked", page[page.index('name="actif"') - 60 : page.index('name="actif"') + 80])
