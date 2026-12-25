"""E02-A A02 V02 — invariants du limiteur : rotation, transition, lots atomiques, fenêtres, verrou, rétention.

Invariants testés (voir customers/services.py, section « Limitation ») :
I1/I2 : une identité est décidée sur la SOMME de ses lignes non échues (courante, précédente, héritée) ;
I3   : un lot refusé n'écrit rien ; I4 : concurrence sans dépassement, y compris pendant une rotation ;
I5   : une ligne échue vaut 0 ; I6 : toutes les fenêtres ≤ FENETRE_MAXIMALE_LIMITES ; I7 : délai de verrou restauré.
"""

import hashlib
import threading
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from customers import services as s
from customers.models import LimiteClient

FENETRE = timedelta(minutes=10)
ANCIENNE = "ancienne-cle-de-rotation-0123456789-abcdef"
NOUVELLE = "nouvelle-cle-de-rotation-0123456789-fedcba"


def _cle(config, portee, valeur):
    with override_settings(NEVARYS_CLE_LIMITES=config, NEVARYS_CLE_LIMITES_PRECEDENTE=""):
        return s._cles_de_lecture(portee, valeur)[0]


def _accepte(portee, valeur, maximum, n):
    return sum(s.consommer(portee, valeur, maximum, FENETRE).autorise for _ in range(n))


class RotationTests(TestCase):
    def test_compteur_de_l_ancienne_cle_compte_dans_la_decision(self):
        with override_settings(NEVARYS_CLE_LIMITES=ANCIENNE):
            _accepte("rot", "a", 10, 7)  # 7 consommés avant rotation
        with override_settings(NEVARYS_CLE_LIMITES=NOUVELLE, NEVARYS_CLE_LIMITES_PRECEDENTE=ANCIENNE):
            self.assertEqual(_accepte("rot", "a", 10, 10), 3, "7 + 3 = plafond : aucun dépassement")
            refus = s.consommer("rot", "a", 10, FENETRE)
            self.assertFalse(refus.autorise)
            self.assertEqual(refus.compteur, 10)

    def test_ligne_precedente_echue_est_ignoree(self):
        with override_settings(NEVARYS_CLE_LIMITES=ANCIENNE):
            s.consommer("rot", "b", 10, FENETRE)
            for _ in range(8):
                s.consommer("rot", "b", 10, FENETRE)
        LimiteClient.objects.filter(cle=_cle(ANCIENNE, "rot", "b")).update(
            compteur=9, debut=timezone.now() - timedelta(minutes=11)
        )
        with override_settings(NEVARYS_CLE_LIMITES=NOUVELLE, NEVARYS_CLE_LIMITES_PRECEDENTE=ANCIENNE):
            self.assertEqual(_accepte("rot", "b", 10, 10), 10, "fenêtre expirée : l'ancien compteur ne compte plus")

    def test_empreinte_historique_sha256_comptee_puis_ignoree_apres_echeance(self):
        # Empreinte de transition : SHA-256 (40 caractères) de « portée:valeur », lue jusqu'à l'échéance seulement.
        for valeur in ("c", "d"):
            LimiteClient.objects.create(
                cle=hashlib.sha256(f"rot:{valeur}".encode()).hexdigest()[:40], compteur=4, debut=timezone.now()
            )
        with override_settings(
            NEVARYS_CLE_LIMITES=NOUVELLE,
            NEVARYS_LIMITES_HERITAGE_JUSQU=(timezone.now() + timedelta(days=1)).isoformat(),
        ):
            self.assertEqual(_accepte("rot", "c", 10, 10), 6, "4 hérités + 6 = plafond")
        with override_settings(
            NEVARYS_CLE_LIMITES=NOUVELLE,
            NEVARYS_LIMITES_HERITAGE_JUSQU=(timezone.now() - timedelta(minutes=1)).isoformat(),
        ):
            self.assertEqual(_accepte("rot", "d", 10, 10), 10, "transition terminée : l'empreinte héritée est ignorée")

    def test_lot_refuse_n_ecrit_aucune_ligne(self):
        LimiteClient.objects.create(cle=s._cles_de_lecture("lot", "bloque")[0], compteur=1, debut=timezone.now())
        lot = [s.Demande("lot", "libre", 10, FENETRE), s.Demande("lot", "bloque", 1, FENETRE)]
        decisions = s.consommer_lot(lot)
        self.assertFalse(decisions[1].autorise)
        cle_libre = s._cles_de_lecture("lot", "libre")[0]
        self.assertFalse(LimiteClient.objects.filter(cle=cle_libre).exists(), "la demande acceptée n'est pas consommée")

    def test_refus_apres_verrou_annule_les_creations(self):
        # Chemin de verrouillage : la lecture préalable accepte, la décision verrouillée refuse -> rollback complet.
        bilan_reel = s._bilan
        appels = []

        def bilan_refuse_au_second_passage(*args):
            appels.append(1)
            reel = bilan_reel(*args)
            if len(appels) == 2:
                return [s.DecisionLimite(False, 99, 5) for _ in reel]
            return reel

        with patch.object(s, "_bilan", side_effect=bilan_refuse_au_second_passage):
            decisions = s.consommer_lot([s.Demande("verrou", "nouveau", 10, FENETRE)])
        self.assertFalse(decisions[0].autorise)
        self.assertFalse(LimiteClient.objects.filter(cle=s._cles_de_lecture("verrou", "nouveau")[0]).exists())

    def test_delai_de_verrou_restaure_pour_la_transaction_metier(self):
        with transaction.atomic():
            avant = s._lire_delai_verrou()
            s.consommer("verrou", "restaure", 5, FENETRE)
            self.assertEqual(s._lire_delai_verrou(), avant, "SET LOCAL ne doit pas survivre au lot (I7)")

    def test_meme_cle_courante_deux_fois_refusee(self):
        with self.assertRaises(ValueError):
            s.consommer_lot([s.Demande("dup", "x", 5, FENETRE), s.Demande("dup", "x", 5, FENETRE)])

    def test_fenetres_utilisees_bornees_par_la_fenetre_maximale(self):
        maximum = s.FENETRE_MAXIMALE_LIMITES.total_seconds()
        for reglage in settings.NEVARYS_DEBIT.values():
            self.assertLessEqual(reglage["fenetre_min"] * 60, maximum)
        self.assertLessEqual(settings.NEVARYS_CLIENT_CONNEXION_FENETRE_MIN * 60, maximum)

    def test_purge_limitee_aux_lignes_inertes_par_lots(self):
        maintenant = timezone.now()
        for i in range(5):
            LimiteClient.objects.create(cle=f"inerte-{i}", compteur=3, debut=maintenant - timedelta(hours=3))
        for i in range(2):
            LimiteClient.objects.create(cle=f"vivante-{i}", compteur=3, debut=maintenant - timedelta(minutes=5))
        self.assertEqual(s.purger_limites(maintenant, taille_lot=2), 5)
        self.assertEqual(LimiteClient.objects.filter(cle__startswith="vivante-").count(), 2)


class ConcurrenceRotationTests(TransactionTestCase):
    def test_rotation_concurrente_sans_depassement(self):
        with override_settings(NEVARYS_CLE_LIMITES=ANCIENNE):
            s.consommer("rotc", "v", 10, FENETRE)
            for _ in range(6):
                s.consommer("rotc", "v", 10, FENETRE)  # 7 avant rotation
        n, barriere = 30, threading.Barrier(30)
        acceptes, verrou, erreurs = [], threading.Lock(), []

        def tirer():
            try:
                barriere.wait()
                d = s.consommer("rotc", "v", 10, FENETRE)
                with verrou:
                    acceptes.append(d.autorise)
            except Exception as exc:  # noqa: BLE001
                with verrou:
                    erreurs.append(repr(exc))
            finally:
                connection.close()

        with override_settings(NEVARYS_CLE_LIMITES=NOUVELLE, NEVARYS_CLE_LIMITES_PRECEDENTE=ANCIENNE):
            fils = [threading.Thread(target=tirer) for _ in range(n)]
            for f in fils:
                f.start()
            for f in fils:
                f.join()
        self.assertEqual(erreurs, [])
        self.assertEqual(sum(acceptes), 3, "exactement le reste du plafond (10 − 7)")

    def test_configuration_divergente_est_un_depassement_documente(self):
        # Procédure interdite : un processus sans NEVARYS_CLE_LIMITES_PRECEDENTE ignore les compteurs de l'ancienne
        # clé. Le test documente la borne du dépassement pour que la procédure d'arrêt complet reste obligatoire.
        with override_settings(NEVARYS_CLE_LIMITES=ANCIENNE):
            for _ in range(7):
                s.consommer("rotd", "v", 10, FENETRE)
        with override_settings(NEVARYS_CLE_LIMITES=NOUVELLE, NEVARYS_CLE_LIMITES_PRECEDENTE=""):
            self.assertEqual(_accepte("rotd", "v", 10, 10), 10, "dépassement possible : 7 + 10 = 17 > 10")
