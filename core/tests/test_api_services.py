"""API mobile v1 — achat de carte cadeau, assistance sur commande, appareils push (préparation, aucun envoi)."""

import json

from accounts.roles import DIRECTION
from accounts.tests.outils import client_beauty, creer_compte
from core.tests.test_api_commandes import Base
from giftcards import services as cartes
from giftcards.models import CarteCadeau
from messaging.models import AppareilPush
from orders.models import Commande, DemandeSAV
from payments.tests.outils import prestataire_repond


class CartesApiTests(Base):
    def test_offres_publiques(self):
        r = self.api.get("/api/gift-cards/offers").json()
        self.assertTrue(r["amounts"])
        self.assertGreater(r["validityMonths"], 0)

    def test_achat_active_la_carte_apres_paiement_verifie(self):
        montant = cartes.montants_proposes()[0]
        r = self.post(
            "/api/gift-cards/purchase",
            {
                "amount": montant,
                "operator": "mtn",
                "acceptedTerms": True,
                "phone": "699000000",
                "recipientName": "Awa",
                "message": "Joyeux anniversaire",
            },
        )
        self.assertEqual(r.status_code, 201, r.content)
        corps = r.json()
        self.assertTrue(corps["paymentUrl"])
        carte = CarteCadeau.objects.get()
        self.assertEqual((carte.statut, carte.proprietaire_id), ("en_attente", self.client_compte.pk))
        self.assertEqual(self.get("/api/gift-cards").json()["cards"], [])  # invisible tant que non payée
        prestataire_repond(Commande.objects.get().tentatives.get(), "complete")
        carte.refresh_from_db()
        self.assertEqual((carte.statut, carte.solde), ("active", montant))
        detail = self.get(f"/api/gift-cards/{carte.reference}").json()
        self.assertEqual((detail["balance"], detail["usable"]), (montant, True))
        self.assertEqual(self.get(f"/api/gift-cards/{carte.reference}", self.jeton_autre).status_code, 404)

    def test_montant_non_propose_et_conditions_obligatoires(self):
        r = self.post(
            "/api/gift-cards/purchase", {"amount": 1234, "operator": "mtn", "acceptedTerms": True, "phone": "699000000"}
        )
        self.assertEqual((r.status_code, r.json()["error"]), (422, "invalid_card_purchase"))
        self.assertEqual(self.post("/api/gift-cards/purchase", {"amount": 25000, "operator": "mtn"}).status_code, 422)
        self.assertEqual(CarteCadeau.objects.count(), 0)

    def test_achat_exige_un_jeton(self):
        self.assertEqual(self.post("/api/gift-cards/purchase", {"amount": 25000}, "").status_code, 401)

    def test_une_carte_offerte_s_ajoute_puis_se_consulte(self):
        _c, code = cartes.offrir(25000, creer_compte(email="dir@example.com", role=DIRECTION), "Test")
        self.assertEqual(self.post("/api/gift-cards/add", {"code": code}).status_code, 201)
        reference = self.get("/api/gift-cards").json()["cards"][0]["reference"]
        self.assertEqual(self.get(f"/api/gift-cards/{reference}").json()["balance"], 25000)


class AssistanceEtAppareilsTests(Base):
    def test_assistance_livraison_cree_un_ticket_sav(self):
        r = self.commander(jeton=self.jeton)
        reference = r.json()["reference"]
        ok = self.post(f"/api/orders/{reference}/support", {"type": "livraison", "message": "Le livreur ne répond pas"})
        self.assertEqual(ok.status_code, 201, ok.content)
        self.assertEqual(DemandeSAV.objects.get().type, "livraison")
        self.assertEqual(
            self.post(f"/api/orders/{reference}/support", {"type": "retour", "message": "xxxxxxxx"}).status_code, 422
        )
        self.assertEqual(
            self.post(f"/api/orders/{reference}/support", {"type": "autre", "message": "x"}).status_code, 422
        )
        self.assertEqual(
            self.post(
                f"/api/orders/{reference}/support", {"type": "autre", "message": "Question"}, self.jeton_autre
            ).status_code,
            404,
        )

    def test_enregistrement_d_un_appareil_sans_aucun_envoi(self):
        corps = {
            "token": "ExponentPushToken[abcdefghijklmnop]",
            "platform": "android",
            "appVersion": "1.0.0",
            "categories": ["orders", "promotions", "inconnue"],
        }
        r = self.post("/api/devices", corps)
        self.assertEqual(
            (r.status_code, r.json()["categories"], r.json()["pushActive"]), (201, ["orders", "promotions"], False)
        )
        self.assertEqual(self.get("/api/devices").json()["pushActive"], False)
        self.assertEqual(self.post("/api/devices", {**corps, "categories": ["messages"]}).status_code, 201)
        self.assertEqual(AppareilPush.objects.count(), 1)

    def test_un_jeton_d_appareil_change_de_titulaire_sans_etre_partage(self):
        corps = {"token": "ExponentPushToken[abcdefghijklmnop]", "platform": "ios"}
        self.post("/api/devices", corps)
        self.post("/api/devices", corps, self.jeton_autre)
        self.assertEqual(AppareilPush.objects.get().client_id, self.autre.pk)
        self.assertEqual(self.get("/api/devices").json()["items"], [])

    def test_appareil_invalide_et_desinscription(self):
        self.assertEqual(self.post("/api/devices", {"token": "court", "platform": "android"}).status_code, 422)
        self.assertEqual(
            self.post(
                "/api/devices", {"token": "ExponentPushToken[abcdefghijklmnop]", "platform": "symbian"}
            ).status_code,
            422,
        )
        self.post("/api/devices", {"token": "ExponentPushToken[abcdefghijklmnop]", "platform": "android"})
        self.assertEqual(
            self.api.delete("/api/devices/ExponentPushToken[abcdefghijklmnop]", **self.entete()).status_code, 204
        )
        self.assertEqual(AppareilPush.objects.count(), 0)

    def test_suppression_du_compte_supprime_les_appareils(self):
        self.post("/api/devices", {"token": "ExponentPushToken[abcdefghijklmnop]", "platform": "android"})
        from customers import services

        services.supprimer_compte(self.client_compte)
        self.assertEqual(AppareilPush.objects.count(), 0)


# Évite l'avertissement d'import inutilisé : utilitaires partagés avec les autres suites d'API.
_ = (json, client_beauty)
