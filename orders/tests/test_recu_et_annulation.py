"""B063 paiement annulé (libellé client distinct) et B065 reçu de paiement."""

from django.test import TestCase

from accounts.tests.outils import client_beauty
from orders import services as cs
from payments.tests.outils import catalogue, passer_commande, prestataire_repond


class RecuEtAnnulation(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=20)
        self.c, self.t = passer_commande(self.marche)
        self.jeton = cs.jeton_de(self.c)

    def test_paiement_annule_chez_le_prestataire_a_son_libelle(self):
        prestataire_repond(self.t, "canceled")
        page = client_beauty().get(f"/suivi/{self.jeton}/").content.decode()
        self.assertIn("Paiement annulé", page)
        self.assertIn("data-paiement-annule", page)
        self.assertIn("aucun montant", page)
        self.assertIn('value="panier"', page)  # reprise du panier proposée
        self.assertNotIn("Reçu de paiement", page)

    def test_refus_garde_le_libelle_de_refus(self):
        prestataire_repond(self.t, "failed")
        page = client_beauty().get(f"/suivi/{self.jeton}/").content.decode()
        self.assertNotIn("data-paiement-annule", page)
        self.assertIn("Paiement refusé", page)

    def test_recu_reserve_aux_commandes_payees(self):
        nav = client_beauty()
        self.assertEqual(nav.get(f"/suivi/{self.jeton}/recu/").status_code, 404)
        prestataire_repond(self.t, "complete")
        reponse = nav.get(f"/suivi/{self.jeton}/recu/")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("no-store", reponse["Cache-Control"])
        page = reponse.content.decode()
        self.c.refresh_from_db()
        self.assertIn("Reçu de paiement", page)
        self.assertIn(self.t.reference_marchande, page)
        self.assertIn("ne constitue pas une facture fiscale", page)
        self.assertIn("noindex", page)
        self.assertIn(f"/suivi/{self.jeton}/recu/", nav.get(f"/suivi/{self.jeton}/").content.decode())

    def test_recu_jeton_inconnu(self):
        self.assertEqual(client_beauty().get("/suivi/inconnu/recu/").status_code, 404)
