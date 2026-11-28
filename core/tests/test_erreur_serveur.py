"""B120 / W179 : une exception réelle dans une vue produit la page 500 autonome de chaque surface."""

from unittest import mock

from django.test import TestCase, override_settings

from accounts.roles import DIRECTION
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte


@override_settings(DEBUG=False, DEBUG_PROPAGATE_EXCEPTIONS=False)
class ErreurServeur(TestCase):
    def test_beauty(self):
        nav = client_beauty(raise_request_exception=False)
        with mock.patch("storefront.views._contexte", side_effect=RuntimeError("panne simulée")):
            reponse = nav.get("/")
        self.assertEqual(reponse.status_code, 500)
        page = reponse.content.decode()
        self.assertIn("Service momentanément indisponible", page)
        self.assertIn("Votre panier et vos commandes sont conservés", page)
        self.assertNotIn("panne simulée", page)  # aucun détail technique
        self.assertNotIn("Traceback", page)

    def test_workshop(self):
        compte = creer_compte(role=DIRECTION)
        nav = client_workshop(raise_request_exception=False)
        connecter(nav, compte)
        with mock.patch("workshop.views._indicateurs", side_effect=RuntimeError("panne simulée")):
            reponse = nav.get("/")
        self.assertEqual(reponse.status_code, 500)
        page = reponse.content.decode()
        self.assertIn("Erreur serveur", page)
        self.assertIn("Aucune action n’a été confirmée", page)
        self.assertIn("noindex", page)
        self.assertNotIn("panne simulée", page)
