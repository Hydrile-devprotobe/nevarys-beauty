"""Accès WORKSHOP : authentification, MFA, rôles, limitation et CSRF."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from django_otp.plugins.otp_static.models import StaticDevice, StaticToken
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from operations.models import AuditEvent

from .outils import MOT_DE_PASSE, autoriser_reutilisation, client_workshop, code_totp, connecter, creer_compte

PAGES_STAFF = (
    "/",
    "/catalogue/",
    "/commandes/",
    "/stock/",
    "/reglages/",
    "/comptes/mfa/",
    "/admin/",
    "/admin/accounts/user/",
    "/admin/operations/auditevent/",
)


class AnonymeTests(TestCase):
    def test_un_anonyme_ne_voit_aucune_donnee_staff(self):
        creer_compte(email="secret@nevarys.test", role=DIRECTION)
        client = client_workshop()
        for chemin in PAGES_STAFF:
            with self.subTest(chemin=chemin):
                reponse = client.get(chemin)
                self.assertEqual(reponse.status_code, 302)
                self.assertTrue(reponse["Location"].startswith("/comptes/connexion/?next="))
        self.assertNotContains(client.get("/comptes/connexion/"), "secret@nevarys.test")

    def test_le_formulaire_d_administration_n_est_jamais_servi(self):
        reponse = client_workshop().get("/admin/login/")
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(reponse["Location"].startswith("/comptes/connexion/"))

    def test_csrf_exige_sur_la_connexion(self):
        user = creer_compte(role=DIRECTION)
        client = client_workshop(enforce_csrf_checks=True)
        reponse = client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        self.assertEqual(reponse.status_code, 403)


class ConnexionEtMfaTests(TestCase):
    def test_mot_de_passe_seul_ne_donne_acces_a_rien(self):
        user = creer_compte(role=DIRECTION)
        client = client_workshop()
        reponse = client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        self.assertRedirects(reponse, "/comptes/verification/", fetch_redirect_response=False)
        for chemin in PAGES_STAFF:
            with self.subTest(chemin=chemin):
                self.assertRedirects(client.get(chemin), "/comptes/verification/", fetch_redirect_response=False)

    def test_connexion_complete_puis_tableau_de_bord(self):
        user = creer_compte(role=DIRECTION)
        client = client_workshop()
        reponse = connecter(client, user)
        self.assertEqual(reponse["Location"], "/")
        reponse = client.get("/")
        self.assertContains(reponse, "Bonjour Awa")
        self.assertTrue(AuditEvent.objects.filter(action="connexion", acteur=user).exists())

    def test_la_cle_de_session_change_a_chaque_etape(self):
        user = creer_compte(role=DIRECTION)
        client = client_workshop()
        client.get("/comptes/connexion/")
        client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        cle_mot_de_passe = client.session.session_key
        appareil = TOTPDevice.objects.get(user=user)
        client.post("/comptes/verification/", {"jeton": f"{code_totp(appareil):06d}"})
        self.assertNotEqual(client.session.session_key, cle_mot_de_passe)

    def test_cookie_de_session_propre_a_l_hote(self):
        user = creer_compte(role=DIRECTION)
        client = client_workshop()
        reponse = client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        cookie = reponse.cookies["sessionid"]
        self.assertEqual(cookie["domain"], "")
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")

    def test_suivant_interne_conserve_externe_ignore(self):
        user = creer_compte(role=DIRECTION)
        client = client_workshop()
        client.post(
            "/comptes/connexion/?next=/stock/", {"username": user.email, "password": MOT_DE_PASSE, "next": "/stock/"}
        )
        appareil = TOTPDevice.objects.get(user=user)
        reponse = client.post("/comptes/verification/", {"jeton": f"{code_totp(appareil):06d}"})
        self.assertEqual(reponse["Location"], "/stock/")
        client.post("/comptes/deconnexion/")
        client.post(
            "/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE, "next": "https://evil.example/"}
        )
        autoriser_reutilisation(appareil)
        reponse = client.post("/comptes/verification/", {"jeton": f"{code_totp(appareil):06d}"})
        self.assertEqual(reponse["Location"], "/")

    def test_code_faux_puis_temporisation(self):
        user = creer_compte(role=DIRECTION)
        client = client_workshop()
        client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        reponse = client.post("/comptes/verification/", {"jeton": "000000"})
        self.assertContains(reponse, "Code incorrect")
        reponse = client.post("/comptes/verification/", {"jeton": "000001"})
        self.assertContains(reponse, "Trop d")
        appareil = TOTPDevice.objects.get(user=user)
        self.assertGreaterEqual(appareil.throttling_failure_count, 1)
        # Même le bon code est refusé pendant la temporisation.
        reponse = client.post("/comptes/verification/", {"jeton": f"{code_totp(appareil):06d}"})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(client.get("/").status_code, 302)

    def test_code_de_secours_utilisable_une_fois(self):
        user = creer_compte(role=DIRECTION)
        secours = StaticDevice.objects.create(user=user, name="Codes de secours", confirmed=True)
        StaticToken.objects.create(device=secours, token="abcd2345")
        client = client_workshop()
        client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        reponse = client.post("/comptes/verification/", {"jeton": "ABCD-2345"})
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(AuditEvent.objects.filter(action="code_secours_utilise").exists())
        client.post("/comptes/deconnexion/")
        client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        reponse = client.post("/comptes/verification/", {"jeton": "abcd2345"})
        self.assertEqual(reponse.status_code, 200)

    def test_compte_hors_equipe_refuse_avec_le_meme_message(self):
        user = creer_compte(email="client@nevarys.test", staff=False)
        reponse = client_workshop().post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        self.assertContains(reponse, "E-mail ou mot de passe incorrect.")
        reponse = client_workshop().post(
            "/comptes/connexion/", {"username": "inconnu@nevarys.test", "password": MOT_DE_PASSE}
        )
        self.assertContains(reponse, "E-mail ou mot de passe incorrect.")

    def test_compte_desactive_refuse(self):
        user = creer_compte(role=DIRECTION)
        user.is_active = False
        user.save()
        reponse = client_workshop().post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        self.assertEqual(reponse.status_code, 200)

    def test_deconnexion_en_post_uniquement(self):
        user = creer_compte(role=DIRECTION)
        client = client_workshop()
        connecter(client, user)
        self.assertEqual(client.get("/comptes/deconnexion/").status_code, 405)
        client.post("/comptes/deconnexion/")
        self.assertEqual(client.get("/").status_code, 302)


class EnrolementTests(TestCase):
    def test_enrolement_dans_la_fenetre(self):
        user = creer_compte(role=LOGISTIQUE, mfa=False)
        user.mfa_enrolement_jusqu_a = timezone.now() + timedelta(hours=2)
        user.save()
        client = client_workshop()
        reponse = client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        self.assertRedirects(reponse, "/comptes/enrolement/", fetch_redirect_response=False)
        reponse = client.get("/comptes/enrolement/")
        self.assertContains(reponse, "data:image/svg+xml;base64,")
        self.assertIn("no-store", reponse["Cache-Control"])
        appareil = TOTPDevice.objects.get(user=user, confirmed=False)
        reponse = client.post("/comptes/enrolement/", {"jeton": f"{code_totp(appareil):06d}"})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(len(reponse.context["codes"]), 10)
        user.refresh_from_db()
        self.assertIsNone(user.mfa_enrolement_jusqu_a)
        self.assertTrue(TOTPDevice.objects.get(user=user).confirmed)
        self.assertTrue(AuditEvent.objects.filter(action="mfa_active", acteur=user).exists())
        self.assertEqual(client.get("/").status_code, 200)

    def test_code_faux_a_l_enrolement(self):
        user = creer_compte(role=LOGISTIQUE, mfa=False)
        user.mfa_enrolement_jusqu_a = timezone.now() + timedelta(hours=2)
        user.save()
        client = client_workshop()
        client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        client.get("/comptes/enrolement/")
        reponse = client.post("/comptes/enrolement/", {"jeton": "123456"})
        self.assertContains(reponse, "Code incorrect")
        self.assertFalse(TOTPDevice.objects.filter(user=user, confirmed=True).exists())

    def test_sans_mfa_et_fenetre_close_aucun_acces(self):
        user = creer_compte(role=DIRECTION, mfa=False)
        client = client_workshop()
        reponse = client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        reponse = client.get(reponse["Location"])
        self.assertEqual(reponse.status_code, 403)
        self.assertContains(reponse, "Second facteur requis", status_code=403)
        self.assertEqual(client.get("/").status_code, 302)
        self.assertFalse(TOTPDevice.objects.filter(user=user).exists())

    def test_un_compte_verifie_ne_peut_pas_ajouter_un_appareil(self):
        user = creer_compte(role=DIRECTION)
        client = client_workshop()
        connecter(client, user)
        self.assertRedirects(client.get("/comptes/enrolement/"), "/", fetch_redirect_response=False)


class RolesTests(TestCase):
    def test_compte_sans_role_n_accede_pas_aux_operations(self):
        user = creer_compte(role=None)
        client = client_workshop()
        connecter(client, user)
        for chemin in ("/", "/catalogue/", "/admin/"):
            with self.subTest(chemin=chemin):
                reponse = client.get(chemin)
                self.assertEqual(reponse.status_code, 403)
                self.assertContains(reponse, "Aucun rôle attribué", status_code=403)

    def test_superutilisateur_sans_role_refuse(self):
        user = creer_compte(role=None, superuser=True)
        client = client_workshop()
        connecter(client, user)
        self.assertEqual(client.get("/").status_code, 403)
        self.assertEqual(client.get("/admin/").status_code, 403)

    def _acces(self, role, attendus):
        user = creer_compte(email=f"{role[:4].lower()}@nevarys.test", role=role)
        client = client_workshop()
        connecter(client, user)
        for chemin, code in attendus.items():
            with self.subTest(role=role, chemin=chemin):
                self.assertEqual(client.get(chemin).status_code, code)
        return client

    def test_matrice_direction(self):
        client = self._acces(
            DIRECTION,
            {
                "/": 200,
                "/catalogue/": 200,
                "/commandes/": 200,
                "/stock/": 200,
                "/reglages/": 200,
                "/admin/": 200,
                "/admin/accounts/user/": 200,
                "/admin/operations/auditevent/": 200,
            },
        )
        self.assertContains(client.get("/"), "Administration avancée")

    def test_matrice_catalogue(self):
        client = self._acces(
            CATALOGUE,
            {
                "/": 200,
                "/catalogue/": 200,
                "/medias/": 200,
                "/campagnes/": 200,
                "/commandes/": 403,
                "/stock/": 403,
                "/reglages/": 403,
                "/admin/": 403,
                "/admin/accounts/user/": 403,
            },
        )
        page = client.get("/").content.decode()
        self.assertIn("/catalogue/", page)
        self.assertNotIn("/commandes/", page)
        self.assertNotIn("/admin/", page)

    def test_matrice_logistique(self):
        client = self._acces(
            LOGISTIQUE,
            {
                "/": 200,
                "/commandes/": 200,
                "/stock/": 200,
                "/catalogue/": 403,
                "/medias/": 403,
                "/reglages/": 403,
                "/admin/": 403,
            },
        )
        page = client.get("/").content.decode()
        self.assertIn("/stock/", page)
        self.assertNotIn("/catalogue/", page)

    def test_section_inconnue_404(self):
        self._acces(DIRECTION, {"/inconnue/": 404})

    def test_permissions_serveur_par_role(self):
        direction = creer_compte(email="d@nevarys.test", role=DIRECTION)
        catalogue = creer_compte(email="c@nevarys.test", role=CATALOGUE)
        logistique = creer_compte(email="l@nevarys.test", role=LOGISTIQUE)
        User = get_user_model()
        direction, catalogue, logistique = (User.objects.get(pk=u.pk) for u in (direction, catalogue, logistique))
        self.assertTrue(direction.has_perm("accounts.modifier_prix"))
        self.assertFalse(catalogue.has_perm("accounts.modifier_prix"))
        self.assertFalse(catalogue.has_perm("accounts.voir_coordonnees_clients"))
        self.assertTrue(logistique.has_perm("accounts.voir_coordonnees_clients"))
        self.assertFalse(logistique.has_perm("accounts.rembourser"))


class LimitationTests(TestCase):
    def test_cinq_echecs_suspendent_la_connexion(self):
        user = creer_compte(role=DIRECTION)
        client = client_workshop()
        for _ in range(5):
            client.post("/comptes/connexion/", {"username": user.email, "password": "mauvais"})
        reponse = client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        self.assertEqual(reponse.status_code, 429)
        self.assertContains(reponse, "Connexion suspendue", status_code=429)
        self.assertNotIn("_auth_user_id", client.session)


class GestionMfaTests(TestCase):
    def test_regenerer_les_codes_avec_le_code_actuel(self):
        user = creer_compte(role=CATALOGUE)
        client = client_workshop()
        connecter(client, user)
        appareil = TOTPDevice.objects.get(user=user)
        reponse = client.post("/comptes/mfa/", {"jeton": "000000"})
        self.assertContains(reponse, "Code incorrect")
        autoriser_reutilisation(appareil)
        reponse = client.post("/comptes/mfa/", {"jeton": f"{code_totp(appareil):06d}"})
        self.assertEqual(len(reponse.context["codes"]), 10)
        self.assertTrue(AuditEvent.objects.filter(action="codes_secours_regeneres").exists())


@override_settings(NEVARYS_MFA_OBLIGATOIRE=False)
class MfaFacultatifTests(TestCase):
    """Recette seulement : NEVARYS_MFA_OBLIGATOIRE=0, le mot de passe suffit."""

    def test_mot_de_passe_seul_ouvre_workshop_et_administration(self):
        user = creer_compte(role=DIRECTION, mfa=False)
        client = client_workshop()
        reponse = client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        self.assertRedirects(reponse, "/", fetch_redirect_response=False)
        self.assertContains(client.get("/"), "Bonjour Awa")
        self.assertEqual(client.get("/admin/").status_code, 200)
        self.assertTrue(AuditEvent.objects.filter(action="connexion", acteur=user).exists())

    def test_anonyme_et_compte_hors_equipe_toujours_refuses(self):
        client = client_workshop()
        self.assertTrue(client.get("/catalogue/")["Location"].startswith("/comptes/connexion/"))
        user = creer_compte(email="client@nevarys.test", staff=False, mfa=False)
        client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        self.assertTrue(client.get("/catalogue/")["Location"].startswith("/comptes/connexion/"))

    def test_la_production_refuse_de_demarrer_sans_second_facteur(self):
        import os
        import subprocess
        import sys

        env = {**os.environ, "DJANGO_SETTINGS_MODULE": "nevarys.settings.production", "NEVARYS_MFA_OBLIGATOIRE": "0"}
        resultat = subprocess.run(
            [sys.executable, "-c", "import django; django.setup()"], env=env, capture_output=True, text=True
        )
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("NEVARYS_MFA_OBLIGATOIRE", resultat.stderr)
