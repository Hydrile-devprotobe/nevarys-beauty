"""API mobile v1 — coffrets, Box (configurateur) et abonnements à renouvellement manuel."""

import json

from boxes.models import Abonnement
from boxes.tests.test_abonnements import BaseBox
from customers import services as comptes
from customers.tests.test_comptes import inscrit
from orders.models import Commande
from payments.tests.outils import prestataire_repond

ADRESSE = {"fullName": "Aïcha Ngono", "phone": "699000000", "zoneId": "douala-pilote", "area": "Akwa"}


class ApiBoxTests(BaseBox):
    def setUp(self):
        super().setUp()
        self.jeton = comptes.creer_jeton(self.client_obj)
        _nav, autre = inscrit(email="autre@example.com")
        self.jeton_autre = comptes.creer_jeton(autre)

    def req(self, methode, chemin, corps=None, jeton=None):
        extra = {"HTTP_AUTHORIZATION": f"Bearer {jeton or self.jeton}"} if jeton != "" else {}
        if corps is None:
            return getattr(self.nav, methode)(chemin, **extra)
        return getattr(self.nav, methode)(chemin, json.dumps(corps), content_type="application/json", **extra)

    def test_catalogue_des_box_et_configurateur(self):
        liste = self.req("get", "/api/boxes", jeton="").json()["items"]
        self.assertEqual([b["slug"] for b in liste], ["box-mensuelle"])
        fiche = self.req("get", "/api/boxes/box-mensuelle", jeton="").json()
        self.assertEqual(
            (fiche["choose"], fiche["price"], len(fiche["options"]), len(fiche["fixed"])), (1, 25000, 2, 1)
        )
        self.assertEqual({f["label"] for f in fiche["formulas"]}, {"Mensuelle", "Trimestrielle"})
        self.assertEqual(self.req("get", "/api/boxes/inconnue", jeton="").status_code, 404)

    def test_validation_du_configurateur_cote_serveur(self):
        url = "/api/boxes/box-mensuelle/validate"
        self.assertTrue(self.req("post", url, {"selection": ["B-1"]}, "").json()["valid"])
        self.assertFalse(self.req("post", url, {"selection": []}, "").json()["valid"])
        self.assertFalse(self.req("post", url, {"selection": ["B-1", "C-1"]}, "").json()["valid"])
        self.assertFalse(self.req("post", url, {"selection": ["A-1"]}, "").json()["valid"])  # pas une option

    def test_souscription_renvoie_la_commande_a_payer(self):
        r = self.req(
            "post",
            "/api/subscriptions",
            {"formulaId": self.mensuelle.pk, "selection": ["B-1"], "address": ADRESSE, "operator": "mtn"},
        )
        self.assertEqual(r.status_code, 201, r.content)
        corps = r.json()
        self.assertEqual(
            (corps["subscription"]["status"], corps["subscription"]["manualRenewal"]), ("en_attente", True)
        )
        self.assertEqual(corps["order"]["status"], "pending")
        self.assertTrue(corps["order"]["paymentUrl"])
        commande = Commande.objects.get(reference=corps["order"]["reference"])
        self.assertEqual(commande.client_id, self.client_obj.pk)
        prestataire_repond(commande.tentatives.get(), "complete")
        actif = self.req("get", f"/api/subscriptions/{corps['subscription']['id']}").json()
        self.assertEqual(actif["status"], "actif")

    def test_doublon_selection_invalide_et_adresse_invalide(self):
        corps = {"formulaId": self.mensuelle.pk, "selection": ["B-1"], "address": ADRESSE, "operator": "mtn"}
        self.assertEqual(self.req("post", "/api/subscriptions", corps).status_code, 201)
        self.assertEqual(self.req("post", "/api/subscriptions", corps).status_code, 409)
        self.assertEqual(
            self.req("post", "/api/subscriptions", {**corps, "selection": []}, self.jeton_autre).status_code, 409
        )
        self.assertEqual(
            self.req("post", "/api/subscriptions", {**corps, "address": {"area": ""}}, self.jeton_autre).status_code,
            422,
        )
        self.assertEqual(
            self.req("post", "/api/subscriptions", {**corps, "formulaId": 99999}, self.jeton_autre).status_code, 404
        )

    def test_suspension_reprise_resiliation_et_cloisonnement(self):
        corps = {"formulaId": self.mensuelle.pk, "selection": ["B-1"], "address": ADRESSE, "operator": "mtn"}
        pk = self.req("post", "/api/subscriptions", corps).json()["subscription"]["id"]
        commande = Commande.objects.get()
        prestataire_repond(commande.tentatives.get(), "complete")
        self.assertEqual(self.req("get", f"/api/subscriptions/{pk}", jeton=self.jeton_autre).status_code, 404)
        self.assertEqual(self.req("post", f"/api/subscriptions/{pk}/suspend", {}, self.jeton_autre).status_code, 404)
        self.assertEqual(self.req("post", f"/api/subscriptions/{pk}/suspend", {}).json()["status"], "suspendu")
        self.assertEqual(self.req("post", f"/api/subscriptions/{pk}/suspend", {}).status_code, 409)
        self.assertEqual(self.req("post", f"/api/subscriptions/{pk}/resume", {}).json()["status"], "actif")
        self.assertEqual(self.req("post", f"/api/subscriptions/{pk}/cancel", {}).json()["status"], "resilie")
        self.assertEqual(self.req("post", f"/api/subscriptions/{pk}/cancel", {}).status_code, 409)

    def test_renouvellement_hors_fenetre_refuse_et_aucun_prelevement(self):
        corps = {"formulaId": self.mensuelle.pk, "selection": ["B-1"], "address": ADRESSE, "operator": "mtn"}
        pk = self.req("post", "/api/subscriptions", corps).json()["subscription"]["id"]
        prestataire_repond(Commande.objects.get().tentatives.get(), "complete")
        r = self.req("post", f"/api/subscriptions/{pk}/pay", {})
        self.assertEqual((r.status_code, r.json()["error"]), (409, "subscription_refused"))
        self.assertEqual(Abonnement.objects.get(pk=pk).echeances.filter(payee_le__isnull=False).count(), 1)

    def test_authentification_requise(self):
        self.assertEqual(self.req("get", "/api/subscriptions", jeton="").status_code, 401)
