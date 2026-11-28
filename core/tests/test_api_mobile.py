"""API mobile v1 : authentification par jeton, cloisonnement par client, validations, limites d'essais."""

import json
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.roles import DIRECTION
from accounts.tests.outils import client_beauty, creer_compte
from contents.models import Contenu, QuestionFAQ
from customers.tests.test_comptes import inscrit
from giftcards import services as cartes
from loyalty import services as fidelite
from loyalty.models import ParametresFidelite, Recompense
from messaging.models import Conversation, Notification

MDP = "Prune-et-Or-2026!"


class Base(TestCase):
    def setUp(self):
        self.nav, self.client_compte = inscrit(email="aicha@example.com")
        self.api = client_beauty()
        self.direction = creer_compte(email="d@example.com", role=DIRECTION)
        self.entete = self.jeton("aicha@example.com")

    def jeton(self, email):
        r = self.api.post(
            "/api/account/token", json.dumps({"email": email, "password": MDP}), content_type="application/json"
        )
        assert r.status_code == 201, r.content
        return {"HTTP_AUTHORIZATION": f"Bearer {r.json()['token']}"}

    def get(self, chemin, entete=None):
        return self.api.get(chemin, **(self.entete if entete is None else entete))

    def post(self, chemin, corps, entete=None):
        return self.api.post(
            chemin, json.dumps(corps), content_type="application/json", **(self.entete if entete is None else entete)
        )


class AuthentificationTests(Base):
    def test_toutes_les_routes_privees_exigent_un_jeton(self):
        for chemin in (
            "/api/loyalty",
            "/api/referral",
            "/api/gift-cards",
            "/api/notifications",
            "/api/messages",
            "/api/messages/1",
        ):
            with self.subTest(chemin=chemin):
                self.assertEqual(self.api.get(chemin).status_code, 401)
                self.assertEqual(self.api.get(chemin, HTTP_AUTHORIZATION="Bearer faux").status_code, 401)
        for chemin in ("/api/loyalty/redeem", "/api/gift-cards/add"):
            self.assertEqual(self.api.post(chemin, "{}", content_type="application/json").status_code, 401)

    def test_routes_publiques_sans_jeton_et_sans_donnee_personnelle(self):
        QuestionFAQ.objects.create(categorie="livraison", question="Délai ?", reponse="48 h", publiee=True)
        QuestionFAQ.objects.create(categorie="livraison", question="Brouillon ?", reponse="x", publiee=False)
        faq = self.api.get("/api/content/faq").json()["items"]
        self.assertEqual([q["question"] for q in faq], ["Délai ?"])
        self.assertEqual(self.api.get("/api/promotions").status_code, 200)
        self.assertEqual(self.api.get("/api/content/articles").status_code, 200)

    def test_detail_d_un_article_publie_seulement(self):
        publie = Contenu.objects.create(
            type="article",
            slug="routine-soir",
            titre="Routine du soir",
            chapo="Résumé",
            corps="Texte complet.",
            statut="publie",
            publie_le=timezone.now() - timedelta(days=1),
            droits_verifies=True,
        )
        Contenu.objects.create(type="article", slug="brouillon", titre="Brouillon", statut="brouillon")
        r = self.api.get(f"/api/content/articles/{publie.slug}").json()
        self.assertEqual((r["title"], r["body"], r["hasVideo"]), ("Routine du soir", "Texte complet.", False))
        self.assertEqual(self.api.get("/api/content/articles/brouillon").status_code, 404)
        self.assertEqual(self.api.get("/api/content/articles/inconnu").status_code, 404)


class FideliteTests(Base):
    def test_resume_programme_ferme_puis_ouvert_et_echange(self):
        d = self.get("/api/loyalty").json()
        self.assertEqual((d["open"], d["balance"]), (False, 0))
        self.assertEqual(d["rules"]["fcfaPerPoint"], 100)
        self.assertEqual([n["key"] for n in d["levels"]][0], "essentiel")
        self.assertEqual(sum(n["current"] for n in d["levels"]), 1)
        self.assertEqual(self.post("/api/loyalty/redeem", {"points": 500}).status_code, 409)  # programme fermé
        ParametresFidelite.objects.update_or_create(pk=1, defaults={"actif": True})
        fidelite.ajuster(self.client_compte, 600, "Dotation", self.direction)
        d = self.get("/api/loyalty").json()
        self.assertEqual((d["balance"], d["balanceValue"], d["level"]["key"]), (600, 3000, "essentiel"))
        r = self.post("/api/loyalty/redeem", {"points": 400})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["value"], 2000)
        self.assertEqual(self.get("/api/loyalty").json()["balance"], 200)

    def test_validations_du_corps_et_solde_insuffisant(self):
        ParametresFidelite.objects.update_or_create(pk=1, defaults={"actif": True})
        for corps in ({}, {"points": "400"}, {"points": True}, {"rewardId": "x"}):
            with self.subTest(corps=corps):
                self.assertEqual(self.post("/api/loyalty/redeem", corps).status_code, 422)
        self.assertEqual(self.post("/api/loyalty/redeem", {"points": 5000}).status_code, 409)
        self.assertEqual(self.post("/api/loyalty/redeem", {"rewardId": 9999}).status_code, 404)
        r = Recompense.objects.create(nom="Bon", cout_points=100, valeur_fcfa=500)
        self.assertEqual(self.post("/api/loyalty/redeem", {"rewardId": r.pk}).status_code, 409)  # pas de points

    def test_parrainage(self):
        d = self.get("/api/referral").json()
        self.assertEqual((d["open"], d["reward"]["sponsor"], d["reward"]["referee"]), (False, 200, 200))
        self.assertTrue(d["link"].endswith(f"/parrainage/{d['code']}/"))
        self.assertEqual(self.get("/api/referral").json()["code"], d["code"])  # code stable


class CartesNotificationsMessagerieTests(Base):
    def test_cartes_ajout_par_code_cloisonnement_et_limite(self):
        carte, code = cartes.offrir(10000, self.direction, "Test")
        self.assertEqual(self.get("/api/gift-cards").json()["cards"], [])
        r = self.post("/api/gift-cards/add", {"code": code})
        self.assertEqual((r.status_code, r.json()["balance"]), (201, 10000))
        self.assertNotIn(code.replace("-", ""), json.dumps(r.json()))  # jamais le code complet
        autre_nav, _c = inscrit(email="bintou@example.com")
        autre = self.jeton("bintou@example.com")
        self.assertEqual(self.post("/api/gift-cards/add", {"code": code}, autre).status_code, 409)
        self.assertEqual(self.get("/api/gift-cards", autre).json()["cards"], [])
        self.assertEqual(self.post("/api/gift-cards/add", {"code": 5}).status_code, 422)
        self.assertIsNotNone(carte)

    def test_notifications_lecture_et_cloisonnement(self):
        Notification.objects.create(client=self.client_compte, type="commande", titre="Expédiée", cle="a")
        d = self.get("/api/notifications").json()
        self.assertEqual((d["unread"], d["items"][0]["title"]), (1, "Expédiée"))
        self.assertEqual(self.post("/api/notifications", {}).status_code, 204)
        self.assertEqual(self.get("/api/notifications").json()["unread"], 0)
        inscrit(email="bintou@example.com")
        self.assertEqual(self.get("/api/notifications", self.jeton("bintou@example.com")).json()["items"], [])

    def test_messagerie_creation_reponse_et_cloisonnement(self):
        r = self.post("/api/messages", {"subject": "Question produit", "text": "Ce sérum convient-il ?"})
        self.assertEqual(r.status_code, 201)
        pk = r.json()["id"]
        self.assertEqual(Conversation.objects.get(pk=pk).client, self.client_compte)
        self.post(f"/api/messages/{pk}", {"text": "Merci d'avance"})
        d = self.get(f"/api/messages/{pk}").json()
        self.assertEqual([m["from"] for m in d["messages"]], ["client", "client"])
        inscrit(email="bintou@example.com")
        self.assertEqual(self.get(f"/api/messages/{pk}", self.jeton("bintou@example.com")).status_code, 404)
        for corps in ({}, {"subject": "x"}, {"subject": 5, "text": 6}):
            self.assertEqual(self.post("/api/messages", corps).status_code, 422)
        self.assertEqual(
            self.post("/api/messages", {"subject": "x", "text": "bonjour"}).status_code, 422
        )  # sujet trop court

    def test_note_interne_jamais_exposee(self):
        from messaging import services

        r = self.post("/api/messages", {"subject": "Livraison", "text": "Où est mon colis ?"})
        pk = r.json()["id"]
        conv = Conversation.objects.get(pk=pk)
        services.repondre_equipe(conv, self.direction, "Note interne confidentielle", interne=True)
        services.repondre_equipe(conv, self.direction, "Il arrive demain.")
        texte = json.dumps(self.get(f"/api/messages/{pk}").json())
        self.assertNotIn("confidentielle", texte)
        self.assertIn("Il arrive demain", texte)
        self.assertIsNotNone(Contenu)
