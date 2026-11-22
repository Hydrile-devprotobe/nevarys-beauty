"""Routage par hôte, sondes, pages d'erreur et en-têtes."""

from unittest import mock

from django.db.utils import OperationalError
from django.test import Client, RequestFactory, TestCase, override_settings

from accounts.roles import DIRECTION
from accounts.tests.outils import BEAUTY, WORKSHOP, client_beauty, client_workshop, connecter, creer_compte
from core import views


class RoutageParHoteTests(TestCase):
    def test_les_deux_hotes_repondent(self):
        reponse = client_beauty().get("/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "NÉVARYS BEAUTY")
        reponse = client_workshop().get("/comptes/connexion/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "NÉVARYS WORKSHOP")

    def test_le_port_est_ignore_pour_le_choix_de_l_interface(self):
        self.assertEqual(Client(HTTP_HOST=f"{BEAUTY}:8000").get("/").status_code, 200)

    def test_un_hote_inattendu_echoue(self):
        for hote in ("evil.example", "beauty.localhost.evil.example", "workshop", "127.0.0.2"):
            for chemin in ("/", "/healthz", "/admin/", "/comptes/connexion/"):
                with self.subTest(hote=hote, chemin=chemin):
                    reponse = Client(HTTP_HOST=hote).get(chemin)
                    self.assertEqual(reponse.status_code, 400)
                    self.assertEqual(reponse.content.decode(), "Hôte non reconnu.\n")

    def test_aucune_route_staff_sur_beauty(self):
        client = client_beauty()
        for chemin in (
            "/admin/",
            "/admin/login/",
            "/comptes/connexion/",
            "/comptes/verification/",
            "/catalogue/",
            "/commandes/",
            "/stock/",
            "/reglages/",
        ):
            with self.subTest(chemin=chemin):
                self.assertEqual(client.get(chemin).status_code, 404)

    def test_aucune_route_staff_sur_beauty_meme_connecte(self):
        user = creer_compte(role=DIRECTION)
        workshop = client_workshop()
        connecter(workshop, user)
        beauty = client_beauty()
        beauty.cookies = workshop.cookies  # même jarre, autre hôte
        self.assertEqual(beauty.get("/admin/").status_code, 404)

    def test_hote_de_sonde_ne_sert_que_les_sondes(self):
        client = Client(HTTP_HOST="localhost")
        self.assertEqual(client.get("/healthz").status_code, 200)
        self.assertEqual(client.get("/readyz").status_code, 200)
        for chemin in ("/", "/admin/", "/comptes/connexion/"):
            self.assertEqual(client.get(chemin).status_code, 404)


class SondesTests(TestCase):
    def test_healthz_et_readyz_sans_information_interne(self):
        for client in (client_beauty(), client_workshop(), Client(HTTP_HOST="127.0.0.1")):
            reponse = client.get("/healthz")
            self.assertEqual((reponse.status_code, reponse.content), (200, b"ok\n"))
            self.assertIn("no-store", reponse["Cache-Control"])
            reponse = client.get("/readyz")
            self.assertEqual((reponse.status_code, reponse.content), (200, b"pret\n"))
            self.assertNotIn("Set-Cookie", reponse.headers)

    def test_readyz_503_si_base_indisponible(self):
        with mock.patch("core.views.connection.cursor", side_effect=OperationalError("hote db-interne:5432")):
            reponse = Client(HTTP_HOST="localhost").get("/readyz")
        self.assertEqual(reponse.status_code, 503)
        self.assertEqual(reponse.content, b"indisponible\n")

    def test_sondes_en_get_uniquement(self):
        self.assertEqual(Client(HTTP_HOST="localhost").post("/healthz").status_code, 405)

    @override_settings(SECURE_SSL_REDIRECT=True, SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"))
    def test_https_impose_sauf_pour_les_sondes(self):
        reponse = client_beauty().get("/")
        self.assertEqual(reponse.status_code, 301)
        self.assertEqual(reponse["Location"], f"https://{BEAUTY}/")
        self.assertEqual(client_beauty().get("/", HTTP_X_FORWARDED_PROTO="https").status_code, 200)
        self.assertEqual(Client(HTTP_HOST="localhost").get("/healthz").status_code, 200)


class PagesErreurEtEntetesTests(TestCase):
    def test_404_propre_a_chaque_interface(self):
        reponse = client_beauty().get("/n-existe-pas/")
        self.assertEqual(reponse.status_code, 404)
        self.assertContains(reponse, "Cette page n’existe pas", status_code=404)
        user = creer_compte(role=DIRECTION)
        client = client_workshop()
        connecter(client, user)
        reponse = client.get("/n-existe-pas/")
        self.assertContains(reponse, "Page introuvable", status_code=404)
        self.assertContains(reponse, "NÉVARYS WORKSHOP", status_code=404)

    def test_500_autonome(self):
        requete = RequestFactory().get("/", HTTP_HOST=BEAUTY)
        requete.surface = "beauty"
        reponse = views.page_500(requete)
        self.assertEqual(reponse.status_code, 500)
        self.assertIn("momentanément indisponible", reponse.content.decode())
        requete.surface = "workshop"
        self.assertIn("Aucune action n’a été confirmée", views.page_500(requete).content.decode())

    def test_entetes_de_securite(self):
        reponse = client_beauty().get("/")
        self.assertIn("default-src 'self'", reponse["Content-Security-Policy"])
        self.assertEqual(reponse["X-Frame-Options"], "DENY")
        self.assertEqual(reponse["X-Content-Type-Options"], "nosniff")
        self.assertNotIn("X-Robots-Tag", reponse.headers)
        reponse = client_workshop().get("/comptes/connexion/")
        self.assertEqual(reponse["X-Robots-Tag"], "noindex, nofollow")
        self.assertIn("no-store", reponse["Cache-Control"])

    def test_beauty_ne_mentionne_pas_workshop(self):
        contenu = client_beauty().get("/").content.decode()
        self.assertNotIn(WORKSHOP, contenu)
        self.assertNotIn("/admin", contenu)
