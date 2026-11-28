"""D13 — entreprise, branding, e-mails (lecture), intégrations, paiement (lecture), affichage, SMTP préparé."""

import io
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from catalog.tests.fabriques import marche_cm, visuel, zone
from entreprise import diagnostic
from entreprise.models import PreferenceAffichage, ProfilEntreprise
from operations.models import AuditEvent, OutboxMessage

PAGES_DIRECTION = (
    "/reglages/entreprise/",
    "/reglages/branding/",
    "/reglages/emails/",
    "/reglages/integrations/",
    "/reglages/paiement/",
)


def connecte(role, email="d@nevarys.test"):
    nav = client_workshop()
    connecter(nav, creer_compte(email=email, role=role))
    return nav


class BaseD13(TestCase):
    def setUp(self):
        zone(marche_cm())


class PermissionsTests(BaseD13):
    def test_direction_accede_a_toutes_les_pages(self):
        nav = connecte(DIRECTION)
        for url in PAGES_DIRECTION + ("/reglages/affichage/",):
            self.assertEqual(nav.get(url).status_code, 200, url)

    def test_catalogue_et_logistique_refuses_sauf_affichage(self):
        for role, email in ((CATALOGUE, "c@nevarys.test"), (LOGISTIQUE, "l@nevarys.test")):
            nav = connecte(role, email)
            for url in PAGES_DIRECTION:
                self.assertEqual(nav.get(url).status_code, 403, (role, url))
            self.assertEqual(nav.post("/reglages/entreprise/", {"nom_commercial": "X"}).status_code, 403)
            self.assertEqual(nav.get("/reglages/affichage/").status_code, 200)

    def test_anonyme_redirige_et_beauty_sans_ces_routes(self):
        self.assertEqual(client_workshop().get("/reglages/entreprise/").status_code, 302)
        self.assertEqual(client_beauty().get("/reglages/entreprise/").status_code, 404)

    def test_page_reglages_liste_la_configuration(self):
        page = connecte(DIRECTION).get("/reglages/").content.decode()
        for lien in (
            "/reglages/entreprise/",
            "/reglages/branding/",
            "/reglages/emails/",
            "/reglages/integrations/",
            "/reglages/affichage/",
        ):
            self.assertIn(f'href="{lien}"', page)


class EntrepriseTests(BaseD13):
    def setUp(self):
        super().setUp()
        self.nav = connecte(DIRECTION)

    def test_demarre_vide_et_beauty_n_affiche_rien_d_invente(self):
        page = client_beauty().get("/").content.decode()
        self.assertNotIn("coordonnees-entreprise", page)
        self.assertFalse(ProfilEntreprise.objects.exists() and ProfilEntreprise.objects.get().renseigne)

    def test_enregistrement_normalisation_et_audit(self):
        reponse = self.nav.post(
            "/reglages/entreprise/",
            {
                "nom_commercial": "NÉVARYS",
                "adresse": "Rue test",
                "ville": "Douala",
                "email_contact": "contact@nevarys.test",
                "telephone_contact": "6 99 00 00 00",
                "horaires": "Lun-Sam 9h-18h",
                "lien_instagram": "https://instagram.com/nevarys",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        profil = ProfilEntreprise.objects.get()
        self.assertEqual(
            (profil.pk, profil.telephone_contact, profil.modifie_par.email), (1, "+237699000000", "d@nevarys.test")
        )
        evenement = AuditEvent.objects.get(action=AuditEvent.Action.ENTREPRISE_MODIFIEE)
        self.assertIn("nom_commercial", evenement.details["champs"])
        self.assertNotIn("contact@nevarys.test", str(evenement.details))

    def test_enregistrement_unique(self):
        self.nav.post("/reglages/entreprise/", {"nom_commercial": "A"})
        self.nav.post("/reglages/entreprise/", {"nom_commercial": "B"})
        self.assertEqual(ProfilEntreprise.objects.count(), 1)
        self.assertEqual(ProfilEntreprise.objects.get().nom_commercial, "B")

    def test_liens_https_obligatoires_et_telephone_valide(self):
        for champ in ("lien_instagram", "lien_facebook", "lien_tiktok", "lien_whatsapp"):
            reponse = self.nav.post("/reglages/entreprise/", {champ: "javascript:alert(1)"})
            self.assertEqual(reponse.status_code, 200, champ)
            reponse = self.nav.post("/reglages/entreprise/", {champ: "http://exemple.cm/x"})
            self.assertContains(reponse, "https://")
        self.assertContains(
            self.nav.post("/reglages/entreprise/", {"telephone_contact": "abc"}), "numéro camerounais valide"
        )
        self.assertFalse(ProfilEntreprise.objects.exists() and ProfilEntreprise.objects.get().renseigne)

    def test_pied_de_page_beauty_affiche_et_echappe(self):
        self.nav.post(
            "/reglages/entreprise/",
            {
                "nom_commercial": "<b>NÉVARYS</b>",
                "adresse": "Rue test",
                "ville": "Douala",
                "email_contact": "contact@nevarys.test",
                "telephone_contact": "6 99 00 00 00",
                "lien_instagram": "https://instagram.com/nevarys",
            },
        )
        page = client_beauty().get("/").content.decode()
        self.assertIn("coordonnees-entreprise", page)
        self.assertIn("&lt;b&gt;NÉVARYS&lt;/b&gt;", page)
        self.assertNotIn("<b>NÉVARYS</b>", page)
        self.assertIn("mailto:contact@nevarys.test", page)
        self.assertIn('href="https://instagram.com/nevarys" rel="noopener noreferrer"', page)
        self.assertIn("tel:+237699000000", page)

    def test_informations_juridiques_non_publiees(self):
        self.nav.post(
            "/reglages/entreprise/",
            {"nom_commercial": "NÉVARYS", "numero_contribuable": "M0123456789", "registre_commerce": "RC/DLA/2026/X/1"},
        )
        page = client_beauty().get("/").content.decode()
        self.assertNotIn("M0123456789", page)  # NIU et RCCM : non affichés tant que le texte légal n'est pas validé


class BrandingTests(BaseD13):
    def setUp(self):
        super().setUp()
        self.nav = connecte(DIRECTION)

    def test_signature_affichee_au_pied(self):
        self.nav.post("/reglages/branding/", {"slogan": "L'élégance au quotidien"})
        self.assertIn("L&#x27;élégance au quotidien", client_beauty().get("/").content.decode())

    def test_logo_non_documente_refuse(self):
        media = visuel(alt="", droits="")
        reponse = self.nav.post("/reglages/branding/", {"slogan": "", "logo": media.pk})
        self.assertContains(reponse, "Visuel non publiable")
        self.assertIsNone(ProfilEntreprise.obtenir().logo)

    def test_logo_documente_publie_puis_affiche(self):
        media = visuel()
        self.nav.post("/reglages/branding/", {"slogan": "", "logo": media.pk})
        profil = ProfilEntreprise.obtenir()
        media.refresh_from_db()
        self.assertEqual(profil.logo, media)
        self.assertEqual(media.statut, "publie")
        page = client_beauty().get("/").content.decode()
        self.assertIn('class="logo-pied"', page)

    def test_logo_non_publie_ne_remplace_pas_le_logo_statique(self):
        media = visuel()
        profil = ProfilEntreprise.obtenir()
        profil.logo = media
        profil.save()
        self.assertEqual(media.statut, "prive")
        self.assertNotIn('class="logo-pied"', client_beauty().get("/").content.decode())

    def test_retour_au_logo_par_defaut(self):
        media = visuel()
        self.nav.post("/reglages/branding/", {"slogan": "", "logo": media.pk})
        self.nav.post("/reglages/branding/", {"slogan": "", "logo": ""})
        self.assertIsNone(ProfilEntreprise.obtenir().logo)


class EmailsEtSecretsTests(BaseD13):
    SECRETS = ("mot-de-passe-secret-xyz", "identifiant-smtp-xyz")

    def smtp(self):
        return override_settings(
            EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
            EMAIL_HOST="smtp.fournisseur.cm",
            EMAIL_PORT=587,
            EMAIL_USE_TLS=True,
            EMAIL_HOST_USER=self.SECRETS[1],
            EMAIL_HOST_PASSWORD=self.SECRETS[0],
            DEFAULT_FROM_EMAIL="NÉVARYS <commandes@nevarys.cm>",
        )

    def test_aucun_secret_affiche(self):
        nav = connecte(DIRECTION)
        with self.smtp():
            page = nav.get("/reglages/emails/").content.decode()
            integrations = nav.get("/reglages/integrations/").content.decode()
        for secret in self.SECRETS:
            self.assertNotIn(secret, page)
            self.assertNotIn(secret, integrations)
        self.assertIn("smtp.fournisseur.cm:587", page)

    def test_mode_console_par_defaut_et_non_pret(self):
        statut = diagnostic.statut_email()
        self.assertIn(statut["mode"], ("test", "console"))
        self.assertFalse(statut["reel"])
        self.assertFalse(statut["pret"])

    def test_controles_conformes_avec_une_configuration_complete(self):
        with self.smtp():
            statut = diagnostic.statut_email()
        self.assertTrue(statut["reel"])
        self.assertTrue(statut["pret"], statut["controles"])

    def test_expediteur_fictif_ou_tls_absent_non_pret(self):
        with self.smtp(), override_settings(DEFAULT_FROM_EMAIL="NÉVARYS <ne-pas-repondre@example.com>"):
            self.assertFalse(diagnostic.statut_email()["pret"])
        with self.smtp(), override_settings(EMAIL_USE_TLS=False):
            self.assertFalse(diagnostic.statut_email()["pret"])

    def test_file_des_messages_comptee(self):
        from django.utils import timezone

        OutboxMessage.objects.create(
            type="x",
            cle_dedup="k1",
            destinataire="a@b.cc",
            contexte={},
            statut="en_attente",
            prochain_essai=timezone.now(),
        )
        self.assertEqual(diagnostic.file_messages()["en_attente"], 1)
        self.assertContains(connecte(DIRECTION).get("/reglages/emails/"), "File des messages sortants")

    def test_cles_de_paiement_jamais_affichees(self):
        nav = connecte(DIRECTION)
        with override_settings(
            NEVARYS_PAIEMENT_ADAPTATEUR="notchpay",
            NOTCHPAY_PUBLIC_KEY="pk_test_CLE-PUBLIQUE-SECRETE",
            NOTCHPAY_WEBHOOK_SECRET="hash-secret-xyz",
        ):
            pages = (
                nav.get("/reglages/paiement/").content.decode()
                + nav.get("/reglages/integrations/").content.decode()
                + nav.get("/reglages/").content.decode()
            )
        self.assertNotIn("CLE-PUBLIQUE-SECRETE", pages)
        self.assertNotIn("hash-secret-xyz", pages)
        self.assertIn("Clés de test : aucun débit réel", pages)

    def test_statuts_des_integrations(self):
        etats = {i["cle"]: i["actif"] for i in diagnostic.integrations()}
        self.assertEqual(
            (etats["assistant"], etats["sms"], etats["push"], etats["liens"]), (False, False, False, False)
        )
        page = connecte(DIRECTION).get("/reglages/integrations/").content.decode()
        self.assertIn("Aucun fournisseur actif", page)
        self.assertIn("Inactif", page)


class DiagnosticSmtpTests(TestCase):
    def appeler(self, *args):
        sortie = io.StringIO()
        call_command("nevarys_smtp_diagnostic", *args, stdout=sortie)
        return sortie.getvalue()

    def test_diagnostic_seul_n_envoie_rien(self):
        with mock.patch("entreprise.management.commands.nevarys_smtp_diagnostic.send_mail") as envoi:
            sortie = self.appeler()
        envoi.assert_not_called()
        self.assertIn("aucun envoi", sortie)
        self.assertIn("prêt pour l'activation : non", sortie)

    def test_envoi_refuse_sans_confirmation(self):
        with self.assertRaisesMessage(CommandError, "--oui-envoi-reel"):
            self.appeler("--envoyer-a", "x@exemple.cm")

    def test_envoi_refuse_hors_smtp(self):
        with self.assertRaisesMessage(CommandError, "pas SMTP"):
            self.appeler("--envoyer-a", "x@exemple.cm", "--oui-envoi-reel")

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
        EMAIL_HOST="smtp.f.cm",
        EMAIL_PORT=587,
        EMAIL_USE_TLS=True,
        EMAIL_HOST_USER="u",
        EMAIL_HOST_PASSWORD="p",
        DEFAULT_FROM_EMAIL="N <a@nevarys.cm>",
    )
    def test_envoi_unique_quand_tout_est_conforme_et_confirme(self):
        with mock.patch("entreprise.management.commands.nevarys_smtp_diagnostic.send_mail") as envoi:
            sortie = self.appeler("--envoyer-a", "x@exemple.cm", "--oui-envoi-reel")
        envoi.assert_called_once()
        self.assertIn("envoyé", sortie)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
        EMAIL_HOST="smtp.f.cm",
        EMAIL_PORT=587,
        EMAIL_USE_TLS=True,
        EMAIL_HOST_USER="u",
        EMAIL_HOST_PASSWORD="MOT-DE-PASSE-SECRET",
        DEFAULT_FROM_EMAIL="N <a@example.com>",
    )
    def test_envoi_refuse_si_controles_non_conformes_et_aucun_secret_imprime(self):
        with self.assertRaisesMessage(CommandError, "contrôles"):
            self.appeler("--envoyer-a", "x@exemple.cm", "--oui-envoi-reel")
        self.assertNotIn("MOT-DE-PASSE-SECRET", self.appeler())


class AffichageTests(BaseD13):
    def test_preferences_enregistrees_et_appliquees(self):
        nav = connecte(DIRECTION)
        nav.post("/reglages/affichage/", {"densite": "compacte", "animations_reduites": "on", "texte_agrandi": "on"})
        preference = PreferenceAffichage.objects.get()
        self.assertEqual(
            (preference.densite, preference.animations_reduites, preference.texte_agrandi), ("compacte", True, True)
        )
        page = nav.get("/stock/").content.decode()
        self.assertIn('data-densite="compacte"', page)
        self.assertIn('data-animations="reduites"', page)
        self.assertIn('data-texte="grand"', page)

    def test_defaut_sans_attributs_et_propre_a_chaque_compte(self):
        a = connecte(DIRECTION, "a@nevarys.test")
        b = connecte(CATALOGUE, "b@nevarys.test")
        a.post("/reglages/affichage/", {"densite": "compacte"})
        self.assertNotIn("data-densite", b.get("/").content.decode())
        self.assertIn('data-densite="compacte"', a.get("/").content.decode())

    def test_valeur_invalide_refusee(self):
        nav = connecte(DIRECTION)
        reponse = nav.post("/reglages/affichage/", {"densite": "enorme"})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(PreferenceAffichage.objects.count(), 0)
