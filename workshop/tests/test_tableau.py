"""Tableau de bord WORKSHOP : tuiles selon le rôle, sans donnée client."""

from django.test import TestCase
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_workshop, connecter, creer_compte
from catalog import publication
from catalog.tests.fabriques import marche_cm, produit_complet, zone
from payments.tests.outils import passer_commande, prestataire_repond


class TableauTests(TestCase):
    def setUp(self):
        marche = marche_cm()
        zone(marche)
        rupture = produit_complet(slug="ambre", sku="AMBRE-30", stock=0)
        publication.publier(rupture, None)

    def _page(self, role, email):
        client = client_workshop()
        connecter(client, creer_compte(email=email, role=role))
        return client.get("/").content.decode()

    def test_tuiles_direction(self):
        from payments.tests.outils import catalogue

        marche, _z, _v = catalogue(stock=3)
        commande, tentative = passer_commande(marche)
        prestataire_repond(tentative, "complete")
        commande.refresh_from_db()
        page = self._page(DIRECTION, "d@nevarys.test")
        self.assertIn("Commande à préparer", page)
        self.assertIn("?file=apreparer", page)
        self.assertIn("Commandes payées (7 jours)", page)
        self.assertIn("AMBRE-30", page)  # rupture
        self.assertIn("Campagne active", page)
        self.assertIn("Accueil : contenu permanent", page)
        self.assertNotIn(commande.nom, page)  # aucune donnée client
        self.assertNotIn(commande.telephone, page)
        self.assertLess(commande.paye_le, timezone.now())

    def test_tuiles_par_role(self):
        page = self._page(CATALOGUE, "c@nevarys.test")
        self.assertIn("Campagne active", page)
        self.assertNotIn("Commandes payées", page)
        self.assertNotIn("SKU en rupture", page)
        page = self._page(LOGISTIQUE, "l@nevarys.test")
        self.assertIn("SKU en rupture", page)
        self.assertIn("Commande", page)
        self.assertNotIn("Campagne active", page)
