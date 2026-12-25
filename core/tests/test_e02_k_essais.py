"""E02-K K04 et K03 : essais de mot de passe bornés et atomiques (R-124), panne du limiteur = 503 sans effet.

La vérification du mot de passe est ralentie pour que les requêtes parallèles se chevauchent réellement : c'est la
fenêtre qu'exploitait le « contrôle puis comptage ».
"""

import json
import threading
import time
from datetime import timedelta
from unittest.mock import patch

from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings

from accounts.tests.outils import client_beauty
from catalog.tests.fabriques import marche_cm
from customers import services
from customers.models import Client
from customers.tests.test_comptes import MDP, inscrit

PARALLELES = 24


def _ralenti():
    """Vrai contrôle du mot de passe, avec une pause : compte les vérifications réellement exécutées."""
    verifications = []
    original = Client.verifier_mot_de_passe

    def verifier(self, brut):
        verifications.append(brut)
        time.sleep(0.2)
        return original(self, brut)

    return verifications, patch.object(Client, "verifier_mot_de_passe", verifier)


def _en_parallele(action, n=PARALLELES):
    resultats, erreurs = [], []
    depart = threading.Barrier(n)

    def faire():
        try:
            depart.wait(timeout=20)
            resultats.append(action())
        except Exception as exc:  # noqa: BLE001  (tout échec d'un fil doit faire échouer le test)
            erreurs.append(exc)
        finally:
            connection.close()

    fils = [threading.Thread(target=faire) for _ in range(n)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join(timeout=60)
    return resultats, erreurs


@override_settings(NEVARYS_CLIENT_CONNEXION_ECHECS_MAX=5)
class ConnexionConcurrenteTests(TransactionTestCase):
    def setUp(self):
        marche_cm()
        _nav, self.client_compte = inscrit()

    def test_des_essais_paralleles_ne_depassent_jamais_le_maximum(self):
        verifications, ralenti = _ralenti()
        with ralenti:
            resultats, erreurs = _en_parallele(
                lambda: services.authentifier(self.client_compte.email, "faux", "203.0.113.7")[1]
            )
        self.assertEqual(erreurs, [])
        self.assertEqual(len(verifications), 5, "plus de mots de passe testés que le maximum")
        self.assertEqual(sorted(resultats), ["bride"] * (PARALLELES - 5) + ["invalide"] * 5)

    def test_changement_de_mot_de_passe_par_api_borne_en_parallele(self):
        jeton = services.creer_jeton(self.client_compte)
        verifications, ralenti = _ralenti()

        def essai():
            return (
                client_beauty()
                .post(
                    "/api/account/password",
                    json.dumps({"current": "faux", "new": "Nouveau-Secret-2027!"}),
                    content_type="application/json",
                    HTTP_AUTHORIZATION=f"Bearer {jeton}",
                )
                .status_code
            )

        with ralenti:
            resultats, erreurs = _en_parallele(essai, 16)
        self.assertEqual(erreurs, [])
        self.assertEqual(len(verifications), 5)
        self.assertEqual(sorted(resultats), [422] * 5 + [429] * 11)


@override_settings(NEVARYS_CLIENT_CONNEXION_ECHECS_MAX=3)
class EssaisBornesTests(TestCase):
    def setUp(self):
        marche_cm()
        self.nav, self.client_compte = inscrit()
        self.jeton = services.creer_jeton(self.client_compte)

    def api(self, chemin, corps, jeton=None):
        return client_beauty().post(
            chemin,
            json.dumps(corps),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {jeton or self.jeton}",
        )

    def test_les_reussites_ne_consomment_aucun_essai(self):
        for _ in range(30):
            self.assertEqual(services.authentifier(self.client_compte.email, MDP, "203.0.113.8")[1], "ok")
        for _ in range(3):
            self.assertEqual(services.authentifier(self.client_compte.email, "faux", "203.0.113.8")[1], "invalide")
        self.assertEqual(services.authentifier(self.client_compte.email, MDP, "203.0.113.8")[1], "bride")

    def test_suppression_de_compte_par_api_bornee(self):
        for _ in range(5):
            r = self.api("/api/account/delete", {"password": "faux", "code": "000000"})
            self.assertEqual((r.status_code, r.json()["error"]), (422, "invalid_credentials"))
        r = self.api("/api/account/delete", {"password": MDP, "code": "000000"})
        self.assertEqual((r.status_code, r.json()["error"]), (429, "too_many_attempts"))
        self.assertGreater(int(r["Retry-After"]), 0)
        self.assertTrue(Client.objects.filter(pk=self.client_compte.pk, supprime_le__isnull=True).exists())

    def test_web_et_api_partagent_le_meme_compteur_de_mot_de_passe(self):
        for _ in range(5):
            self.nav.post(
                "/compte/securite/mot-de-passe/",
                {"actuel": "faux", "mot_de_passe": "Nouveau-Secret-2027!", "confirmation": "Nouveau-Secret-2027!"},
            )
        r = self.api("/api/account/password", {"current": MDP, "new": "Nouveau-Secret-2027!"})
        self.assertEqual(r.status_code, 429)

    def test_un_changement_reussi_ne_consomme_pas_d_essai(self):
        mot, jeton = MDP, self.jeton
        for i in range(8):
            nouveau = f"Secret-Tournant-{i}-2027!"
            r = self.api("/api/account/password", {"current": mot, "new": nouveau}, jeton)
            self.assertEqual(r.status_code, 200, r.content)
            mot, jeton = nouveau, r.json()["token"]


class LimiteurIndisponibleTests(TestCase):
    """Budget plein ou stockage en panne : 503 avec Retry-After, aucune vérification de secret, aucun effet."""

    def setUp(self):
        marche_cm()
        self.nav, self.client_compte = inscrit()
        self.jeton = services.creer_jeton(self.client_compte)

    def test_toute_route_qui_verifie_un_secret_repond_503_sans_le_verifier(self):
        entete = {"HTTP_AUTHORIZATION": f"Bearer {self.jeton}"}
        anonyme = client_beauty()
        appels = [
            (
                "connexion web",
                lambda: anonyme.post("/compte/connexion/", {"email": "a@example.com", "mot_de_passe": "x"}),
            ),
            (
                "connexion api",
                lambda: anonyme.post(
                    "/api/account/token",
                    json.dumps({"email": self.client_compte.email, "password": MDP}),
                    content_type="application/json",
                ),
            ),
            (
                "changement web",
                lambda: self.nav.post(
                    "/compte/securite/mot-de-passe/",
                    {"actuel": MDP, "mot_de_passe": "Nouveau-Secret-2027!", "confirmation": "Nouveau-Secret-2027!"},
                ),
            ),
            ("suppression web", lambda: self.nav.post("/compte/confidentialite/suppression/", {"mot_de_passe": MDP})),
            (
                "changement api",
                lambda: anonyme.post(
                    "/api/account/password",
                    json.dumps({"current": MDP, "new": "Nouveau-Secret-2027!"}),
                    content_type="application/json",
                    **entete,
                ),
            ),
            (
                "suppression api",
                lambda: anonyme.post(
                    "/api/account/delete",
                    json.dumps({"password": MDP, "code": "000000"}),
                    content_type="application/json",
                    **entete,
                ),
            ),
            (
                "code de carte api",
                lambda: anonyme.post(
                    "/api/gift-cards/add", json.dumps({"code": "X"}), content_type="application/json", **entete
                ),
            ),
            ("code promo web", lambda: anonyme.post("/panier/code/", {"code": "X"})),
        ]
        verifications, ralenti = _ralenti()
        panne = patch.object(services, "consommer_lot", side_effect=services.LimiteIndisponible("budget"))
        with ralenti, panne:
            for nom, appel in appels:
                with self.subTest(route=nom):
                    reponse = appel()
                    self.assertEqual(reponse.status_code, 503)
                    self.assertEqual(reponse["Retry-After"], "30")
        self.assertEqual(verifications, [], "un secret a été vérifié sans compteur")

    def test_la_reservation_ne_touche_rien_apres_la_fenetre(self):
        decision = services.consommer("essai", "x", 5, timedelta(minutes=15))
        services.liberer_reservation(decision.reservation)
        self.assertEqual(services.consommer("essai", "x", 1, timedelta(minutes=15)).autorise, True)


@override_settings(NEVARYS_PROXY_COUNT=1, NEVARYS_PROXIES_APPROUVES=["10.89.17.10"])
class EnTetesFalsifiesTests(TestCase):
    """K-12 : changer d'en-tête ou d'adresse dans le même /64 ne rouvre pas d'essais de mot de passe."""

    def setUp(self):
        marche_cm()
        _nav, self.client_obj = inscrit()

    def essayer(self, pair, xff):
        corps = json.dumps({"email": self.client_obj.email, "password": "Faux-Mot-De-Passe!"})
        return client_beauty(REMOTE_ADDR=pair).post(
            "/api/account/token", corps, content_type="application/json", HTTP_X_FORWARDED_FOR=xff
        )

    def test_en_tete_falsifie_par_un_acces_direct(self):
        codes = [self.essayer("203.0.113.9", f"198.51.100.{i}").status_code for i in range(7)]
        self.assertEqual(codes, [401] * 5 + [429] * 2)

    def test_rotation_d_adresses_ipv6_derriere_le_proxy(self):
        codes = [self.essayer("10.89.17.10", f"2001:db8:aa:bb::{i + 1}").status_code for i in range(7)]
        self.assertEqual(codes, [401] * 5 + [429] * 2)
