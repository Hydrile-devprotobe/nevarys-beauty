"""E02-A A02 — limiteur des compteurs : empreinte HMAC, limite exacte, fenêtre, rotation, transition héritée,
cardinalité, indisponibilité et concurrence réelle sur PostgreSQL (transactions indépendantes)."""

import hashlib
import hmac
import threading
import time
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.db import DatabaseError, connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from customers import services as s
from customers.models import LimiteClient

FENETRE = timedelta(minutes=10)
CLE_A = "a" * 32
CLE_B = "b" * 32


class EmpreinteTests(TestCase):
    def test_empreinte_hmac_de_64_caracteres_distincte_du_sha256_nu(self):
        courante = s._cles_de_lecture("p", "1.2.3.4")[0]
        self.assertEqual(len(courante), 64)
        self.assertNotEqual(courante, hashlib.sha256(b"p:1.2.3.4").hexdigest()[:40])

    def test_la_cle_dediee_modifie_l_empreinte(self):
        with override_settings(NEVARYS_CLE_LIMITES=CLE_A):
            a = s._cles_de_lecture("p", "v")[0]
        with override_settings(NEVARYS_CLE_LIMITES=CLE_B):
            b = s._cles_de_lecture("p", "v")[0]
        self.assertNotEqual(a, b)

    def test_repli_dans_un_contexte_distinct_de_l_usage_otp(self):
        with override_settings(NEVARYS_CLE_LIMITES=""):
            repli = s._cles_de_lecture("p", "v")[0]
        usage_otp = hmac.new(settings.SECRET_KEY.encode(), b"p:v", hashlib.sha256).hexdigest()[:64]
        self.assertNotEqual(repli, usage_otp)

    def test_portee_et_valeur_sont_separees(self):
        self.assertNotEqual(s._cles_de_lecture("ab", "c")[0], s._cles_de_lecture("a", "bc")[0])


class LimiteExacteTests(TestCase):
    def test_plafond_exact_et_refus_sans_ecriture(self):
        for _ in range(3):
            self.assertTrue(s.consommer("t", "x", 3, FENETRE).autorise)
        refus = s.consommer("t", "x", 3, FENETRE)
        self.assertFalse(refus.autorise)
        self.assertGreater(refus.reessai_s, 0)
        self.assertLessEqual(refus.reessai_s, int(FENETRE.total_seconds()))
        ligne = LimiteClient.objects.get(cle=s._cles_de_lecture("t", "x")[0])
        self.assertEqual(ligne.compteur, 3, "un refus ne doit rien écrire")

    def test_fenetre_reouverte_apres_echeance(self):
        s.consommer("t", "y", 1, FENETRE)
        self.assertFalse(s.consommer("t", "y", 1, FENETRE).autorise)
        plus_tard = timezone.now() + FENETRE + timedelta(seconds=1)
        with patch("django.utils.timezone.now", return_value=plus_tard):
            d = s.consommer("t", "y", 1, FENETRE)
        self.assertTrue(d.autorise)
        self.assertEqual(d.compteur, 1)

    def test_compatibilite_limite_atteinte_compter_reinitialiser(self):
        s.compter("c", "v", FENETRE)
        s.compter("c", "v", FENETRE)
        self.assertTrue(s.limite_atteinte("c", "v", 2, FENETRE))
        s.reinitialiser_limite("c", "v")
        self.assertFalse(s.limite_atteinte("c", "v", 2, FENETRE))

    def test_reinitialiser_supprime_les_cles_precedentes_et_heritees(self):
        with override_settings(NEVARYS_CLE_LIMITES=CLE_A):
            s.compter("r", "v", FENETRE)
        with override_settings(NEVARYS_CLE_LIMITES=CLE_B, NEVARYS_CLE_LIMITES_PRECEDENTE=CLE_A):
            s.compter("r", "v", FENETRE)
            s.reinitialiser_limite("r", "v")
        self.assertFalse(LimiteClient.objects.filter(cle__in=s._cles_de_lecture("r", "v")).exists())


class RotationTests(TestCase):
    def test_rotation_lit_l_ancienne_cle_sans_reinitialisation(self):
        with override_settings(NEVARYS_CLE_LIMITES=CLE_A):
            for _ in range(3):
                s.consommer("rot", "v", 3, FENETRE)
        with override_settings(NEVARYS_CLE_LIMITES=CLE_B, NEVARYS_CLE_LIMITES_PRECEDENTE=CLE_A):
            self.assertFalse(s.consommer("rot", "v", 3, FENETRE).autorise, "aucune réinitialisation exploitable")

    def test_sans_cle_precedente_le_compteur_repart_d_ou_la_procedure(self):
        # Risque documenté (R-96) : une rotation sans NEVARYS_CLE_LIMITES_PRECEDENTE réinitialise les compteurs.
        with override_settings(NEVARYS_CLE_LIMITES=CLE_A):
            for _ in range(3):
                s.consommer("rot2", "v", 3, FENETRE)
        with override_settings(NEVARYS_CLE_LIMITES=CLE_B):
            self.assertTrue(s.consommer("rot2", "v", 3, FENETRE).autorise)

    def test_apres_la_fenetre_la_cle_precedente_n_a_plus_d_effet(self):
        with override_settings(NEVARYS_CLE_LIMITES=CLE_A):
            for _ in range(3):
                s.consommer("rot3", "v", 3, FENETRE)
        plus_tard = timezone.now() + FENETRE + timedelta(seconds=1)
        with (
            override_settings(NEVARYS_CLE_LIMITES=CLE_B, NEVARYS_CLE_LIMITES_PRECEDENTE=CLE_A),
            patch("django.utils.timezone.now", return_value=plus_tard),
        ):
            self.assertTrue(s.consommer("rot3", "v", 3, FENETRE).autorise)


class HeritageTests(TestCase):
    def _ligne_heritee(self, cle_portee, valeur, compteur):
        cle = hashlib.sha256(f"{cle_portee}:{valeur}".encode()).hexdigest()[:40]
        LimiteClient.objects.create(cle=cle, compteur=compteur, debut=timezone.now())

    def test_compteur_herite_lu_jusqu_a_son_echeance(self):
        self._ligne_heritee("h", "v", 3)
        jusqu = (timezone.now() + timedelta(hours=1)).isoformat()
        with override_settings(NEVARYS_LIMITES_HERITAGE_JUSQU=jusqu):
            self.assertFalse(s.consommer("h", "v", 3, FENETRE).autorise)
        heritee = hashlib.sha256(b"h:v").hexdigest()[:40]
        self.assertEqual(LimiteClient.objects.get(cle=heritee).compteur, 3, "lecture seule : rien n'est modifié")

    def test_compteur_herite_ignore_apres_echeance(self):
        self._ligne_heritee("h2", "v", 3)
        passe = (timezone.now() - timedelta(minutes=1)).isoformat()
        with override_settings(NEVARYS_LIMITES_HERITAGE_JUSQU=passe):
            self.assertTrue(s.consommer("h2", "v", 3, FENETRE).autorise)

    def test_la_transition_n_ecrit_jamais_dans_l_empreinte_heritee(self):
        self._ligne_heritee("h3", "v", 1)
        jusqu = (timezone.now() + timedelta(hours=1)).isoformat()
        with override_settings(NEVARYS_LIMITES_HERITAGE_JUSQU=jusqu):
            s.consommer("h3", "v", 9, FENETRE)
        heritee = hashlib.sha256(b"h3:v").hexdigest()[:40]
        self.assertEqual(LimiteClient.objects.get(cle=heritee).compteur, 1)


class CardinaliteEtIndexTests(TestCase):
    def test_une_ligne_par_identifiant_et_cle_unique(self):
        valeurs = [f"10.0.{i // 256}.{i % 256}" for i in range(300)]
        for valeur in valeurs:
            s.consommer("card", valeur, 5, FENETRE)
        cles = [s._cles_de_lecture("card", valeur)[0] for valeur in valeurs]
        self.assertEqual(len(set(cles)), 300, "empreintes distinctes")
        self.assertEqual(LimiteClient.objects.filter(cle__in=cles).count(), 300)

    def test_cle_unique_indexee(self):
        self.assertTrue(LimiteClient._meta.get_field("cle").unique, "l'index unique sert les recherches ponctuelles")


class IndisponibiliteTests(TestCase):
    def test_erreur_de_base_leve_limite_indisponible(self):
        with patch.object(LimiteClient.objects, "bulk_create", side_effect=DatabaseError("panne simulée")):
            with self.assertRaises(s.LimiteIndisponible):
                s.consommer("panne", "v", 3, FENETRE)

    def test_erreur_de_verrou_leve_limite_indisponible(self):
        with patch.object(LimiteClient.objects, "select_for_update", side_effect=DatabaseError("panne simulée")):
            with self.assertRaises(s.LimiteIndisponible):
                s.consommer("panne2", "v", 3, FENETRE)

    def test_erreur_sur_lecture_de_cle_precedente_leve_limite_indisponible(self):
        with override_settings(NEVARYS_CLE_LIMITES_PRECEDENTE=CLE_A):
            with patch.object(LimiteClient.objects, "filter", side_effect=DatabaseError("panne simulée")):
                with self.assertRaises(s.LimiteIndisponible):
                    s.consommer("panne3", "v", 3, FENETRE)


class ConcurrenceTests(TransactionTestCase):
    """Transactions indépendantes sur PostgreSQL : chaque thread possède sa propre connexion."""

    def test_plafond_exact_sous_concurrence(self):
        maximum, n = 10, 30
        barriere = threading.Barrier(n)
        resultats, erreurs = [], []
        verrou = threading.Lock()

        def tirer():
            try:
                barriere.wait()
                d = s.consommer("conc", "vague", maximum, FENETRE)
                with verrou:
                    resultats.append(d.autorise)
            except Exception as exc:  # noqa: BLE001  (remontée au test)
                with verrou:
                    erreurs.append(repr(exc))
            finally:
                connection.close()

        fils = [threading.Thread(target=tirer) for _ in range(n)]
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        self.assertEqual(erreurs, [])
        self.assertEqual(sum(resultats), maximum, "exactement le plafond doit être accordé")
        self.assertEqual(LimiteClient.objects.get(cle=s._cles_de_lecture("conc", "vague")[0]).compteur, maximum)

    def test_verrou_tenu_produit_une_indisponibilite_bornee(self):
        s.consommer("verrou", "v", 5, FENETRE)  # ligne créée
        cle = s._cles_de_lecture("verrou", "v")[0]
        tenu = threading.Event()
        relache = threading.Event()

        def tenir():
            try:
                with transaction.atomic():
                    LimiteClient.objects.select_for_update().get(cle=cle)
                    tenu.set()
                    relache.wait(timeout=5)
            finally:
                connection.close()

        fil = threading.Thread(target=tenir)
        fil.start()
        tenu.wait(timeout=5)
        try:
            with patch.object(s, "DELAI_VERROU_LIMITES", "200ms"):
                debut = time.monotonic()
                with self.assertRaises(s.LimiteIndisponible):
                    s.consommer("verrou", "v", 5, FENETRE)
                duree = time.monotonic() - debut
        finally:
            relache.set()
            fil.join()
            connection.close()
        self.assertLess(duree, 3.0, "le délai de verrou doit être borné")
