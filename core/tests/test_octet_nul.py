"""Un octet nul dans une adresse, un formulaire ou un corps JSON est refusé, jamais transmis à PostgreSQL (E02-I)."""

from django.test import TestCase

from accounts.roles import DIRECTION
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from catalog.tests.fabriques import marche_cm, produit_complet


class OctetNul(TestCase):
    def setUp(self):
        marche_cm()
        produit_complet()

    def test_recherches_publiques(self):
        nav = client_beauty()
        for chemin in ("/boutique/?q=", "/recherche/?q=", "/recherche/resultats/?q=", "/boutique/?categorie="):
            reponse = nav.get(f"{chemin}%00abc")
            self.assertEqual(reponse.status_code, 400, chemin)
            self.assertIn("default-src 'self'", reponse.headers["Content-Security-Policy"])
            self.assertLess(nav.get(f"{chemin}abc").status_code, 400, chemin)

    def test_pages_workshop(self):
        nav = client_workshop()
        connecter(nav, creer_compte(role=DIRECTION))
        for chemin in ("/catalogue/?q=", "/stock/?q=", "/commandes/?commande=", "/finance/?q=", "/recherche/?q="):
            self.assertEqual(nav.get(f"{chemin}%00abc").status_code, 400, chemin)
            self.assertEqual(nav.get(f"{chemin}abc").status_code, 200, chemin)

    def test_formulaire(self):
        nav = client_beauty()
        for corps, code in (({"code": "ABC\0"}, 400), ({"code": "ABC"}, 302)):
            self.assertEqual(nav.post("/panier/code/", corps).status_code, code)

    def test_corps_json(self):
        nav = client_beauty()
        entetes = {"content_type": "application/json", "headers": {"Idempotency-Key": "cle-octet-nul-1"}}
        reponse = nav.post("/api/checkouts", b'{"customer":{"name":"A\\u0000"}}', **entetes)
        self.assertEqual((reponse.status_code, reponse.json()["error"]), (422, "invalid_body"))
        reponse = nav.post("/api/account/register", b'{"email":"a\\u0000@x.cm"}', content_type="application/json")
        self.assertEqual(reponse.status_code, 422)

    def test_formulaire_multipart_envoye_a_l_api(self):
        """Le filtre ne lit pas le corps à la place de l'API : elle refuse elle-même ce qu'elle n'attend pas."""
        nav = client_beauty()
        for chemin in ("/api/account/register", "/api/account/token", "/api/cart/quote", "/api/checkouts"):
            for corps in ({"a": "b"}, {"a": "b\0"}):
                self.assertEqual(nav.post(chemin, corps).status_code, 422, chemin)
        with self.settings(NEVARYS_PAIEMENT_ADAPTATEUR="simule"):  # signature absente : refus, pas une erreur
            self.assertEqual(nav.post("/paiements/notifications/simule/", {"a": "b"}).status_code, 403)
