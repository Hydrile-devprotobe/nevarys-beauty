"""API mobile v1 — devis serveur, paiement mixte, commandes du client, annulation, retour, avis, justificatif."""

import json

from django.test import TestCase

from accounts.roles import DIRECTION
from accounts.tests.outils import client_beauty, creer_compte
from customers import services as comptes
from customers.tests.test_comptes import inscrit
from giftcards import services as cartes
from orders.models import Commande
from payments.tests.outils import catalogue, prestataire_repond
from promotions.models import Promotion, StatutPromotion
from reviews.models import Avis

LIGNES = [{"sku": "SERUM-30", "quantity": 1, "expectedUnitAmount": 10000}]


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=20, montant=10000)
        _nav, self.client_compte = inscrit(email="aicha@example.com")
        _nav2, self.autre = inscrit(email="autre@example.com")
        self.jeton = comptes.creer_jeton(self.client_compte)
        self.jeton_autre = comptes.creer_jeton(self.autre)
        self.api = client_beauty()
        self.direction = creer_compte(email="d@example.com", role=DIRECTION)

    def entete(self, jeton=None):
        return {"HTTP_AUTHORIZATION": f"Bearer {jeton or self.jeton}"}

    def post(self, chemin, corps, jeton=None, **extra):
        e = self.entete(jeton) if jeton != "" else {}
        return self.api.post(chemin, json.dumps(corps), content_type="application/json", **e, **extra)

    def get(self, chemin, jeton=None):
        return self.api.get(chemin, **self.entete(jeton))

    def corps_commande(self, cle="cle-12345678", **extra):
        return {
            "lines": LIGNES,
            "customer": {
                "name": "Aïcha Ngono",
                "phone": "+237699000000",
                "area": "Akwa",
                "landmark": "",
                "email": "aicha@example.com",
            },
            "country": "CM",
            "currency": "XAF",
            "zoneId": "douala-pilote",
            "operator": "mtn",
            "expectedAmount": 11500,
            "acceptedTerms": True,
            **extra,
        }

    def commander(self, cle="cle-12345678", jeton="", **extra):
        corps = self.corps_commande(**extra)
        e = self.entete(jeton) if jeton else {}
        return self.api.post(
            "/api/checkouts", json.dumps(corps), content_type="application/json", HTTP_IDEMPOTENCY_KEY=cle, **e
        )

    def commande_livree(self):
        r = self.commander(jeton=self.jeton)
        self.assertEqual(r.status_code, 201, r.content)
        c = Commande.objects.get(reference=r.json()["reference"])
        prestataire_repond(c.tentatives.get(), "complete")
        c.refresh_from_db()
        c.statut_logistique = "livree"
        c.save(update_fields=["statut_logistique"])
        return c


class DevisTests(Base):
    def devis(self, **extra):
        return self.post(
            "/api/cart/quote", {"lines": [{"sku": "SERUM-30", "quantity": 1}], "zoneId": "douala-pilote", **extra}, ""
        ).json()

    def test_devis_total_serveur_avec_livraison(self):
        d = self.devis()
        self.assertEqual((d["subtotal"], d["deliveryFee"], d["total"], d["blocking"]), (10000, 1500, 11500, False))

    def test_code_promo_valide_et_invalide(self):
        Promotion.objects.create(
            nom="Dix",
            slug="dix",
            type="code",
            code="DIX",
            type_remise="pourcentage",
            valeur=10,
            statut=StatutPromotion.ACTIVE,
        )
        self.assertEqual(self.devis(promoCode="dix")["discount"], 1000)
        self.assertEqual(self.devis(promoCode="dix")["total"], 10500)
        faux = self.devis(promoCode="NOPE")
        self.assertEqual((faux["discount"], bool(faux["promoError"])), (0, True))

    def test_paiement_mixte_carte_cadeau(self):
        _carte, code = cartes.offrir(4000, self.direction, "Test")
        d = self.devis(giftCardCode=code)
        self.assertEqual((d["giftCard"]["applied"], d["total"], d["paidInFull"]), (4000, 7500, False))
        _grande, code2 = cartes.offrir(50000, self.direction, "Test")
        self.assertTrue(self.devis(giftCardCode=code2)["paidInFull"])
        self.assertTrue(self.devis(giftCardCode="0000000000000000")["giftCard"]["error"])

    def test_stock_insuffisant_et_sku_inconnu_bloquent(self):
        d = self.post("/api/cart/quote", {"lines": [{"sku": "SERUM-30", "quantity": 999}]}, "").json()
        self.assertTrue(d["blocking"])
        d = self.post("/api/cart/quote", {"lines": [{"sku": "NOPE", "quantity": 1}]}, "").json()
        self.assertEqual(d["lines"][0]["error"], "unavailable")
        self.assertEqual(self.post("/api/cart/quote", {"lines": []}, "").status_code, 422)


class PaiementEtCommandesTests(Base):
    def test_commande_rattachee_au_titulaire_du_jeton(self):
        r = self.commander(jeton=self.jeton)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Commande.objects.get().client_id, self.client_compte.pk)
        # Rejeu de la même clé : même commande, aucun doublon.
        self.assertEqual(self.commander(jeton=self.jeton).status_code, 200)
        self.assertEqual(Commande.objects.count(), 1)

    def test_invite_sans_jeton_reste_possible(self):
        r = self.commander()
        self.assertEqual(r.status_code, 201)
        self.assertIsNone(Commande.objects.get().client_id)

    def test_paiement_mixte_debite_la_carte_et_reduit_le_mobile_money(self):
        carte, code = cartes.offrir(4000, self.direction, "Test")
        r = self.commander(giftCardCode=code, expectedAmount=7500, jeton=self.jeton)
        self.assertEqual((r.status_code, r.json()["amount"]), (201, 7500))
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 0)

    def test_carte_couvrant_tout_regle_sans_mobile_money(self):
        carte, code = cartes.offrir(50000, self.direction, "Test")
        r = self.commander(giftCardCode=code, expectedAmount=0, jeton=self.jeton)
        self.assertEqual((r.status_code, r.json()["status"], r.json()["amount"]), (201, "paid", 0))
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 50000 - 11500)

    def test_total_obsolete_refuse_en_409_sans_debit(self):
        carte, code = cartes.offrir(4000, self.direction, "Test")
        r = self.commander(giftCardCode=code, expectedAmount=11500)
        self.assertEqual(r.status_code, 409)
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 4000)

    def test_code_promo_invalide_refuse_en_422(self):
        r = self.commander(promoCode="NOPE")
        self.assertEqual((r.status_code, r.json()["error"]), (422, "promo"))
        self.assertEqual(Commande.objects.count(), 0)

    def test_liste_detail_et_cloisonnement(self):
        self.commander(jeton=self.jeton)
        reference = Commande.objects.get().reference
        self.assertEqual(self.get("/api/orders").json()["items"][0]["reference"], reference)
        self.assertEqual(self.get("/api/orders", self.jeton_autre).json()["items"], [])
        detail = self.get(f"/api/orders/{reference}").json()
        self.assertEqual(
            (detail["amounts"]["subtotal"], detail["lines"][0]["sku"], detail["canCancel"]), (10000, "SERUM-30", True)
        )
        self.assertEqual(self.get(f"/api/orders/{reference}", self.jeton_autre).status_code, 404)
        self.assertEqual(self.api.get("/api/orders").status_code, 401)

    def test_annulation_par_le_titulaire_uniquement(self):
        self.commander(jeton=self.jeton)
        reference = Commande.objects.get().reference
        self.assertEqual(self.post(f"/api/orders/{reference}/cancel", {}, self.jeton_autre).status_code, 404)
        r = self.post(f"/api/orders/{reference}/cancel", {"reason": "Erreur"})
        self.assertEqual((r.status_code, r.json()["cancelled"]), (200, True))
        self.assertEqual(self.post(f"/api/orders/{reference}/cancel", {}).status_code, 409)


class ApresVenteTests(Base):
    def test_justificatif_pdf_apres_paiement_seulement(self):
        r = self.commander(jeton=self.jeton)
        c = Commande.objects.get(reference=r.json()["reference"])
        self.assertEqual(self.get(f"/api/orders/{c.reference}/receipt").status_code, 404)
        prestataire_repond(c.tentatives.get(), "complete")
        pdf = self.get(f"/api/orders/{c.reference}/receipt")
        self.assertEqual((pdf.status_code, pdf["Content-Type"]), (200, "application/pdf"))
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        self.assertEqual(self.get(f"/api/orders/{c.reference}/receipt", self.jeton_autre).status_code, 404)

    def test_avis_apres_livraison_un_seul_par_article(self):
        c = self.commande_livree()
        r = self.post(
            f"/api/orders/{c.reference}/reviews", {"sku": "SERUM-30", "rating": 5, "title": "Top", "text": "Parfait"}
        )
        self.assertEqual((r.status_code, r.json()["status"]), (201, "en_attente"))
        self.assertEqual(
            self.post(f"/api/orders/{c.reference}/reviews", {"sku": "SERUM-30", "rating": 4}).status_code, 409
        )
        self.assertEqual(
            self.post(f"/api/orders/{c.reference}/reviews", {"sku": "SERUM-30", "rating": "x"}).status_code, 422
        )
        self.assertEqual(Avis.objects.count(), 1)

    def test_avis_refuse_avant_livraison(self):
        r = self.commander(jeton=self.jeton)
        reference = r.json()["reference"]
        self.assertEqual(
            self.post(f"/api/orders/{reference}/reviews", {"sku": "SERUM-30", "rating": 5}).status_code, 409
        )

    def test_retour_d_un_article_livre_puis_remboursement(self):
        c = self.commande_livree()
        detail = self.get(f"/api/orders/{c.reference}").json()
        self.assertTrue(detail["canReturn"])
        self.assertEqual(detail["lines"][0]["returnableQuantity"], 1)
        r = self.post(
            f"/api/orders/{c.reference}/return",
            {
                "type": "retour",
                "message": "Flacon abîmé",
                "items": [{"sku": "SERUM-30", "quantity": 1, "reason": "defaut"}],
            },
        )
        self.assertEqual(r.status_code, 201, r.content)
        # La quantité est consommée : un second retour identique est refusé.
        self.assertEqual(
            self.post(
                f"/api/orders/{c.reference}/return",
                {"type": "retour", "items": [{"sku": "SERUM-30", "quantity": 1, "reason": "defaut"}]},
            ).status_code,
            409,
        )
        rem = self.post(f"/api/orders/{c.reference}/refund-request", {"message": "Merci de me rembourser"})
        self.assertEqual(rem.status_code, 201)
        self.assertEqual(
            self.post(f"/api/orders/{c.reference}/refund-request", {"message": "Encore une demande"}).status_code, 409
        )

    def test_retour_corps_invalide(self):
        c = self.commande_livree()
        self.assertEqual(self.post(f"/api/orders/{c.reference}/return", {"type": "retour"}).status_code, 422)


class DevisZoneEtPaiementTests(Base):
    def test_produit_limite_a_d_autres_zones_bloque_le_devis(self):
        from catalog.tests.fabriques import zone as fabrique_zone

        autre = fabrique_zone(self.marche, slug="yaounde-pilote", frais=2000)
        self.variante.produit.zones_autorisees.add(autre)
        d = self.post(
            "/api/cart/quote", {"lines": [{"sku": "SERUM-30", "quantity": 1}], "zoneId": "douala-pilote"}, ""
        ).json()
        self.assertEqual((d["lines"][0]["error"], d["blocking"]), ("zone_not_allowed", True))
        ok = self.post(
            "/api/cart/quote", {"lines": [{"sku": "SERUM-30", "quantity": 1}], "zoneId": "yaounde-pilote"}, ""
        ).json()
        self.assertFalse(ok["blocking"])

    def test_detail_d_une_commande_en_attente_expose_le_paiement_et_les_motifs(self):
        r = self.commander(jeton=self.jeton)
        detail = self.get(f"/api/orders/{r.json()['reference']}").json()
        self.assertTrue(detail["paymentUrl"])
        self.assertIn("defaut", [m["code"] for m in detail["returnReasons"]])
        self.post(f"/api/orders/{r.json()['reference']}/cancel", {})
        self.assertIsNone(self.get(f"/api/orders/{r.json()['reference']}").json()["paymentUrl"])
