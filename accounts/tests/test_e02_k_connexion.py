"""E02-K K04 : la connexion WORKSHOP et le changement de mot de passe d'équipe respectent le maximum d'essais, même
en parallèle (django-axes contrôle puis compte : les essais d'un même couple compte et adresse sont sérialisés)."""

import threading
import time
from unittest.mock import patch

from axes.utils import reset
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django_otp.oath import TOTP
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts import mfa
from accounts.roles import DIRECTION
from accounts.tests.outils import (
    MOT_DE_PASSE,
    autoriser_reutilisation,
    client_workshop,
    code_totp,
    connecter,
    creer_compte,
)
from customers import services as comptes
from operations.models import AuditEvent

URL = "/comptes/connexion/"


def _ralenti():
    User = get_user_model()
    verifications, original = [], User.check_password

    def verifier(self, brut):
        verifications.append(brut)
        time.sleep(0.2)
        return original(self, brut)

    return verifications, patch.object(User, "check_password", verifier)


def _en_parallele(action, n):
    resultats, erreurs = [], []
    depart = threading.Barrier(n)

    def faire():
        try:
            depart.wait(timeout=20)
            resultats.append(action())
        except Exception as exc:  # noqa: BLE001
            erreurs.append(exc)
        finally:
            connection.close()

    fils = [threading.Thread(target=faire) for _ in range(n)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join(timeout=60)
    return resultats, erreurs


class ConnexionEquipeConcurrenteTests(TransactionTestCase):
    def setUp(self):
        self.user = creer_compte(email="d@example.com", role=DIRECTION)

    def essai(self, mot_de_passe):
        return client_workshop().post(URL, {"username": self.user.email, "password": mot_de_passe}).status_code

    def test_des_essais_paralleles_ne_depassent_jamais_le_maximum(self):
        maximum = settings.AXES_FAILURE_LIMIT
        verifications, ralenti = _ralenti()
        with ralenti:
            resultats, erreurs = _en_parallele(lambda: self.essai("faux"), 20)
        self.assertEqual(erreurs, [])
        self.assertEqual(len(verifications), maximum, "plus de mots de passe vérifiés que le maximum")
        self.assertEqual(sorted(resultats), [200] * (maximum - 1) + [429] * (20 - maximum + 1))
        self.assertEqual(self.essai(MOT_DE_PASSE), 429, "verrouillé même avec le bon mot de passe")
        reset(username=self.user.email)  # la levée d'un verrou par l'exploitation reste celle de django-axes
        self.assertEqual(self.essai(MOT_DE_PASSE), 302)

    def test_une_double_soumission_legitime_reussit_deux_fois(self):
        resultats, erreurs = _en_parallele(lambda: self.essai(MOT_DE_PASSE), 2)
        self.assertEqual((erreurs, sorted(resultats)), ([], [302, 302]))


@override_settings(NEVARYS_MFA_OBLIGATOIRE=True)
class MotDePasseEquipeBorneTests(TestCase):
    def setUp(self):
        self.user = creer_compte(email="d@example.com", role=DIRECTION)
        self.nav = client_workshop()
        connecter(self.nav, self.user)

    def changer(self, actuel, nouveau="Nouveau-Secret-Equipe-2027!"):
        return self.nav.post(
            "/profil/",
            {"action": "mot_de_passe", "old_password": actuel, "new_password1": nouveau, "new_password2": nouveau},
        )

    def test_le_mot_de_passe_actuel_ne_se_devine_pas_sans_limite(self):
        for _ in range(settings.AXES_FAILURE_LIMIT):
            self.assertEqual(self.changer("faux").status_code, 200)
        reponse = self.changer(MOT_DE_PASSE)
        self.assertContains(reponse, "Trop de tentatives", status_code=200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(MOT_DE_PASSE), "le mot de passe a été changé malgré le verrou")

    def test_compteur_indisponible_donne_503_avec_la_page_de_l_equipe(self):
        with patch("customers.services.consommer_lot", side_effect=comptes.LimiteIndisponible()):
            reponse = self.changer(MOT_DE_PASSE)
        self.assertContains(reponse, "Service momentanément indisponible", status_code=503)
        self.assertEqual(reponse["Retry-After"], "30")
        self.assertTemplateUsed(reponse, "comptes/indisponible.html")
        self.assertTemplateNotUsed(reponse, "storefront/limitation.html")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(MOT_DE_PASSE))

    def test_les_changements_reussis_ne_consomment_pas_d_essai(self):
        actuel = MOT_DE_PASSE
        for i in range(settings.AXES_FAILURE_LIMIT + 2):
            nouveau = f"Secret-Equipe-Tournant-{i}!"
            self.assertEqual(self.changer(actuel, nouveau).status_code, 302)
            actuel = nouveau


    """Codes de secours : django-otp ne temporise et ne refuse le rejeu que sur une ligne verrouillée."""
    """Régénération des codes de secours : django-otp temporise et refuse le rejeu seulement sur une ligne verrouillée."""

    def setUp(self):
        self.user = creer_compte(email="d@example.com", role=DIRECTION)
        self.nav = client_workshop()
        connecter(self.nav, self.user)
        self.appareil = TOTPDevice.objects.get(user=self.user, confirmed=True)
        autoriser_reutilisation(self.appareil)

    def rafale(self, jeton, n=12):
        calculs, original = [], TOTP.verify
        ensemble = threading.Barrier(n)

        def lent(totp, *args, **kwargs):
            calculs.append(1)
            # Sans verrou, toutes les requêtes se retrouvent ici ; avec verrou, la première n'attend personne.
            try:
                ensemble.wait(timeout=1)
            except threading.BrokenBarrierError:
                pass
            return original(totp, *args, **kwargs)

        cookies = self.nav.cookies

        def poster():
            nav = client_workshop()
            nav.cookies = cookies
            return nav.post("/comptes/mfa/", {"jeton": jeton}).status_code

        with patch.object(TOTP, "verify", lent):
            resultats, erreurs = _en_parallele(poster, n)
        self.assertEqual(erreurs, [])
        self.assertEqual(resultats, [200] * n)
        return len(calculs)

    def test_des_codes_faux_paralleles_sont_temporises(self):
        faux = f"{(code_totp(self.appareil) + 500000) % 10**6:06d}"
        self.assertEqual(self.rafale(faux), 1, "la temporisation de django-otp a été contournée")

    def test_un_code_valide_n_est_accepte_qu_une_fois(self):
        jeton = f"{code_totp(self.appareil):06d}"
        avant = AuditEvent.objects.filter(action=AuditEvent.Action.CODES_SECOURS_REGENERES).count()
        self.rafale(jeton, n=8)
        apres = AuditEvent.objects.filter(action=AuditEvent.Action.CODES_SECOURS_REGENERES).count()
        self.assertEqual(apres - avant, 1, "le même code a été rejoué")


class CodesDeSecoursConcurrentsTests(TransactionTestCase):
    def test_des_regenerations_simultanees_ne_creent_qu_un_appareil(self):
        user = creer_compte(email="d@example.com", role=DIRECTION)
        original = StaticDevice.save

        def lent(appareil, *args, **kwargs):
            time.sleep(0.2)
            return original(appareil, *args, **kwargs)

        with patch.object(StaticDevice, "save", lent):
            _codes, erreurs = _en_parallele(lambda: mfa.creer_codes_secours(user), 6)
        self.assertEqual(erreurs, [])
        self.assertEqual(StaticDevice.objects.filter(user=user).count(), 1)
        self.assertEqual(mfa.codes_restants(user), settings.NEVARYS_MFA_CODES_SECOURS)
