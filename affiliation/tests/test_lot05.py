"""LOT 05, phase A : récupération de compte et vérifications simulées (R-53), fenêtre effective (R-54),
mineurs de sécurité (R-59)."""

import re
from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.roles import DIRECTION
from accounts.tests.outils import client_beauty, creer_compte
from affiliation import attribution, canaux, comptes, recuperation
from affiliation.models import DefiAffilie, LimiteAffilie

from .outils import MDP, actif, lien_de, ouvrir

NOUVEAU = "Nouveau-Mot-De-Passe-2026!"


def lien_recu(email):
    corps = canaux.derniers(email, "email")[-1]["corps"]
    return re.search(r"https?://\S+", corps).group(0)


class Recuperation(TestCase):
    def setUp(self):
        canaux.BOITE_SIMULEE.clear()
        self.direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        ouvrir()
        self.a = actif(self.direction)

    def test_parcours_complet_jeton_hache_usage_unique_sessions_revoquees(self):
        nav = client_beauty()
        nav.post("/affilies/connexion/", {"email": self.a.email, "mot_de_passe": MDP})
        self.assertEqual(nav.get("/affilies/espace/").status_code, 200)
        r = client_beauty().post("/affilies/mot-de-passe-oublie/", {"email": self.a.email})
        self.assertEqual((r.status_code, r["Location"]), (302, "/affilies/connexion/"))
        url = lien_recu(self.a.email)
        jeton = url.rstrip("/").rsplit("/", 1)[-1]
        defi = DefiAffilie.objects.get(affilie=self.a)
        self.assertNotIn(jeton, defi.empreinte)  # seul un HMAC est stocké
        self.assertEqual(len(defi.empreinte), 64)
        autre = client_beauty()
        r = autre.get(f"/affilies/reinitialiser/{jeton}/")  # M-2 : le jeton est rangé en session, l'URL est nettoyée
        self.assertEqual((r.status_code, r["Location"]), (302, "/affilies/reinitialiser/saisie/"))
        chemin = "/affilies/reinitialiser/saisie/"
        self.assertNotIn(jeton, chemin)
        self.assertEqual(autre.get(chemin).status_code, 200)
        r = autre.post(chemin, {"nouveau": NOUVEAU, "confirmation": "different-1234567"})
        self.assertEqual(r.status_code, 400)  # confirmation différente : rien n'est consommé
        r = autre.post(chemin, {"nouveau": NOUVEAU, "confirmation": NOUVEAU})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(autre.get(chemin).status_code, 400)  # usage unique
        self.assertEqual(nav.get("/affilies/espace/").status_code, 302)  # ancienne session révoquée
        self.a.refresh_from_db()
        self.assertTrue(self.a.verifier_mot_de_passe(NOUVEAU))
        self.assertIn("modifié", canaux.derniers(self.a.email, "email")[-1]["objet"])  # notification

    def test_reponse_uniforme_et_aucun_envoi_pour_adresse_inconnue(self):
        r1 = client_beauty().post("/affilies/mot-de-passe-oublie/", {"email": self.a.email})
        r2 = client_beauty().post("/affilies/mot-de-passe-oublie/", {"email": "inconnue@example.com"})
        self.assertEqual((r1.status_code, r1["Location"]), (r2.status_code, r2["Location"]))
        self.assertEqual(canaux.derniers("inconnue@example.com"), [])

    def test_lien_expire_et_nouveau_lien_invalide_l_ancien(self):
        recuperation.demander_reinitialisation(self.a.email, "r1", lambda c: "http://beauty.localhost" + c)
        premier = lien_recu(self.a.email).rstrip("/").rsplit("/", 1)[-1]
        recuperation.demander_reinitialisation(self.a.email, "r1", lambda c: "http://beauty.localhost" + c)
        with self.assertRaises(recuperation.DefiRefuse):
            recuperation.reinitialiser(premier, NOUVEAU)
        second = lien_recu(self.a.email).rstrip("/").rsplit("/", 1)[-1]
        DefiAffilie.objects.filter(utilise_le__isnull=True, invalide_le__isnull=True).update(
            expire_le=timezone.now() - timedelta(seconds=1)
        )
        with self.assertRaises(recuperation.DefiRefuse):
            recuperation.reinitialiser(second, NOUVEAU)

    def test_limite_de_demandes_par_adresse(self):
        for _i in range(5):
            recuperation.demander_reinitialisation(self.a.email, "r2", lambda c: c)
        self.assertEqual(len(canaux.derniers(self.a.email, "email")), recuperation.ENVOIS_PAR_HEURE)

    @override_settings(NEVARYS_AFFILIE_CANAL="aucun")
    def test_production_aucun_canal_rien_n_est_envoye(self):
        recuperation.demander_reinitialisation(self.a.email, "r3", lambda c: c)
        self.assertEqual(canaux.derniers(self.a.email), [])

    def test_verification_email_par_bouton_et_telephone_par_code_borne(self):
        self.assertTrue(recuperation.envoyer_verification_email(self.a, lambda c: "http://beauty.localhost" + c))
        jeton = lien_recu(self.a.email).rstrip("/").rsplit("/", 1)[-1]
        nav = client_beauty()
        r = nav.get(f"/affilies/verifier-email/{jeton}/")
        self.assertEqual((r.status_code, r["Location"]), (302, "/affilies/verifier-email/saisie/"))
        self.assertEqual(nav.get("/affilies/verifier-email/saisie/").status_code, 200)
        self.a.refresh_from_db()
        self.assertIsNone(self.a.email_verifie_le)  # un simple aperçu du lien ne confirme rien
        nav.post("/affilies/verifier-email/saisie/")
        self.a.refresh_from_db()
        self.assertIsNotNone(self.a.email_verifie_le)
        recuperation.envoyer_code_telephone(self.a)
        code = re.search(r"\b(\d{8})\b", canaux.derniers(self.a.telephone, "sms")[-1]["corps"]).group(1)
        faux = f"{(int(code) + 1) % 10**8:08d}"
        for _i in range(4):
            with self.assertRaises(recuperation.DefiRefuse):
                recuperation.confirmer_code_telephone(self.a, faux)
        self.assertEqual(DefiAffilie.objects.get(usage="verif_tel").essais, 4)  # les échecs sont bien comptés
        recuperation.confirmer_code_telephone(self.a, code)
        self.a.refresh_from_db()
        self.assertIsNotNone(self.a.telephone_verifie_le)

    def test_cinq_essais_au_plus_meme_avec_le_bon_code(self):
        recuperation.envoyer_code_telephone(self.a)
        code = re.search(r"\b(\d{8})\b", canaux.derniers(self.a.telephone, "sms")[-1]["corps"]).group(1)
        for _i in range(5):
            with self.assertRaises(recuperation.DefiRefuse):
                recuperation.confirmer_code_telephone(self.a, "00000000" if code != "00000000" else "11111111")
        with self.assertRaises(recuperation.DefiRefuse) as e:
            recuperation.confirmer_code_telephone(self.a, code)
        self.assertEqual(e.exception.code, "invalide")

    def test_journal_sans_secret_ni_coordonnees(self):
        from operations.models import AuditEvent

        recuperation.demander_reinitialisation(self.a.email, "r4", lambda c: c)
        for e in AuditEvent.objects.filter(action="affiliation"):
            texte = str(e.details) + e.acteur_libelle
            self.assertNotIn(self.a.email, texte)
            self.assertNotIn(self.a.telephone, texte)


class FenetreEtSessions(TestCase):
    def setUp(self):
        self.direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        ouvrir()
        self.a = actif(self.direction)

    @override_settings(SESSION_COOKIE_AGE=10 * 3600)
    def test_fenetre_effective_bornee_par_la_session_et_affichee(self):
        self.assertEqual(attribution.fenetre_effective_secondes(), 10 * 3600)
        self.assertIn("10 heure", attribution.fenetre_effective_libelle())
        nav = client_beauty()
        nav.get(f"/?aff={lien_de(self.a).code}")
        capture = nav.session[attribution.CLE_CAPTURE]
        self.assertLessEqual(capture["jusqua"] - capture["recu"], 10 * 3600)
        nav.post("/affilies/connexion/", {"email": self.a.email, "mot_de_passe": MDP})
        self.assertContains(nav.get("/affilies/aide/"), "10 heure")

    def test_verrouillage_par_adresse_ne_bloque_pas_le_titulaire_depuis_un_autre_reseau(self):
        for _i in range(6):
            comptes.authentifier(self.a.email, "mauvais-mot-de-passe", "reseau-attaquant")
        self.assertEqual(comptes.authentifier(self.a.email, MDP, "reseau-attaquant")[1], "bride")
        self.assertEqual(comptes.authentifier(self.a.email, MDP, "reseau-titulaire")[1], "ok")

    @override_settings(NEVARYS_AFFILIE_SESSION_MAX_HEURES=1)
    def test_duree_absolue_de_session(self):
        nav = client_beauty()
        nav.post("/affilies/connexion/", {"email": self.a.email, "mot_de_passe": MDP})
        session = nav.session
        session[comptes.CLE_DEBUT] = int((timezone.now() - timedelta(hours=2)).timestamp())
        session.save()
        self.assertEqual(nav.get("/affilies/espace/").status_code, 302)

    def test_preuve_valide_apres_rotation_de_cle(self):
        from affiliation.models import AttributionVente
        from reservations import securite

        jeton = "jeton-prive-de-test-1234567890"
        ancienne = securite.empreinte("aff-jeton", jeton)
        a = AttributionVente(preuve_hmac=ancienne)
        nouvelle = "nouvelle-cle-hmac-de-test-" + "z" * 30
        with override_settings(NEVARYS_RESA_CLE_HMAC=nouvelle, NEVARYS_RESA_CLES_ANCIENNES=["test-resa-" + "y" * 40]):
            self.assertTrue(attribution.preuve_valide(a, jeton))
            self.assertFalse(attribution.preuve_valide(a, "autre-jeton"))

    def test_purge_des_compteurs_et_defis_echus(self):
        LimiteAffilie.objects.create(cle="x" * 10, compteur=3, debut=timezone.now() - timedelta(days=3))
        LimiteAffilie.objects.create(cle="y" * 10, compteur=1)
        sortie = StringIO()
        call_command("affilies_purger", stdout=sortie)
        self.assertIn("compteurs purgés : 1", sortie.getvalue())
        self.assertTrue(LimiteAffilie.objects.filter(cle="y" * 10).exists())


class LibellesApresRevueUX(TestCase):
    """Revue UX : aucun libellé interne (« LOT 05 ») et un message honnête quand aucun canal n'est configuré."""

    def setUp(self):
        canaux.BOITE_SIMULEE.clear()
        self.direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        ouvrir()
        self.a = actif(self.direction)

    @override_settings(NEVARYS_AFFILIE_CANAL="aucun")
    def test_sans_canal_la_page_dit_que_la_reinitialisation_n_est_pas_ouverte(self):
        page = client_beauty().get("/affilies/mot-de-passe-oublie/")
        self.assertContains(page, "pas encore ouverte")
        self.assertNotContains(page, "LOT 05")
        client_beauty().post("/affilies/mot-de-passe-oublie/", {"email": self.a.email})
        self.assertEqual(canaux.derniers(self.a.email), [])  # rien n'est déposé

    def test_lien_invalide_renvoie_vers_la_page_securite(self):
        page = client_beauty().get("/affilies/verifier-email/" + "x" * 43 + "/", follow=True)
        self.assertEqual(page.status_code, 400)
        self.assertContains(page, "/affilies/securite/", status_code=400)

    def test_messages_de_securite_sans_mention_de_lot(self):
        nav = client_beauty()
        nav.post("/affilies/connexion/", {"email": self.a.email, "mot_de_passe": MDP})
        page = nav.post("/affilies/securite/", {"action": "envoyer_code"}, follow=True)
        self.assertContains(page, "Valable 10 minutes")
        self.assertNotContains(page, "LOT 05")
        self.assertNotContains(nav.get("/affilies/aide/"), "LOT 05")
