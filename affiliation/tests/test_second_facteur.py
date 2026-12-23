"""E02 V02 §4 : second facteur OBLIGATOIRE des affiliés actifs (enrôlement, connexion, opérations financières,
récupération, révocation, sessions, concurrence). Aucune opération réelle : retraits simulés, données fictives."""

import os
import subprocess
import sys
import threading
import time

from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django_otp.oath import TOTP

from accounts.tests.outils import client_beauty, client_workshop, connecter
from affiliation import canaux, comptes, second_facteur
from affiliation.models import CodeSecoursAffilie, SecondFacteurAffilie
from retraits.models import DemandeRetrait
from retraits.tests.outils import preparer

from .outils import MDP, candidat, ouvrir

CONNEXION = "/affilies/connexion/"
CODE = "/affilies/connexion/code/"
ENROLEMENT = "/affilies/securite/double-authentification/"
SECURITE = "/affilies/securite/"
ESPACE = "/affilies/espace/"
RETRAITS = "/affilies/retraits/"


def totp(cle, decalage=0):
    generateur = TOTP(bytes.fromhex(cle), step=30, digits=6, drift=decalage)
    generateur.time = time.time()
    return str(generateur.token()).zfill(6)


def oublier_pas():
    """Autorise un nouveau code dans la même période de 30 s (le test d'anti-rejeu ne l'appelle pas)."""
    SecondFacteurAffilie.objects.update(dernier_pas=0)


def enroler(affilie):
    """Enrôle par le service ; retourne (clé hexadécimale, codes de secours)."""
    cle = second_facteur.preparer(affilie.pk).cle_en_attente
    codes = second_facteur.confirmer(affilie.pk, totp(cle))
    oublier_pas()
    return cle, codes


def connexion(affilie, mot_de_passe=MDP):
    nav = client_beauty()
    reponse = nav.post(CONNEXION, {"email": affilie.email, "mot_de_passe": mot_de_passe})
    return nav, reponse


def connexion_complete(affilie, cle):
    nav, _r = connexion(affilie)
    oublier_pas()
    nav.post(CODE, {"code": totp(cle)})
    oublier_pas()
    return nav


def vieillir(nav):
    """La dernière vérification du second facteur date de plus de 10 minutes."""
    session = nav.session
    session[comptes.CLE_2F] = 1
    session.save()


class Politique(TestCase):
    def test_obligatoire_par_defaut(self):
        from nevarys.settings import base

        self.assertTrue(base.NEVARYS_AFFILIE_MFA_OBLIGATOIRE)

    def test_la_production_refuse_de_la_desactiver(self):
        env = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "nevarys.settings.production",
            "NEVARYS_ENV": "production",
            "NEVARYS_AFFILIE_MFA_OBLIGATOIRE": "0",
        }
        resultat = subprocess.run(  # noqa: S603
            [sys.executable, "-c", "import django; django.setup()"], env=env, capture_output=True, text=True
        )
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("NEVARYS_AFFILIE_MFA_OBLIGATOIRE", resultat.stderr)


@override_settings(NEVARYS_AFFILIE_MFA_OBLIGATOIRE=True)
class Enrolement(TestCase):
    def setUp(self):
        preparer(self, verifier=False)
        canaux.BOITE_SIMULEE.clear()

    def test_un_actif_sans_second_facteur_ne_voit_que_l_enrolement(self):
        nav, _r = connexion(self.a1)
        for url in (
            ESPACE,
            RETRAITS,
            "/affilies/liens/",
            "/affilies/commissions/",
            "/affilies/statistiques/",
            SECURITE,
        ):
            reponse = nav.get(url)
            self.assertEqual((reponse.status_code, reponse.get("Location")), (302, ENROLEMENT), url)

    def test_un_candidat_n_y_est_pas_contraint(self):
        ouvrir()
        nouveau = candidat(email="cara@example.com", telephone="655 00 00 01", nom="Cara C.")
        nav, _r = connexion(nouveau)
        self.assertEqual(nav.get(ESPACE).status_code, 200)

    def test_enrolement_code_faux_puis_juste_codes_de_secours_et_autres_sessions_fermees(self):
        ancienne, _r = connexion(self.a1)
        nav, _r = connexion(self.a1)
        page = nav.get(ENROLEMENT)
        cle = SecondFacteurAffilie.objects.get(affilie=self.a1).cle_en_attente
        self.assertContains(page, second_facteur.secret_lisible(cle))
        self.assertEqual(page["Cache-Control"].count("no-store"), 1)
        self.assertEqual(nav.post(ENROLEMENT, {"code": "000000"}).status_code, 400)
        self.assertIsNone(second_facteur.facteur(self.a1.pk))
        page = nav.post(ENROLEMENT, {"code": totp(cle)})
        self.assertEqual(page.status_code, 200)
        codes = page.context["codes"]
        self.assertEqual(len(codes), 10)
        self.assertEqual(CodeSecoursAffilie.objects.filter(affilie=self.a1).count(), 10)
        self.assertFalse(CodeSecoursAffilie.objects.filter(empreinte__in=codes).exists())  # jamais en clair
        self.assertEqual(nav.get(ESPACE).status_code, 200)
        self.assertEqual(ancienne.get(ESPACE).get("Location"), CONNEXION)
        self.assertTrue(canaux.derniers(self.a1.email, "email"))

    def test_le_mot_de_passe_seul_n_ouvre_plus_de_session(self):
        cle, _codes = enroler(self.a1)
        nav, reponse = connexion(self.a1)
        self.assertEqual((reponse.status_code, reponse["Location"]), (302, CODE))
        self.assertNotIn(comptes.CLE_SESSION, nav.session)
        self.assertEqual(nav.get(ESPACE)["Location"], CONNEXION)
        self.assertEqual(nav.post(CODE, {"code": "000000"}).status_code, 400)
        self.assertEqual(nav.post(CODE, {"code": totp(cle)})["Location"], ESPACE)
        self.assertEqual(nav.get(ESPACE).status_code, 200)

    def test_un_code_n_est_accepte_qu_une_fois(self):
        cle, _codes = enroler(self.a1)
        code = totp(cle)
        premier, _r = connexion(self.a1)
        self.assertEqual(premier.post(CODE, {"code": code}).status_code, 302)
        second, _r = connexion(self.a1)
        self.assertEqual(second.post(CODE, {"code": code}).status_code, 400)

    def test_essais_bornes_meme_avec_le_bon_code_ensuite(self):
        cle, _codes = enroler(self.a1)
        nav, _r = connexion(self.a1)
        for _i in range(5):
            self.assertEqual(nav.post(CODE, {"code": "000000"}).status_code, 400)
        self.assertEqual(nav.post(CODE, {"code": totp(cle)}).status_code, 429)
        self.assertNotIn(comptes.CLE_SESSION, nav.session)

    def test_etape_intermediaire_expire_et_suit_le_mot_de_passe(self):
        cle, _codes = enroler(self.a1)
        nav, _r = connexion(self.a1)
        session = nav.session
        session[comptes.CLE_ATTENTE] = {**session[comptes.CLE_ATTENTE], "t": 1}
        session.save()
        self.assertEqual(nav.post(CODE, {"code": totp(cle)})["Location"], CONNEXION)
        nav, _r = connexion(self.a1)
        comptes.changer_mot_de_passe(self.a1.pk, "Nouveau-Violet-2026-xyz!")
        self.assertEqual(nav.post(CODE, {"code": totp(cle)})["Location"], CONNEXION)

    def test_la_reinitialisation_du_mot_de_passe_ne_contourne_pas_le_second_facteur(self):
        enroler(self.a1)
        comptes.changer_mot_de_passe(self.a1.pk, "Nouveau-Violet-2026-xyz!")
        nav, reponse = connexion(self.a1, "Nouveau-Violet-2026-xyz!")
        self.assertEqual(reponse["Location"], CODE)
        self.assertNotIn(comptes.CLE_SESSION, nav.session)


@override_settings(NEVARYS_AFFILIE_MFA_OBLIGATOIRE=True, NEVARYS_RETRAITS_SIMULATION=True)
class OperationsFinancieres(TestCase):
    def setUp(self):
        preparer(self, verifier=False)
        self.cle, self.codes = enroler(self.a1)
        self.nav = connexion_complete(self.a1, self.cle)

    def ajouter(self):
        return self.nav.post(RETRAITS, {"action": "beneficiaire", "operateur": "mtn", "numero": "655000000"})

    def test_changement_de_beneficiaire_exige_un_code_recent(self):
        vieillir(self.nav)
        self.assertEqual(self.ajouter()["Location"], SECURITE)
        self.assertFalse(self.a1.beneficiaires_retrait.exists())
        self.nav.post(SECURITE, {"action": "second_facteur", "code": totp(self.cle)})
        self.ajouter()
        self.assertTrue(self.a1.beneficiaires_retrait.exists())

    def test_validation_demande_et_annulation_de_retrait_exigent_un_code_recent(self):
        from retraits.tests.outils import beneficiaire_verifie

        beneficiaire_verifie(self.a1)
        vieillir(self.nav)
        for donnees in (
            {"action": "code", "code": "00000000"},
            {"action": "demander", "montant": "10000", "cle": "k1", "confirme": "oui"},
            {"action": "annuler", "demande": "1"},
        ):
            self.assertEqual(self.nav.post(RETRAITS, donnees)["Location"], SECURITE, donnees["action"])
        self.assertEqual(DemandeRetrait.objects.count(), 0)
        self.nav.post(SECURITE, {"action": "second_facteur", "code": totp(self.cle)})
        self.nav.post(RETRAITS, {"action": "demander", "montant": "10000", "cle": "k1", "confirme": "oui"})
        self.assertEqual(DemandeRetrait.objects.count(), 1)

    def test_code_de_secours_usage_unique_sans_operation_financiere(self):
        nav, _r = connexion(self.a1)
        self.assertEqual(nav.post(CODE, {"code": self.codes[0]})["Location"], ESPACE)
        self.assertEqual(nav.get(ESPACE).status_code, 200)
        reponse = nav.post(RETRAITS, {"action": "beneficiaire", "operateur": "mtn", "numero": "655000000"})
        self.assertEqual(reponse["Location"], SECURITE)
        self.assertFalse(self.a1.beneficiaires_retrait.exists())
        autre, _r = connexion(self.a1)
        self.assertEqual(autre.post(CODE, {"code": self.codes[0]}).status_code, 400)

    def test_remplacer_l_application_exige_un_code_ou_une_session_de_secours(self):
        vieillir(self.nav)
        self.assertEqual(self.nav.get(ENROLEMENT)["Location"], SECURITE)
        nav, _r = connexion(self.a1)
        nav.post(CODE, {"code": self.codes[1]})
        self.assertEqual(nav.get(ENROLEMENT).status_code, 200)
        nouvelle = SecondFacteurAffilie.objects.get(affilie=self.a1).cle_en_attente
        self.assertNotEqual(nouvelle, self.cle)
        self.assertEqual(nav.post(ENROLEMENT, {"code": totp(nouvelle)}).status_code, 200)
        self.assertEqual(second_facteur.facteur(self.a1.pk).cle, nouvelle)
        self.assertEqual(self.nav.get(ESPACE)["Location"], CONNEXION)  # autre session fermée
        self.assertFalse(CodeSecoursAffilie.objects.filter(affilie=self.a1, utilise_le__isnull=False).exists())

    def test_changer_le_mot_de_passe_exige_un_code_recent(self):
        vieillir(self.nav)
        donnees = {"action": "mot_de_passe", "actuel": MDP, "nouveau": "Nouveau-Violet-2026-xyz!"}
        self.nav.post(SECURITE, donnees)
        self.a1.refresh_from_db()
        self.assertTrue(self.a1.verifier_mot_de_passe(MDP))


@override_settings(NEVARYS_AFFILIE_MFA_OBLIGATOIRE=True)
class Revocation(TestCase):
    def setUp(self):
        preparer(self, verifier=False)
        self.cle, _codes = enroler(self.a1)
        self.nav = connexion_complete(self.a1, self.cle)
        self.url = f"/affilies/liste/{self.a1.code_public}/"

    def workshop(self, compte):
        nav = client_workshop()
        connecter(nav, compte)
        return nav

    def test_reinitialisation_par_l_equipe_permission_motif_sessions(self):
        donnees = {"action": "reinitialiser_2f", "confirme": "oui", "motif": "Téléphone perdu, identité vérifiée"}
        self.assertEqual(self.workshop(self.e["ventes"]).post(self.url, donnees).status_code, 403)
        self.assertIsNotNone(second_facteur.facteur(self.a1.pk))
        direction = self.workshop(self.e["direction"])
        direction.post(self.url, {**donnees, "motif": "court"})
        direction.post(self.url, {**donnees, "confirme": ""})
        self.assertIsNotNone(second_facteur.facteur(self.a1.pk))
        canaux.BOITE_SIMULEE.clear()
        direction.post(self.url, donnees)
        self.assertIsNone(second_facteur.facteur(self.a1.pk))
        self.assertFalse(CodeSecoursAffilie.objects.filter(affilie=self.a1).exists())
        self.assertEqual(self.nav.get(ESPACE)["Location"], CONNEXION)
        self.assertTrue(canaux.derniers(self.a1.email, "email"))

    def test_suspension_ferme_la_session(self):
        from affiliation import cycle

        cycle.decider(self.a1.pk, acteur=self.e["direction"], action="suspendre", motif="Motif de test suffisant")
        self.assertEqual(self.nav.get(ESPACE)["Location"], CONNEXION)


@override_settings(NEVARYS_AFFILIE_MFA_OBLIGATOIRE=True)
class Concurrence(TransactionTestCase):
    def test_le_meme_code_presente_en_parallele_n_est_accepte_qu_une_fois(self):
        from affiliation.models import Affilie

        affilie = Affilie(email="par@example.com", nom_affiche="Par A.", telephone="+237655000099")
        affilie.definir_mot_de_passe(MDP)
        affilie.save()
        cle = second_facteur.preparer(affilie.pk).cle_en_attente
        second_facteur.confirmer(affilie.pk, totp(cle))
        oublier_pas()
        code, resultats, depart = totp(cle), [], threading.Barrier(4)

        def essayer():
            try:
                depart.wait(timeout=10)
                resultats.append(second_facteur.verifier(affilie.pk, code))
            finally:
                connection.close()

        fils = [threading.Thread(target=essayer) for _i in range(4)]
        for f in fils:
            f.start()
        for f in fils:
            f.join(timeout=20)
        self.assertEqual(sorted(resultats, key=str), [None, None, None, "totp"])
