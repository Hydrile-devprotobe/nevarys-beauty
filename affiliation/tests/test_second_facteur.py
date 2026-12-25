"""E02 V02 §4 : second facteur OBLIGATOIRE des affiliés actifs (enrôlement, connexion, opérations financières,
récupération, révocation, sessions, concurrence). Aucune opération réelle : retraits simulés, données fictives."""

import os
import re
import subprocess
import sys
import threading
import time
from datetime import timedelta
from unittest import mock

from django.conf import settings
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from django_otp.oath import TOTP

from accounts import personnes
from accounts.models import PersonneEquipe
from accounts.roles import DIRECTION
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from affiliation import canaux, comptes, second_facteur
from affiliation.models import Affilie, CodeSecoursAffilie, SecondFacteurAffilie
from operations.models import AuditEvent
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

    MOTIF = "Téléphone perdu, identité vérifiée"

    def demander(self, compte="direction", affilie=None):
        affilie = affilie or self.a1
        return second_facteur.demander_reinitialisation(affilie.pk, acteur=self.e[compte], motif=self.MOTIF)

    def decider(self, demande, compte="direction2", accepter=True, affilie=None):
        affilie = affilie or self.a1
        second_facteur.decider_reinitialisation(affilie.pk, demande.pk, acteur=self.e[compte], accepter=accepter)

    def refus(self, fonction, *args, **kwargs):
        with self.assertRaises(second_facteur.SecondFacteurRefuse) as contexte:
            fonction(*args, **kwargs)
        return contexte.exception.code

    def intact(self):
        self.assertIsNotNone(second_facteur.facteur(self.a1.pk))
        self.assertTrue(CodeSecoursAffilie.objects.filter(affilie=self.a1).exists())

    def test_une_seule_personne_ne_suffit_pas(self):
        demande = self.demander()
        self.intact()
        self.assertEqual(self.nav.get(ESPACE).status_code, 200)
        self.assertEqual(self.refus(self.decider, demande, "direction"), "separation")
        self.intact()

    def rattacher(self, *comptes_equipe):
        personne = PersonneEquipe.objects.create(libelle=f"Fictive {comptes_equipe[0]}", cree_par=self.e["direction"])
        for compte in comptes_equipe:
            personnes.amorcer_lien(self.e[compte], personne, motif="rattachement fictif de recette")

    def test_deux_comptes_d_une_meme_personne_ne_font_pas_deux_personnes(self):
        self.rattacher("direction", "direction2")
        demande = self.demander()
        self.assertEqual(self.refus(self.decider, demande, "direction2"), "separation")
        self.intact()

    @override_settings(NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE=True)
    def test_en_mode_strict_un_compte_non_rattache_ne_demande_ni_n_approuve(self):
        self.assertEqual(self.refus(self.demander), "identite")
        self.rattacher("direction")
        demande = self.demander()
        self.assertEqual(self.refus(self.decider, demande), "identite")
        self.intact()
        self.rattacher("direction2")
        self.decider(demande)
        self.assertIsNone(second_facteur.facteur(self.a1.pk))

    def test_une_deuxieme_personne_execute_ferme_les_sessions_et_ne_se_rejoue_pas(self):
        demande = self.demander()
        canaux.BOITE_SIMULEE.clear()
        self.decider(demande)
        self.assertIsNone(second_facteur.facteur(self.a1.pk))
        self.assertFalse(CodeSecoursAffilie.objects.filter(affilie=self.a1).exists())
        self.assertEqual(self.nav.get(ESPACE)["Location"], CONNEXION)
        self.assertTrue(canaux.derniers(self.a1.email, "email"))
        trace = AuditEvent.objects.get(details__operation="second_facteur_reinitialise")
        self.assertEqual((trace.acteur, trace.details["demande"]), (self.e["direction2"], demande.pk))
        self.assertEqual(trace.details["demandeur"], self.e["direction"].pk)
        self.assertNotIn(self.cle, str(list(AuditEvent.objects.values_list("details", flat=True))))
        self.assertEqual(self.refus(self.decider, demande), "perimee")

    def test_permission_motif_et_une_seule_demande_a_la_fois(self):
        self.assertEqual(self.refus(self.demander, "ventes"), "permission")
        direction = self.e["direction"]
        demander = second_facteur.demander_reinitialisation
        self.assertEqual(self.refus(demander, self.a1.pk, acteur=direction, motif="court"), "motif")
        demande = self.demander()
        self.assertEqual(self.refus(self.demander, "direction2"), "deja_demandee")
        self.assertEqual(self.refus(self.decider, demande, "ventes"), "permission")
        self.intact()

    def test_annulation_et_refus_rendent_la_demande_inutilisable(self):
        for compte, operation in (("direction", "annulee"), ("direction2", "refusee")):
            with self.subTest(operation=operation):
                demande = self.demander()
                self.decider(demande, compte, accepter=False)
                trace = AuditEvent.objects.filter(details__demande=demande.pk).get()
                self.assertEqual(trace.details["operation"], f"second_facteur_reinit_{operation}")
                self.assertEqual(self.refus(self.decider, demande), "perimee")
                self.intact()

    def test_une_demande_expire(self):
        demande = self.demander()
        plus_tard = timezone.now() + timedelta(hours=25)
        with mock.patch("affiliation.second_facteur.timezone.now", return_value=plus_tard):
            self.assertIsNone(second_facteur.demande_en_attente(self.a1))
            self.assertEqual(self.refus(self.decider, demande), "perimee")
        self.intact()

    def test_un_demandeur_retire_ne_peut_plus_etre_suivi(self):
        demande = self.demander()
        self.e["direction"].is_active = False
        self.e["direction"].save(update_fields=["is_active"])
        self.assertEqual(self.refus(self.decider, demande), "demandeur_retire")
        self.intact()

    def test_la_demande_ne_vaut_que_pour_cet_affilie_et_cet_appareil(self):
        demande = self.demander()
        self.assertEqual(self.refus(self.decider, demande, affilie=self.a2), "perimee")
        SecondFacteurAffilie.objects.filter(affilie=self.a1).delete()
        cle, _codes = enroler(self.a1)
        self.assertEqual(self.refus(self.decider, demande), "perimee")
        self.assertEqual(second_facteur.facteur(self.a1.pk).cle, cle)

    def test_ecran_de_l_equipe(self):
        demande_2f = {"action": "demander_reinit_2f", "confirme": "oui", "motif": self.MOTIF}
        self.assertEqual(self.workshop(self.e["ventes"]).post(self.url, demande_2f).status_code, 403)
        direction, direction2 = self.workshop(self.e["direction"]), self.workshop(self.e["direction2"])
        direction.post(self.url, {**demande_2f, "confirme": ""})
        self.assertIsNone(second_facteur.demande_en_attente(self.a1))
        direction.post(self.url, demande_2f)
        demande = second_facteur.demande_en_attente(self.a1)
        self.assertNotContains(direction.get(self.url), 'value="approuver_reinit_2f"')
        self.assertContains(direction2.get(self.url), 'value="approuver_reinit_2f"')
        approbation = {"action": "approuver_reinit_2f", "confirme": "oui", "demande": demande.pk}
        direction.post(self.url, approbation)
        self.intact()
        direction2.post(self.url, {**approbation, "demande": "abc"})
        self.intact()
        direction2.post(self.url, approbation)
        self.assertIsNone(second_facteur.facteur(self.a1.pk))

    def test_suspension_ferme_la_session(self):
        from affiliation import cycle

        cycle.decider(self.a1.pk, acteur=self.e["direction"], action="suspendre", motif="Motif de test suffisant")
        self.assertEqual(self.nav.get(ESPACE)["Location"], CONNEXION)


@override_settings(NEVARYS_AFFILIE_MFA_OBLIGATOIRE=True)
class Concurrence(TransactionTestCase):
    def test_le_meme_code_presente_en_parallele_n_est_accepte_qu_une_fois(self):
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


@override_settings(NEVARYS_AFFILIE_MFA_OBLIGATOIRE=True)
class ReinitialisationConcurrente(TransactionTestCase):
    def test_deux_approbations_simultanees_n_executent_qu_une_fois(self):
        affilie = Affilie(email="double@example.com", nom_affiche="Double A.", telephone="+237655000098")
        affilie.definir_mot_de_passe(MDP)
        affilie.save()
        enroler(affilie)
        direction = [creer_compte(email=f"d{i}@nevarys.test", role=DIRECTION) for i in range(3)]
        motif = "Téléphone perdu, identité vérifiée"
        demande = second_facteur.demander_reinitialisation(affilie.pk, acteur=direction[0], motif=motif)
        affilie.refresh_from_db()
        avant = affilie.version_session
        resultats, depart = [], threading.Barrier(2)

        def approuver(acteur):
            try:
                depart.wait(timeout=10)
                second_facteur.decider_reinitialisation(affilie.pk, demande.pk, acteur=acteur, accepter=True)
                resultats.append("faite")
            except second_facteur.SecondFacteurRefuse as refus:
                resultats.append(refus.code)
            finally:
                connection.close()

        fils = [threading.Thread(target=approuver, args=(a,)) for a in direction[1:]]
        for f in fils:
            f.start()
        for f in fils:
            f.join(timeout=30)
        self.assertEqual(sorted(resultats), ["faite", "perimee"])
        self.assertEqual(AuditEvent.objects.filter(details__operation="second_facteur_reinitialise").count(), 1)
        affilie.refresh_from_db()
        self.assertEqual(affilie.version_session, avant + 1)


RENFORCE = {"NEVARYS_AFFILIE_ENROLEMENT_RENFORCE": True, "NEVARYS_AFFILIE_CANAL": "simule"}


@override_settings(NEVARYS_AFFILIE_MFA_OBLIGATOIRE=True, **RENFORCE)
class EnrolementRenforce(TestCase):
    """Préparé, INACTIF par défaut : le mot de passe seul ne suffit plus pour la PREMIÈRE association."""

    def setUp(self):
        preparer(self, verifier=False)
        canaux.BOITE_SIMULEE.clear()
        self.nav, _r = connexion(self.a1)

    def envoyer(self):
        return self.nav.post(ENROLEMENT, {"action": "envoyer_code"})

    def saisir(self, code):
        return self.nav.post(ENROLEMENT, {"action": "verifier_code", "code_courriel": code})

    def code_recu(self):
        return re.search(r"\b\d{6}\b", canaux.derniers(self.a1.email, "email")[-1]["corps"]).group()

    def ferme(self):
        self.assertNotContains(self.nav.get(ENROLEMENT), 'class="qr-mfa"')
        self.assertIsNone(second_facteur.facteur(self.a1.pk))

    def test_inactif_par_defaut(self):
        from nevarys.settings import base

        self.assertFalse(base.NEVARYS_AFFILIE_ENROLEMENT_RENFORCE)

    def test_la_production_le_refuse_sans_canal_reel(self):
        env = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "nevarys.settings.production",
            "NEVARYS_ENV": "production",
            "NEVARYS_AFFILIE_ENROLEMENT_RENFORCE": "1",
        }
        resultat = subprocess.run(  # noqa: S603
            [sys.executable, "-c", "import django; django.setup()"], env=env, capture_output=True, text=True
        )
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("NEVARYS_AFFILIE_ENROLEMENT_RENFORCE", resultat.stderr)

    def test_le_mot_de_passe_seul_ne_montre_ni_n_associe_la_cle(self):
        self.ferme()
        cle = second_facteur.preparer(self.a1.pk).cle_en_attente
        self.nav.post(ENROLEMENT, {"code": totp(cle)})
        self.ferme()

    def test_le_code_recu_ouvre_l_association(self):
        self.envoyer()
        self.saisir(self.code_recu())
        self.assertContains(self.nav.get(ENROLEMENT), 'class="qr-mfa"')
        cle = SecondFacteurAffilie.objects.get(affilie=self.a1).cle_en_attente
        self.nav.post(ENROLEMENT, {"code": totp(cle)})
        self.assertIsNotNone(second_facteur.facteur(self.a1.pk))
        self.assertNotIn(comptes.CLE_ENROLEMENT, self.nav.session)

    def test_essais_bornes(self):
        self.envoyer()
        bon = self.code_recu()
        faux = "000000" if bon != "000000" else "111111"
        for _i in range(settings.NEVARYS_AFFILIE_ECHECS_MAX):
            self.assertEqual(self.saisir(faux).status_code, 400)
        self.assertEqual(self.saisir(bon).status_code, 429)
        self.ferme()

    def test_code_expire(self):
        with mock.patch.object(second_facteur, "VALIDITE_CODE_COURRIEL_S", -1):
            self.envoyer()
        self.assertEqual(self.saisir(self.code_recu()).status_code, 400)
        self.ferme()

    def test_sans_canal_le_parcours_reste_ferme(self):
        with override_settings(NEVARYS_AFFILIE_CANAL="aucun"):
            self.assertEqual(self.envoyer().status_code, 503)
        self.assertNotIn(comptes.CLE_ENROLEMENT, self.nav.session)
        self.ferme()
