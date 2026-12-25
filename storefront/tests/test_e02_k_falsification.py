"""E02-K K04 : montants, quantités, statuts et rôles envoyés par le client ne sont jamais crus."""

import json

from django.test import TestCase

from accounts.tests.outils import client_beauty
from customers import services as comptes
from customers.models import Client
from customers.tests.test_comptes import MDP, inscrit
from giftcards.models import CarteCadeau
from orders.models import Commande, StatutPaiement
from payments.tests.outils import catalogue, corps_api

AJOUTS = {
    "amount": 1,
    "total": 1,
    "discount": 999_999,
    "deliveryFee": 0,
    "status": "paid",
    "paymentStatus": "paid",
    "paid": True,
}


class CommandeFalsifieeTests(TestCase):
    def setUp(self):
        _marche, _zone, self.variante = catalogue(stock=50)
        self.navigateur = client_beauty()
        self.cle = 0

    def commander(self, **changements):
        corps = json.loads(corps_api())
        ligne = changements.pop("ligne", {})
        corps["lines"][0].update(ligne)
        corps.update(changements)
        self.cle += 1
        return self.navigateur.post(
            "/api/checkouts",
            json.dumps(corps),
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY=f"cle-falsifiee-{self.cle:04d}",
        )

    def test_un_prix_ou_un_total_diminue_est_refuse(self):
        for changements in ({"ligne": {"expectedUnitAmount": 1}}, {"expectedAmount": 1}, {"expectedAmount": -16000}):
            with self.subTest(changements):
                self.assertEqual(self.commander(**changements).status_code, 409)
        self.assertEqual(Commande.objects.count(), 0)

    def test_une_quantite_nulle_negative_ou_demesuree_est_refusee(self):
        for quantite in (0, -1, -1000, 10**9, "beaucoup", None):
            with self.subTest(quantite):
                self.assertIn(self.commander(ligne={"quantity": quantite}).status_code, (409, 422))
        self.assertEqual(Commande.objects.count(), 0)
        self.variante.refresh_from_db()
        self.assertEqual(self.variante.stock_reserve, 0)

    def test_les_champs_ajoutes_sont_ignores(self):
        reponse = self.commander(**AJOUTS, ligne={"unitPrice": 1, "total": 1})
        self.assertEqual(reponse.status_code, 201, reponse.content)
        commande = Commande.objects.get()
        self.assertEqual((commande.total, commande.remise, commande.frais_livraison), (16000, 0, 1500))
        self.assertEqual(commande.statut_paiement, StatutPaiement.EN_ATTENTE)
        self.assertEqual(commande.tentatives.get().montant, 16000)
        self.assertIsNone(commande.client_id)

    def test_le_devis_ne_rend_jamais_un_montant_negatif(self):
        for quantite in (-5, 0, 10**12):
            with self.subTest(quantite):
                corps = {"lines": [{"sku": "SERUM-30", "quantity": quantite}], "zoneId": "douala-pilote"}
                r = self.navigateur.post("/api/cart/quote", json.dumps(corps), content_type="application/json")
                self.assertEqual(r.status_code, 200, r.content)  # contrat : erreur portée par la ligne
                devis = r.json()
                ligne = devis["lines"][0]
                self.assertEqual((ligne["error"], ligne["available"], ligne["total"]), ("invalid_quantity", False, 0))
                self.assertEqual(devis["subtotal"], 0)
                self.assertGreaterEqual(devis["total"], 0)


class CompteFalsifieTests(TestCase):
    POUVOIRS = {
        "verified": True,
        "isStaff": True,
        "is_staff": True,
        "role": "direction",
        "level": "platine",
        "points": 100000,
        "balance": 100000,
    }

    def setUp(self):
        catalogue()

    def test_l_inscription_n_accorde_aucun_pouvoir(self):
        corps = {"email": "nouveau@example.com", "password": MDP, "acceptedTerms": True, **self.POUVOIRS}
        r = client_beauty().post("/api/account/register", json.dumps(corps), content_type="application/json")
        self.assertEqual(r.status_code, 202, r.content)
        client = Client.objects.get(email="nouveau@example.com")
        self.assertFalse(client.verifie)

    def test_le_profil_ne_change_ni_le_courriel_ni_les_droits(self):
        _nav, client = inscrit()
        entete = {"HTTP_AUTHORIZATION": f"Bearer {comptes.creer_jeton(client)}"}
        corps = {"firstName": "Awa", "email": "autre@example.com", "passwordHash": "x", **self.POUVOIRS}
        r = client_beauty().patch("/api/account/profile", json.dumps(corps), content_type="application/json", **entete)
        self.assertEqual(r.status_code, 200, r.content)
        avant, apres = client, Client.objects.get(pk=client.pk)
        self.assertEqual((apres.email, apres.mot_de_passe, apres.verifie), (avant.email, avant.mot_de_passe, True))
        self.assertEqual(apres.prenom, "Awa")

    def test_un_montant_de_carte_cadeau_non_propose_est_refuse(self):
        _nav, client = inscrit()
        entete = {"HTTP_AUTHORIZATION": f"Bearer {comptes.creer_jeton(client)}"}
        for montant in (-10000, 0, 1, 10**12, "1e9", None):
            with self.subTest(montant):
                corps = {"acceptedTerms": True, "amount": montant, "operator": "mtn", "phone": "699000000"}
                r = client_beauty().post(
                    "/api/gift-cards/purchase", json.dumps(corps), content_type="application/json", **entete
                )
                self.assertEqual(r.status_code, 422, r.content)
        self.assertEqual((Commande.objects.count(), CarteCadeau.objects.count()), (0, 0))

    def test_des_points_negatifs_ne_creent_aucun_bon(self):
        from promotions.models import Promotion

        _nav, client = inscrit()
        entete = {"HTTP_AUTHORIZATION": f"Bearer {comptes.creer_jeton(client)}"}
        avant = Promotion.objects.count()
        for points in (-100000, -1, 0, True, 10**12):
            with self.subTest(points):
                r = client_beauty().post(
                    "/api/loyalty/redeem", json.dumps({"points": points}), content_type="application/json", **entete
                )
                self.assertIn(r.status_code, (409, 422), r.content)
        self.assertEqual(Promotion.objects.count(), avant)
