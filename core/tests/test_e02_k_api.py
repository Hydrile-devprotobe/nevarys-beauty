"""E02-K K02 : contrats de chaque couple méthode + chemin d'API et objets d'autrui.

La liste des routes vient de l'inventaire : une route d'API ajoutée est couverte sans modifier ce fichier.
"""

import json
import re
import uuid

from django.apps import apps
from django.test import TestCase

from accounts.tests.outils import WORKSHOP, client_beauty
from boxes.tests.test_abonnements import BaseBox
from core.tests.test_inventaire_api import inventaire_api
from customers import services as comptes
from customers.models import AdresseClient, Client
from customers.tests.test_comptes import inscrit
from giftcards import services as cartes
from messaging import services as messagerie
from messaging.models import AppareilPush, Conversation
from payments.models import TentativePaiement
from payments.tests.outils import catalogue, corps_api, prestataire_repond

METHODES = ("get", "post", "put", "patch", "delete")
FAUX = {"pk": "999999", "slug": "inexistant", "reference": "NV-INEXISTANT", "identifiant": str(uuid.UUID(int=0))}
HOSTILES = [
    b"",
    b"pas du json",
    b"null",
    b"[]",
    b'"texte"',
    b"1e400",
    b"{" + b'"a":' * 200 + b"1" + b"}" * 200,
    json.dumps(
        {"lines": "x", "customer": [], "email": 1, "password": None, "code": {}, "quantity": "9" * 400}
    ).encode(),
    json.dumps({"lines": [None, 1, {"sku": [], "quantity": -1}], "formulaId": "x", "selection": 3}).encode(),
    json.dumps({"email": "\u0000@x", "password": "x" * 5000, "amount": 10**40, "zoneId": ["a"]}).encode(),
    b"\xff\xfe\x00",
]


def chemin(route, **valeurs):
    def remplacer(m):
        nom = m.group(1)
        return str(valeurs.get(nom, FAUX.get(nom, "x")))

    return "/" + re.sub(r"<(?:\w+:)?(\w+)>", remplacer, route)


def routes_api():
    return [r for r in inventaire_api.inventaire() if r["route"].startswith("api/")]


class Appels(BaseBox):
    def setUp(self):
        super().setUp()
        self.jeton = comptes.creer_jeton(self.client_obj)

    def appel(self, methode, url, jeton=None, corps=None, **extra):
        if jeton:
            extra["HTTP_AUTHORIZATION"] = f"Bearer {jeton}"
        if methode == "get":
            return self.nav.get(url, **extra)
        return getattr(self.nav, methode)(url, corps if corps is not None else b"{}", "application/json", **extra)


class ContratsParCoupleTests(Appels):
    def test_methode_non_permise_refusee_sur_chaque_route(self):
        verifiees = 0
        for route in routes_api():
            for methode in METHODES:
                if methode.upper() in route["methodes"]:
                    continue
                with self.subTest(route=route["route"], methode=methode):
                    reponse = self.appel(methode, chemin(route["route"]), jeton=self.jeton)
                    self.assertEqual(reponse.status_code, 405)
                    verifiees += 1
        self.assertGreater(verifiees, 200)

    def test_anonyme_et_jeton_invalide_refuses_sur_chaque_route_protegee(self):
        verifiees = 0
        for route in routes_api():
            if "jeton" not in route["gardes"]:
                continue
            for methode in route["methodes"]:
                for jeton in (None, "jeton-inconnu"):
                    with self.subTest(route=route["route"], methode=methode, jeton=jeton):
                        reponse = self.appel(methode.lower(), chemin(route["route"]), jeton=jeton)
                        self.assertEqual(reponse.status_code, 401)
                        self.assertEqual(reponse["WWW-Authenticate"], "Bearer")
                        verifiees += 1
        self.assertGreater(verifiees, 80)

    def test_aucune_erreur_serveur_sur_corps_hostiles(self):
        verifiees = 0
        for route in routes_api():
            for methode in route["methodes"]:
                if methode == "GET":
                    continue
                for corps in HOSTILES:
                    for jeton in (None, self.jeton):
                        with self.subTest(route=route["route"], methode=methode, corps=corps[:40], jeton=bool(jeton)):
                            reponse = self.appel(
                                methode.lower(),
                                chemin(route["route"]),
                                jeton=jeton,
                                corps=corps,
                                HTTP_IDEMPOTENCY_KEY="cle-hostile-0001",
                            )
                            self.assertLess(reponse.status_code, 500)
                            verifiees += 1
                    # Un appel de suppression de jeton ou de compte peut avoir révoqué le jeton : il est recréé.
                    self.jeton = comptes.creer_jeton(self.client_obj)
        self.assertGreater(verifiees, 500)

    def test_parametres_d_url_hostiles_sans_erreur_serveur(self):
        hostiles = ["%00", "..%2F..%2Fetc", "a" * 300, "' OR '1'='1", "-1", "9" * 30]
        for route in routes_api():
            if not route["parametres"] or "GET" not in route["methodes"]:
                continue
            for valeur in hostiles:
                with self.subTest(route=route["route"], valeur=valeur[:20]):
                    url = chemin(route["route"], **dict.fromkeys(route["parametres"], valeur))
                    self.assertLess(self.appel("get", url, jeton=self.jeton).status_code, 500)

    def test_l_api_n_existe_pas_sur_l_hote_workshop(self):
        for route in routes_api():
            with self.subTest(route=route["route"]):
                reponse = self.nav.get(chemin(route["route"]), HTTP_HOST=WORKSHOP)
                self.assertIn(reponse.status_code, (302, 404))


def _photo():
    """Contenu complet des tables métier, hors compteurs techniques et sessions : toute écriture se voit."""
    ignorees = {"customers.LimiteClient", "affiliation.LimiteAffilie", "sessions.Session", "customers.JetonClient"}
    return {
        m._meta.label: list(m._default_manager.order_by("pk").values())
        for m in apps.get_models()
        if m._meta.label not in ignorees and m._meta.managed and not m._meta.proxy
    }


class ObjetsDAutruiTests(Appels):
    """A possède une commande payée et livrée, une adresse, une carte, une conversation,
    un abonnement et un appareil.
    B, authentifié par son propre jeton, vise chacun d'eux avec toutes les méthodes permises."""

    def setUp(self):
        super().setUp()
        _nav, self.b_client = inscrit(email="intrus@example.com")
        self.jeton_b = comptes.creer_jeton(self.b_client)
        self.abonnement, echeance = self.souscrire()
        commande = echeance.commande
        self.payer(commande)
        commande.statut_logistique = "livree"
        commande.save(update_fields=["statut_logistique"])
        self.commande = commande
        self.adresse = AdresseClient.objects.create(
            client=self.client_obj, libelle="Maison", nom_complet="Aïcha", telephone="+237699000000", zone=self.zone
        )
        self.carte, code = cartes.offrir(25000, None, "Test")
        cartes.rattacher(self.client_obj, code)
        self.carte.refresh_from_db()
        messagerie.ouvrir(
            client=self.client_obj, email=self.client_obj.email, nom="Aïcha", sujet="Question", texte="Bonjour"
        )
        self.conversation = Conversation.objects.get()
        self.appareil = "ExponentPushToken[appareilDeA123456]"
        r = self.appel(
            "post",
            "/api/devices",
            jeton=self.jeton,
            corps=json.dumps({"token": self.appareil, "platform": "android", "categories": ["orders"]}),
        )
        self.assertEqual(r.status_code, 201, r.content)

    def valeurs(self, route):
        if route.startswith(("api/orders/", "api/gift-cards/")):
            cible = self.commande if "orders" in route else self.carte
            return {"reference": cible.reference}
        if route.startswith("api/subscriptions/"):
            return {"pk": self.abonnement.pk}
        if route.startswith("api/account/addresses/"):
            return {"pk": self.adresse.pk}
        if route.startswith("api/messages/"):
            return {"pk": self.conversation.pk}
        if route.startswith("api/devices/"):
            return {"jeton": self.appareil}
        return None

    def corps_plausible(self):
        return json.dumps(
            {
                "reason": "test",
                "message": "Message d'intrusion",
                "text": "Message d'intrusion",
                "type": "retour",
                "rating": 5,
                "comment": "Avis d'intrusion",
                "title": "x",
                "lineId": self.commande.lignes.first().pk,
                "lines": [{"lineId": self.commande.lignes.first().pk, "quantity": 1}],
                "label": "Piraté",
                "fullName": "Intrus",
                "phone": "699000001",
                "zoneId": "douala-pilote",
                "area": "Akwa",
                "operator": "mtn",
            }
        )

    def test_toute_route_a_objet_est_couverte(self):
        catalogue_public = ("api/boxes/", "api/coffrets/", "api/collections/", "api/content/", "api/products/")
        for route in routes_api():
            if route["parametres"] and not route["route"].startswith(catalogue_public):
                if route["route"] in ("api/checkouts/<uuid:identifiant>", "api/favorites/<slug:slug>"):
                    continue  # couverts par des tests dédiés : jeton de commande, liste personnelle
                with self.subTest(route=route["route"]):
                    self.assertIsNotNone(self.valeurs(route["route"]))

    def test_aucun_objet_d_autrui_n_est_lu_ni_modifie(self):
        avant = _photo()
        verifiees = 0
        for route in routes_api():
            valeurs = self.valeurs(route["route"]) if route["parametres"] else None
            if valeurs is None:
                continue
            for methode in route["methodes"]:
                with self.subTest(route=route["route"], methode=methode):
                    reponse = self.appel(
                        methode.lower(),
                        chemin(route["route"], **valeurs),
                        jeton=self.jeton_b,
                        corps=self.corps_plausible(),
                    )
                    if route["route"].startswith("api/devices/"):
                        self.assertIn(reponse.status_code, (204, 404))  # idempotent : sans effet chez autrui
                    else:
                        self.assertEqual(reponse.status_code, 404, reponse.content[:200])
                    self.assertNotIn(self.client_obj.email.encode(), reponse.content)
                    verifiees += 1
        self.assertGreaterEqual(verifiees, 18)
        apres = _photo()
        self.assertEqual([m for m in avant if avant[m] != apres[m]], [], "écriture chez autrui")
        self.assertTrue(AppareilPush.objects.filter(client=self.client_obj).exists())

    def test_les_listes_de_b_ne_contiennent_rien_de_a(self):
        secrets = [self.commande.reference, self.carte.reference, self.client_obj.email, "Question", "Maison"]
        for url in (
            "/api/orders",
            "/api/subscriptions",
            "/api/account/addresses",
            "/api/gift-cards",
            "/api/messages",
            "/api/notifications",
            "/api/account/export",
            "/api/devices",
            "/api/loyalty",
            "/api/referral",
        ):
            with self.subTest(url=url):
                reponse = self.appel("get", url, jeton=self.jeton_b)
                self.assertEqual(reponse.status_code, 200)
                for secret in secrets:
                    self.assertNotIn(secret.encode(), reponse.content)

    def test_une_commande_invitee_ne_se_lit_qu_avec_son_jeton(self):
        url = f"/api/checkouts/{self.commande.pk}"
        for jeton in (None, "faux", self.jeton_b, self.jeton):
            with self.subTest(jeton=jeton and jeton[:4]):
                self.assertEqual(self.appel("get", url, jeton=jeton).status_code, 404)


class ParcoursInviteApiTests(TestCase):
    """Sans compte : vitrine, fiche, devis, commande, paiement simulé et suivi par le seul jeton de commande."""

    def setUp(self):
        _marche, _zone, self.variante = catalogue(stock=3)

    def test_parcours_complet_sans_compte(self):
        nav = client_beauty()
        produits = nav.get("/api/products")
        self.assertEqual(produits.status_code, 200)
        slug = self.variante.produit.slug
        self.assertIn(slug, produits.content.decode())
        self.assertEqual(nav.get(f"/api/products/{slug}").status_code, 200)
        lignes = [{"sku": self.variante.sku, "quantity": 1}]
        devis = nav.post(
            "/api/cart/quote", json.dumps({"lines": lignes, "zoneId": "douala-pilote"}), content_type="application/json"
        ).json()
        self.assertEqual((devis["subtotal"], devis["total"]), (14500, 16000))
        commande = nav.post(
            "/api/checkouts", corps_api(), content_type="application/json", HTTP_IDEMPOTENCY_KEY="parcours-invite-01"
        )
        self.assertEqual(commande.status_code, 201, commande.content)
        donnees = commande.json()
        self.assertEqual(donnees["amount"], devis["total"])
        tentative = TentativePaiement.objects.get(commande_id=donnees["id"])
        prestataire_repond(tentative, "complete")
        suivi = nav.get(f"/api/checkouts/{donnees['id']}", HTTP_AUTHORIZATION=f"Bearer {donnees['token']}").json()
        self.assertEqual(suivi["status"], "paid")
        self.assertFalse(Client.objects.exists())
