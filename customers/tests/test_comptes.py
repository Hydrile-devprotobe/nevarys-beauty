"""D01 — comptes clients BEAUTY : OTP, connexion, sessions, adresses, RGPD, commande."""

import re
import threading
from datetime import timedelta

from django.core import mail
from django.db import connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from accounts.tests.outils import client_beauty, client_workshop
from core import limitation
from customers import services
from customers.models import AdresseClient, Client, CodeVerification, ConsentementClient, LimiteClient, ObjetCode
from operations.models import AuditEvent, OutboxMessage
from operations.outbox import traiter_file
from orders.models import Commande
from payments.tests.outils import catalogue

MDP = "Prune-et-Or-2026!"
INSCRIPTION = {
    "prenom": "Aïcha",
    "nom": "Ngono",
    "email": "aicha@example.com",
    "telephone": "",
    "mot_de_passe": MDP,
    "cgv": "on",
}


def dernier_code():
    traiter_file()
    for message in reversed(mail.outbox):
        trouve = re.search(r"Votre code NÉVARYS : (\d{6})", message.body)
        if trouve:
            return trouve.group(1)
    raise AssertionError("aucun code envoyé")


def inscrit(navigateur=None, email="aicha@example.com", verifie=True, **extra):
    navigateur = navigateur or client_beauty()
    navigateur.post("/compte/inscription/", {**INSCRIPTION, "email": email, **extra})
    if verifie:
        navigateur.post("/compte/verification/", {"code": dernier_code()})
    return navigateur, Client.objects.get(email=email)


class InscriptionTests(TestCase):
    def setUp(self):
        catalogue()

    def test_page_inscription_et_champ_otp(self):
        navigateur = client_beauty()
        self.assertContains(navigateur.get("/compte/inscription/"), "Créer un compte")
        navigateur.post("/compte/inscription/", INSCRIPTION)
        page = navigateur.get("/compte/verification/")
        self.assertContains(page, 'autocomplete="one-time-code"')
        self.assertContains(page, 'inputmode="numeric"')

    def test_inscription_cree_un_compte_non_verifie_et_envoie_un_code_a_6_chiffres(self):
        navigateur = client_beauty()
        reponse = navigateur.post("/compte/inscription/", INSCRIPTION)
        self.assertRedirects(reponse, "/compte/verification/", fetch_redirect_response=False)
        client = Client.objects.get()
        self.assertIsNone(client.email_verifie_le)
        self.assertNotEqual(client.mot_de_passe, MDP)
        self.assertRegex(dernier_code(), r"^\d{6}$")
        self.assertEqual(mail.outbox[-1].to, ["aicha@example.com"])
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.CLIENT_INSCRIT).exists())

    def test_consentements_enregistres_et_actualites_desactivees_par_defaut(self):
        client_beauty().post("/compte/inscription/", INSCRIPTION)
        client = Client.objects.get()
        etats = {c.type: c.accorde for c in client.consentements.all()}
        self.assertEqual(etats, {"cgv": True, "confidentialite": True, "actualites_email": False})

    def test_cgv_obligatoires_et_mot_de_passe_court_refuse(self):
        navigateur = client_beauty()
        sans = {k: v for k, v in INSCRIPTION.items() if k != "cgv"}
        self.assertContains(navigateur.post("/compte/inscription/", sans), "Acceptez les conditions")
        court = navigateur.post("/compte/inscription/", {**INSCRIPTION, "mot_de_passe": "court"})
        self.assertContains(court, "trop court")
        self.assertEqual(Client.objects.count(), 0)

    def test_telephone_facultatif_normalise_en_e164(self):
        client_beauty().post("/compte/inscription/", {**INSCRIPTION, "telephone": "6 99 00 00 00"})
        self.assertEqual(Client.objects.get().telephone, "+237699000000")

    def test_code_jamais_stocke_en_clair(self):
        client_beauty().post("/compte/inscription/", INSCRIPTION)
        code = dernier_code()
        enregistrement = CodeVerification.objects.get()
        self.assertNotIn(code, enregistrement.empreinte)
        self.assertEqual(len(enregistrement.empreinte), 64)
        # purgé de la file une fois envoyé
        self.assertFalse(any("code" in m.contexte for m in OutboxMessage.objects.all()))

    def test_code_correct_verifie_l_email_ouvre_la_session_et_redirige_vers_bienvenue(self):
        navigateur = client_beauty()
        navigateur.post("/compte/inscription/", INSCRIPTION)
        reponse = navigateur.post("/compte/verification/", {"code": dernier_code()})
        self.assertRedirects(reponse, "/compte/bienvenue/", fetch_redirect_response=False)
        self.assertIsNotNone(Client.objects.get().email_verifie_le)
        self.assertContains(navigateur.get("/compte/bienvenue/"), "Bienvenue, Aïcha Ngono")

    def test_code_a_usage_unique(self):
        navigateur = client_beauty()
        navigateur.post("/compte/inscription/", INSCRIPTION)
        client = Client.objects.get()
        code = dernier_code()
        self.assertEqual(services.verifier_code(client, ObjetCode.INSCRIPTION, code), "ok")
        self.assertEqual(services.verifier_code(client, ObjetCode.INSCRIPTION, code), "expire")

    def test_cinq_essais_puis_blocage_meme_avec_le_bon_code(self):
        client_beauty().post("/compte/inscription/", INSCRIPTION)
        client = Client.objects.get()
        code = dernier_code()
        faux = "000000" if code != "000000" else "111111"
        resultats = [services.verifier_code(client, ObjetCode.INSCRIPTION, faux) for _ in range(5)]
        self.assertEqual(resultats, ["invalide"] * 4 + ["bloque"])
        self.assertEqual(services.verifier_code(client, ObjetCode.INSCRIPTION, code), "bloque")

    def test_code_expire_apres_dix_minutes(self):
        client_beauty().post("/compte/inscription/", INSCRIPTION)
        client = Client.objects.get()
        code = dernier_code()
        CodeVerification.objects.update(expire_le=timezone.now() - timedelta(seconds=1))
        self.assertEqual(services.verifier_code(client, ObjetCode.INSCRIPTION, code), "expire")

    def test_duree_de_validite_configuree_a_dix_minutes(self):
        client_beauty().post("/compte/inscription/", INSCRIPTION)
        c = CodeVerification.objects.get()
        self.assertAlmostEqual((c.expire_le - c.cree_le).total_seconds(), 600, delta=2)

    def test_nouveau_code_invalide_l_ancien(self):
        navigateur = client_beauty()
        navigateur.post("/compte/inscription/", INSCRIPTION)
        client = Client.objects.get()
        ancien = dernier_code()
        mail.outbox.clear()
        navigateur.post("/compte/verification/", {"action": "renvoyer"})
        nouveau = dernier_code()
        if ancien != nouveau:
            self.assertEqual(services.verifier_code(client, ObjetCode.INSCRIPTION, ancien), "invalide")
        self.assertEqual(services.verifier_code(client, ObjetCode.INSCRIPTION, nouveau), "ok")

    def test_renvoi_borne(self):
        navigateur = client_beauty()
        navigateur.post("/compte/inscription/", INSCRIPTION)
        for _ in range(6):
            navigateur.post("/compte/verification/", {"action": "renvoyer"}, follow=True)
        self.assertLessEqual(CodeVerification.objects.count(), 5)

    def test_verification_sans_inscription_renvoie_vers_l_inscription(self):
        self.assertRedirects(
            client_beauty().get("/compte/verification/"), "/compte/inscription/", fetch_redirect_response=False
        )


class AntiEnumerationTests(TestCase):
    def setUp(self):
        catalogue()
        inscrit()

    def test_inscription_avec_adresse_existante_donne_la_meme_reponse_sans_creer_de_compte(self):
        mail.outbox.clear()
        navigateur = client_beauty()
        reponse = navigateur.post("/compte/inscription/", {**INSCRIPTION, "mot_de_passe": "Autre-mot-de-passe-9!"})
        self.assertRedirects(reponse, "/compte/verification/", fetch_redirect_response=False)
        self.assertEqual(Client.objects.count(), 1)
        traiter_file()
        self.assertIn("déjà un compte", mail.outbox[-1].subject)
        # le mot de passe d'origine n'est pas modifié
        self.assertTrue(Client.objects.get().verifier_mot_de_passe(MDP))

    def test_connexion_meme_message_adresse_inconnue_ou_mauvais_mot_de_passe(self):
        a = client_beauty().post("/compte/connexion/", {"email": "inconnu@example.com", "mot_de_passe": MDP})
        b = client_beauty().post("/compte/connexion/", {"email": "aicha@example.com", "mot_de_passe": "faux-faux-faux"})
        self.assertContains(a, "Adresse e-mail ou mot de passe incorrect.")
        self.assertContains(b, "Adresse e-mail ou mot de passe incorrect.")
        self.assertEqual(a.status_code, b.status_code)

    def test_reinitialisation_meme_reponse_pour_adresse_inconnue(self):
        reponses = []
        for email in ("aicha@example.com", "inconnu@example.com"):
            nav = client_beauty()
            r = nav.post("/compte/mot-de-passe-oublie/", {"email": email})
            self.assertRedirects(r, "/compte/mot-de-passe-oublie/code/", fetch_redirect_response=False)
            reponses.append(nav.get("/compte/mot-de-passe-oublie/code/").content.decode().count("Si un compte existe"))
        self.assertEqual(reponses[0], reponses[1])
        self.assertGreater(reponses[0], 0)


class ConnexionTests(TestCase):
    def setUp(self):
        catalogue()
        _nav, self.client_obj = inscrit()

    def test_connexion_et_cycle_de_cle_de_session(self):
        navigateur = client_beauty()
        navigateur.get("/panier/")
        avant = navigateur.cookies["nevarys_session"].value if "nevarys_session" in navigateur.cookies else None
        reponse = navigateur.post("/compte/connexion/", {"email": "AICHA@example.com", "mot_de_passe": MDP})
        self.assertRedirects(reponse, "/compte/", fetch_redirect_response=False)
        apres = next(iter(navigateur.cookies.values())).value
        self.assertContains(navigateur.get("/compte/"), "Mon compte")
        if avant:
            self.assertNotEqual(avant, apres)

    def test_panier_conserve_a_la_connexion(self):
        navigateur = client_beauty()
        navigateur.post("/panier/ajouter/", {"sku": "SERUM-30"})
        navigateur.post("/compte/connexion/", {"email": "aicha@example.com", "mot_de_passe": MDP})
        self.assertContains(navigateur.get("/panier/"), "SERUM")

    def test_limitation_apres_cinq_echecs_meme_avec_le_bon_mot_de_passe(self):
        navigateur = client_beauty()
        for _ in range(5):
            navigateur.post("/compte/connexion/", {"email": "aicha@example.com", "mot_de_passe": "faux-faux-faux"})
        reponse = navigateur.post("/compte/connexion/", {"email": "aicha@example.com", "mot_de_passe": MDP})
        self.assertContains(reponse, "Trop de tentatives")
        self.assertNotIn("client_id", navigateur.session)

    def test_compte_non_verifie_redirige_vers_la_verification(self):
        inscrit(email="nouveau@example.com", verifie=False)
        reponse = client_beauty().post("/compte/connexion/", {"email": "nouveau@example.com", "mot_de_passe": MDP})
        self.assertRedirects(reponse, "/compte/verification/", fetch_redirect_response=False)

    def test_pages_du_compte_exigent_la_connexion_et_conservent_la_destination(self):
        reponse = client_beauty().get("/compte/adresses/")
        self.assertRedirects(reponse, "/compte/connexion/?suivant=/compte/adresses/", fetch_redirect_response=False)

    def test_redirection_ouverte_refusee(self):
        navigateur = client_beauty()
        r = navigateur.post(
            "/compte/connexion/", {"email": "aicha@example.com", "mot_de_passe": MDP, "suivant": "//evil.example/x"}
        )
        self.assertRedirects(r, "/compte/", fetch_redirect_response=False)

    def test_deconnexion_exige_un_post(self):
        navigateur, _c = inscrit(email="b@example.com")
        self.assertContains(navigateur.get("/compte/deconnexion/"), "Se déconnecter ?")
        self.assertContains(navigateur.get("/compte/"), "Mon compte")  # toujours connecté après le GET
        navigateur.post("/compte/deconnexion/")
        self.assertTrue(navigateur.get("/compte/")["Location"].startswith("/compte/connexion/"))

    def test_inactivite_ferme_la_session_avec_message(self):
        navigateur, _c = inscrit(email="c@example.com")
        session = navigateur.session
        session["client_activite"] = int(timezone.now().timestamp()) - 3 * 3600
        session.save()
        reponse = navigateur.get("/compte/", follow=True)
        self.assertContains(reponse, "Votre session a expiré")
        self.assertEqual(reponse.redirect_chain[-1][0].split("?")[0], "/compte/connexion/")

    def test_compte_absent_de_workshop(self):
        reponse = client_workshop().get("/compte/")
        self.assertNotEqual(reponse.status_code, 200)
        self.assertNotIn("/compte/connexion", reponse.get("Location", ""))

    def test_un_client_n_accede_pas_a_workshop(self):
        navigateur, _c = inscrit(email="d@example.com")
        reponse = client_workshop().get("/")
        self.assertIn(reponse.status_code, (302, 403, 404))


class SessionsTests(TestCase):
    def setUp(self):
        catalogue()

    def test_changement_de_mot_de_passe_deconnecte_les_autres_appareils(self):
        a, client = inscrit()
        b = client_beauty()
        b.post("/compte/connexion/", {"email": client.email, "mot_de_passe": MDP})
        self.assertContains(b.get("/compte/"), "Mon compte")
        r = a.post(
            "/compte/securite/mot-de-passe/",
            {"actuel": MDP, "mot_de_passe": "Nouveau-mot-2026!", "confirmation": "Nouveau-mot-2026!"},
        )
        self.assertRedirects(r, "/compte/securite/", fetch_redirect_response=False)
        self.assertContains(a.get("/compte/"), "Mon compte")  # l'appareil courant reste connecté
        self.assertEqual(b.get("/compte/").status_code, 302)  # l'autre est déconnecté
        traiter_file()
        self.assertTrue(any("mot de passe" in m.subject for m in mail.outbox))

    def test_mauvais_mot_de_passe_actuel_refuse(self):
        a, _c = inscrit()
        r = a.post(
            "/compte/securite/mot-de-passe/",
            {"actuel": "faux", "mot_de_passe": "Nouveau-mot-2026!", "confirmation": "Nouveau-mot-2026!"},
        )
        self.assertContains(r, "mot de passe actuel est incorrect")

    def test_deconnecter_partout_conserve_l_appareil_courant(self):
        a, client = inscrit()
        b = client_beauty()
        b.post("/compte/connexion/", {"email": client.email, "mot_de_passe": MDP})
        a.post("/compte/securite/deconnecter-partout/")
        self.assertContains(a.get("/compte/"), "Mon compte")
        self.assertEqual(b.get("/compte/").status_code, 302)
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.CLIENT_SESSIONS_FERMEES).exists())

    def test_reinitialisation_complete_puis_connexion(self):
        _a, client = inscrit()
        nav = client_beauty()
        nav.post("/compte/mot-de-passe-oublie/", {"email": client.email})
        r = nav.post("/compte/mot-de-passe-oublie/code/", {"code": dernier_code()})
        self.assertRedirects(r, "/compte/mot-de-passe-oublie/nouveau/", fetch_redirect_response=False)
        nav.post(
            "/compte/mot-de-passe-oublie/nouveau/",
            {"mot_de_passe": "Reinit-mot-2026!", "confirmation": "Reinit-mot-2026!"},
        )
        r = client_beauty().post("/compte/connexion/", {"email": client.email, "mot_de_passe": "Reinit-mot-2026!"})
        self.assertRedirects(r, "/compte/", fetch_redirect_response=False)
        ancien = client_beauty().post("/compte/connexion/", {"email": client.email, "mot_de_passe": MDP})
        self.assertContains(ancien, "incorrect")

    def test_page_de_nouveau_mot_de_passe_inaccessible_sans_code(self):
        r = client_beauty().get("/compte/mot-de-passe-oublie/nouveau/")
        self.assertRedirects(r, "/compte/mot-de-passe-oublie/", fetch_redirect_response=False)

    def test_code_de_reinitialisation_inutilisable_pour_une_suppression(self):
        _a, client = inscrit()
        services.envoyer_code(client, ObjetCode.REINITIALISATION)
        code = dernier_code()
        self.assertEqual(services.verifier_code(client, ObjetCode.SUPPRESSION, code), "expire")


class AdressesTests(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=2)
        self.nav, self.client_obj = inscrit()
        self.donnees = {
            "libelle": "Domicile",
            "nom_complet": "Aïcha Ngono",
            "telephone": "6 99 00 00 00",
            "zone": self.zone.pk,
            "quartier": "Akwa",
            "repere": "Près du marché",
            "par_defaut": "on",
        }

    def test_creation_premiere_adresse_par_defaut(self):
        r = self.nav.post("/compte/adresses/nouvelle/", {**self.donnees, "par_defaut": ""})
        self.assertRedirects(r, "/compte/adresses/", fetch_redirect_response=False)
        self.assertTrue(AdresseClient.objects.get().par_defaut)

    def test_quartier_non_desservi_refuse(self):
        r = self.nav.post("/compte/adresses/nouvelle/", {**self.donnees, "quartier": "Inconnu-ville"})
        self.assertContains(r, "ne livrons pas encore ce quartier")

    def test_une_seule_adresse_par_defaut(self):
        self.nav.post("/compte/adresses/nouvelle/", self.donnees)
        self.nav.post("/compte/adresses/nouvelle/", {**self.donnees, "libelle": "Bureau"})
        self.assertEqual(AdresseClient.objects.filter(par_defaut=True).count(), 1)
        self.assertEqual(AdresseClient.objects.get(par_defaut=True).libelle, "Bureau")

    def test_maximum_dix_adresses(self):
        for i in range(AdresseClient.MAXIMUM):
            self.nav.post("/compte/adresses/nouvelle/", {**self.donnees, "libelle": f"A{i}", "par_defaut": ""})
        self.assertEqual(AdresseClient.objects.count(), 10)
        r = self.nav.post("/compte/adresses/nouvelle/", {**self.donnees, "libelle": "Onzième"}, follow=True)
        self.assertContains(r, "maximum de 10 adresses")
        self.assertEqual(AdresseClient.objects.count(), 10)

    def test_adresse_d_un_autre_client_introuvable(self):
        autre, autre_client = inscrit(email="autre@example.com")
        autre.post("/compte/adresses/nouvelle/", self.donnees)
        a = AdresseClient.objects.get(client=autre_client)
        self.assertEqual(self.nav.get(f"/compte/adresses/{a.pk}/").status_code, 404)
        self.assertEqual(self.nav.post(f"/compte/adresses/{a.pk}/supprimer/").status_code, 404)
        self.assertEqual(AdresseClient.objects.filter(pk=a.pk).count(), 1)

    def test_suppression_reporte_le_defaut_et_exige_post(self):
        self.nav.post("/compte/adresses/nouvelle/", self.donnees)
        self.nav.post("/compte/adresses/nouvelle/", {**self.donnees, "libelle": "Bureau", "par_defaut": ""})
        defaut = AdresseClient.objects.get(par_defaut=True)
        self.assertEqual(self.nav.get(f"/compte/adresses/{defaut.pk}/supprimer/").status_code, 405)
        self.nav.post(f"/compte/adresses/{defaut.pk}/supprimer/")
        self.assertEqual(AdresseClient.objects.get().par_defaut, True)

    def test_liste_utilise_le_composant_de_confirmation(self):
        self.nav.post("/compte/adresses/nouvelle/", self.donnees)
        self.assertContains(self.nav.get("/compte/adresses/"), "data-confirmer=")


class CommandeEtRattachementTests(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=30)

    def _commander(self, nav, **extra):
        nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        donnees = {
            "zone": "douala-pilote",
            "quartier": "Akwa",
            "repere": "",
            "nom": "Aïcha Ngono",
            "telephone": "6 99 00 00 00",
            "email": "aicha@example.com",
            "operateur": "mtn",
            "cgv": "on",
            "total_attendu": "16000",
            **extra,
        }
        return nav.post("/commande/", donnees)

    def test_commande_d_un_client_connecte_est_rattachee(self):
        nav, client = inscrit()
        self._commander(nav)
        self.assertEqual(Commande.objects.get().client, client)

    def test_commande_invitee_reste_sans_client(self):
        self._commander(client_beauty())
        self.assertIsNone(Commande.objects.get().client)

    def test_commandes_invitees_rattachees_apres_verification_de_l_email(self):
        self._commander(client_beauty())
        nav = client_beauty()
        nav.post("/compte/inscription/", INSCRIPTION)
        self.assertIsNone(Commande.objects.get().client)  # pas de rattachement avant vérification
        r = nav.post("/compte/verification/", {"code": dernier_code()}, follow=True)
        self.assertContains(r, "rattachée")
        self.assertEqual(Commande.objects.get().client, Client.objects.get())
        self.assertContains(nav.get("/compte/commandes/"), Commande.objects.get().reference)

    def test_autre_adresse_email_jamais_rattachee(self):
        self._commander(client_beauty(), email="autre@example.com")
        inscrit()
        self.assertIsNone(Commande.objects.get().client)

    def test_formulaire_prerempli_par_adresse_par_defaut(self):
        nav, _c = inscrit()
        nav.post(
            "/compte/adresses/nouvelle/",
            {
                "libelle": "Domicile",
                "nom_complet": "Aïcha Ngono",
                "telephone": "6 99 00 00 00",
                "zone": self.zone.pk,
                "quartier": "Akwa",
                "repere": "Face pharmacie",
                "par_defaut": "on",
            },
        )
        nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        page = nav.get("/commande/").content.decode()
        self.assertIn("Face pharmacie", page)
        self.assertIn("Connecté avec aicha@example.com", page)

    def test_invite_voit_les_liens_de_connexion(self):
        nav = client_beauty()
        nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        self.assertContains(nav.get("/commande/"), "Achat sans compte")

    def test_historique_filtre_et_pagination(self):
        nav, client = inscrit()
        for _ in range(12):
            # COR-13 : ce test porte sur la pagination de l'historique, pas sur le quota métier de session
            # (10 commandes / 10 min, testé dans core/tests/test_limitation_a02.py). Seul ce compteur est remis à zéro
            # entre deux créations ; le seuil reste celui de NEVARYS_DEBIT, inchangé.
            services.reinitialiser_limite("commande:session", limitation.pseudonyme(nav.session.session_key))
            self._commander(nav)
        page = nav.get("/compte/commandes/").content.decode()
        self.assertEqual(page.count("lien-carte"), 10)
        self.assertIn("page=2", page)
        self.assertEqual(nav.get("/compte/commandes/?statut=paye").status_code, 200)


class DonneesPersonnellesTests(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=5)
        self.nav, self.client_obj = inscrit()

    def test_export_post_uniquement_et_contenu(self):
        self.assertEqual(self.nav.get("/compte/confidentialite/export/").status_code, 405)
        r = self.nav.post("/compte/confidentialite/export/")
        self.assertEqual(r["Content-Type"], "application/json; charset=utf-8")
        self.assertIn("attachment", r["Content-Disposition"])
        donnees = r.json()
        self.assertEqual(donnees["client"]["email"], "aicha@example.com")
        self.assertNotIn("mot_de_passe", r.content.decode())
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.CLIENT_DONNEES_EXPORTEES).exists())

    def test_suppression_exige_mot_de_passe_puis_code(self):
        r = self.nav.post("/compte/confidentialite/suppression/", {"mot_de_passe": "faux"})
        self.assertContains(r, "mot de passe est incorrect")
        self.assertEqual(
            self.nav.get("/compte/confidentialite/suppression/code/").status_code, 302
        )  # pas d'étape 2 directe
        r = self.nav.post("/compte/confidentialite/suppression/", {"mot_de_passe": MDP})
        self.assertRedirects(r, "/compte/confidentialite/suppression/code/", fetch_redirect_response=False)
        faux = self.nav.post("/compte/confidentialite/suppression/code/", {"code": "000001"})
        self.assertNotEqual(faux.status_code, 302)
        self.assertEqual(Client.objects.get().supprime_le, None)

    def test_suppression_anonymise_detache_les_commandes_et_ferme_la_session(self):
        self.nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        self.nav.post(
            "/commande/",
            {
                "zone": "douala-pilote",
                "quartier": "Akwa",
                "repere": "",
                "nom": "Aïcha",
                "telephone": "6 99 00 00 00",
                "email": "aicha@example.com",
                "operateur": "mtn",
                "cgv": "on",
                "total_attendu": "16000",
            },
        )
        self.nav.post(
            "/compte/adresses/nouvelle/",
            {
                "libelle": "D",
                "nom_complet": "A",
                "telephone": "6 99 00 00 00",
                "zone": self.zone.pk,
                "quartier": "Akwa",
                "par_defaut": "on",
            },
        )
        self.nav.post("/compte/confidentialite/suppression/", {"mot_de_passe": MDP})
        r = self.nav.post("/compte/confidentialite/suppression/code/", {"code": dernier_code()})
        self.assertRedirects(r, "/", fetch_redirect_response=False)
        client = Client.objects.get()
        self.assertIsNotNone(client.supprime_le)
        self.assertTrue(client.email.endswith("@anonyme.invalide"))
        self.assertEqual((client.prenom, client.nom, client.telephone, client.mot_de_passe), ("", "", "", ""))
        self.assertEqual(AdresseClient.objects.count(), 0)
        self.assertEqual(ConsentementClient.objects.count(), 0)
        self.assertIsNone(Commande.objects.get().client)  # la commande reste, détachée
        self.assertEqual(self.nav.get("/compte/").status_code, 302)
        traiter_file()
        self.assertIn("supprimé", mail.outbox[-1].subject)
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.CLIENT_SUPPRIME).exists())
        # l'adresse peut servir à un nouveau compte
        client_beauty().post("/compte/inscription/", INSCRIPTION)
        self.assertEqual(Client.objects.filter(email="aicha@example.com").count(), 1)

    def test_preferences_marketing_tracees_sans_ecraser_l_historique(self):
        self.nav.post("/compte/preferences/", {"actualites": "on"})
        self.nav.post("/compte/preferences/", {})
        lignes = list(self.client_obj.consentements.filter(type="actualites_email").values_list("accorde", flat=True))
        self.assertEqual(
            lignes, [False, True, False]
        )  # inscription, activation, retrait (du plus récent au plus ancien : retrait en tête)
        self.assertFalse(services.etat_consentement(self.client_obj, "actualites_email"))

    def test_profil_mis_a_jour(self):
        self.nav.post("/compte/profil/", {"prenom": "Fatou", "nom": "Mbarga", "telephone": ""})
        self.client_obj.refresh_from_db()
        self.assertEqual(self.client_obj.nom_affiche, "Fatou Mbarga")


class SecuriteTests(TestCase):
    def setUp(self):
        catalogue()

    def test_pages_du_compte_non_indexees_et_sans_cache(self):
        nav, _c = inscrit()
        for url in ("/compte/", "/compte/profil/", "/compte/securite/", "/compte/confidentialite/"):
            r = nav.get(url)
            self.assertIn("no-store", r["Cache-Control"], url)
            self.assertContains(r, 'name="robots" content="noindex"')

    def test_csrf_actif_sur_les_formulaires(self):
        from django.test import Client as Navigateur

        brut = Navigateur(enforce_csrf_checks=True, HTTP_HOST="beauty.localhost")
        self.assertEqual(brut.post("/compte/connexion/", {"email": "a@b.cc", "mot_de_passe": "x"}).status_code, 403)

    def test_str_du_client_sans_donnee_personnelle(self):
        _nav, client = inscrit()
        self.assertNotIn("aicha", str(client))

    def test_limites_sans_donnee_personnelle(self):
        client_beauty().post("/compte/connexion/", {"email": "aicha@example.com", "mot_de_passe": "x" * 12})
        for ligne in LimiteClient.objects.all():
            self.assertNotIn("aicha", ligne.cle)

    @override_settings(NEVARYS_CLIENT_OTP_ESSAIS=2)
    def test_nombre_d_essais_configurable(self):
        client_beauty().post("/compte/inscription/", INSCRIPTION)
        client = Client.objects.get()
        code = dernier_code()
        faux = "000000" if code != "000000" else "111111"
        self.assertEqual(services.verifier_code(client, ObjetCode.INSCRIPTION, faux), "invalide")
        self.assertEqual(services.verifier_code(client, ObjetCode.INSCRIPTION, faux), "bloque")


class ConcurrenceOtpTests(TransactionTestCase):
    def test_deux_validations_simultanees_du_meme_code_n_aboutissent_qu_une_fois(self):
        catalogue()
        client_beauty().post("/compte/inscription/", INSCRIPTION)
        client = Client.objects.get()
        code = dernier_code()
        resultats = []

        def valider():
            try:
                resultats.append(services.verifier_code(client, ObjetCode.INSCRIPTION, code))
            finally:
                connections.close_all()

        fils = [threading.Thread(target=valider) for _ in range(4)]
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        self.assertEqual(resultats.count("ok"), 1)


class PurgeTests(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=5)

    def _commande_livree_ancienne(self):
        nav = client_beauty()
        nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        nav.post(
            "/commande/",
            {
                "zone": "douala-pilote",
                "quartier": "Akwa",
                "repere": "",
                "nom": "Aïcha",
                "telephone": "6 99 00 00 00",
                "email": "x@example.com",
                "operateur": "mtn",
                "cgv": "on",
                "total_attendu": "16000",
            },
        )
        Commande.objects.update(
            statut_paiement="paye", statut_logistique="livree", cree_le=timezone.now() - timedelta(days=4000)
        )

    def test_sans_duree_configuree_aucune_commande_modifiee(self):
        from django.core.management import call_command

        self._commande_livree_ancienne()
        call_command("nevarys_purge_clients", "--appliquer", stdout=__import__("io").StringIO())
        self.assertEqual(Commande.objects.get().email, "x@example.com")

    @override_settings(NEVARYS_CLIENT_CONSERVATION_COMMANDES_JOURS=365)
    def test_simulation_par_defaut_puis_application(self):
        import io

        from django.core.management import call_command

        self._commande_livree_ancienne()
        call_command("nevarys_purge_clients", stdout=io.StringIO())
        self.assertEqual(Commande.objects.get().email, "x@example.com")
        call_command("nevarys_purge_clients", "--appliquer", stdout=io.StringIO())
        commande = Commande.objects.get()
        self.assertEqual((commande.nom, commande.telephone), ("Anonymisé", ""))

    def test_codes_et_compteurs_perimes_purges(self):
        import io

        from django.core.management import call_command

        client_beauty().post("/compte/inscription/", INSCRIPTION)
        CodeVerification.objects.update(expire_le=timezone.now() - timedelta(days=3))
        LimiteClient.objects.update(debut=timezone.now() - timedelta(days=5))
        call_command("nevarys_purge_clients", stdout=io.StringIO())
        self.assertEqual(CodeVerification.objects.count(), 0)
        # V03 : les lignes de configuration (cfg-) ne sont jamais purgées ; aucune identité périmée ne subsiste.
        self.assertEqual(LimiteClient.objects.exclude(cle__startswith="cfg-").count(), 0)
        budget = LimiteClient.objects.filter(cle="cfg-budget").first()
        self.assertIsNotNone(budget)
        self.assertEqual(budget.compteur, 0, "le budget suit exactement les identités purgées")


class MigrationsReversiblesTests(TransactionTestCase):
    """Migrations additives : retour arrière puis réapplication sur base de test fictive."""

    def test_aller_retour(self):
        from django.core.management import call_command

        call_command("migrate", "customers", "zero", verbosity=0)
        self.assertNotIn("customers_client", connection_tables())
        call_command("migrate", verbosity=0)
        self.assertIn("customers_client", connection_tables())


def connection_tables():
    from django.db import connection

    return connection.introspection.table_names()
