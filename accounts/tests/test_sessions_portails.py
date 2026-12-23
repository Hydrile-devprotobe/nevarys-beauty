"""E02-B — étanchéité des trois identités (équipe, client, affilié) : un cookie rejoué ailleurs n’ouvre rien.

Les cookies sont propres à chaque hôte ; ces tests rejouent volontairement la VALEUR du cookie ailleurs."""

from django.contrib.auth.hashers import make_password
from django.test import TestCase
from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.roles import DIRECTION
from affiliation.tests.outils import MDP as MDP_AFFILIE
from affiliation.tests.outils import actif, ouvrir
from customers.models import Client as CompteClient

from .outils import MOT_DE_PASSE, client_beauty, client_workshop, connecter, creer_compte

ESPACE_CLIENT = "/compte/"
ESPACE_AFFILIE = "/affilies/liens/"


class SessionsEntrePortailsTests(TestCase):
    def setUp(self):
        self.direction = creer_compte(role=DIRECTION)
        self.equipe = client_workshop()
        connecter(self.equipe, self.direction)
        client = CompteClient(email="cliente@example.com", prenom="Aïcha", email_verifie_le=timezone.now())
        client.mot_de_passe = make_password(MOT_DE_PASSE)
        client.save()
        self.cliente = client_beauty()
        self.cliente.post("/compte/connexion/", {"email": client.email, "mot_de_passe": MOT_DE_PASSE})
        ouvrir()
        affilie = actif(self.direction)
        self.affiliee = client_beauty()
        self.affiliee.post("/affilies/connexion/", {"email": affilie.email, "mot_de_passe": MDP_AFFILIE})

    def rejouer(self, source, fabrique):
        cible = fabrique()
        cible.cookies["sessionid"] = source.cookies["sessionid"].value
        return cible

    def test_chacun_accede_a_son_espace(self):
        self.assertEqual(self.equipe.get("/").status_code, 200)
        self.assertEqual(self.cliente.get(ESPACE_CLIENT).status_code, 200)
        self.assertEqual(self.affiliee.get(ESPACE_AFFILIE).status_code, 200)

    def test_cookie_client_ou_affilie_rejoue_sur_workshop(self):
        for nom, source in (("cliente", self.cliente), ("affiliée", self.affiliee)):
            for chemin in ("/", "/commandes/", "/admin/", "/finance/"):
                with self.subTest(source=nom, chemin=chemin):
                    reponse = self.rejouer(source, client_workshop).get(chemin)
                    self.assertEqual(reponse.status_code, 302)
                    self.assertTrue(reponse["Location"].startswith("/comptes/connexion/"))

    def test_cookie_de_l_equipe_rejoue_sur_beauty_n_ouvre_aucun_espace(self):
        intrus = self.rejouer(self.equipe, client_beauty)
        for chemin in (ESPACE_CLIENT, ESPACE_AFFILIE):
            with self.subTest(chemin=chemin):
                reponse = intrus.get(chemin)
                self.assertEqual(reponse.status_code, 302)
                self.assertIn("connexion", reponse["Location"])
        for chemin in ("/commandes/", "/admin/", "/comptes/connexion/"):
            with self.subTest(chemin=chemin):
                self.assertEqual(intrus.get(chemin).status_code, 404, "WORKSHOP n'existe pas sur l'hôte BEAUTY")

    def test_client_et_affilie_ne_se_confondent_pas(self):
        self.assertIn("connexion", self.cliente.get(ESPACE_AFFILIE)["Location"])
        self.assertIn("connexion", self.affiliee.get(ESPACE_CLIENT)["Location"])

    def test_changer_le_mot_de_passe_de_l_equipe_ferme_les_sessions_ouvertes(self):
        self.direction.set_password("Une-Autre-Phrase-2027!")
        self.direction.save()
        self.assertEqual(self.equipe.get("/").status_code, 302)

    def test_retirer_le_second_facteur_ferme_l_acces_immediatement(self):
        TOTPDevice.objects.filter(user=self.direction).delete()
        self.assertRedirects(self.equipe.get("/"), "/comptes/verification/", fetch_redirect_response=False)

    def test_deconnexion_detruit_la_session_cote_serveur(self):
        copie = self.rejouer(self.equipe, client_workshop)
        self.equipe.post("/comptes/deconnexion/")
        self.assertEqual(copie.get("/").status_code, 302, "une copie du cookie ne survit pas à la déconnexion")

    def test_codes_totp_faux_repetes_sont_freines(self):
        client = client_workshop()
        client.post("/comptes/connexion/", {"username": self.direction.email, "password": MOT_DE_PASSE})
        for _ in range(4):
            client.post("/comptes/verification/", {"jeton": "000000"})
        appareil = TOTPDevice.objects.get(user=self.direction)
        self.assertGreaterEqual(appareil.throttling_failure_count, 1)
        self.assertFalse(appareil.verify_is_allowed()[0])
        self.assertEqual(client.get("/").status_code, 302)
