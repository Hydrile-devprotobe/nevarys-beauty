"""E02-A A02 V03 — barrière de configuration (V03-01), budget exact (V03-02), réservations métier (V03-04).

Les tests de concurrence utilisent de vrais threads (un connecteur PostgreSQL chacun) : ils sont dans une
TransactionTestCase pour que les écritures soient réellement validées entre les processus simulés.
"""

import threading
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from customers import services as s
from customers.models import LimiteClient

FENETRE = timedelta(minutes=10)
CLE_A = "k3J9x!Qm2#vL8zR4tW7yB1nC6pD0fG5hS-aE_uI+oP@qX$jM^recette-v03-a"
CLE_B = "Z7mN2bV9cX4kL1pQ8wE5rT3yU6iO0aS-dF_hJ+gK@lZ$xC^recette-v03-b"
CLE_C = "Q1w2E3r4T5y6U7i8O9p0A!s@D#f$G%h^j&k*l(zX-recette-v03-c-xyz"


def _compteur(cle_logique):
    """Compteur courant (première clé de lecture) d'un couple (portée, valeur)."""
    ligne = LimiteClient.objects.filter(cle=cle_logique).first()
    return None if ligne is None else ligne.compteur


def _identites():
    return LimiteClient.objects.exclude(cle__startswith=s.PREFIXE_CONFIG).count()


@override_settings(NEVARYS_VERIFIER_CONFIGURATION_LIMITES=True, NEVARYS_EPOQUE_LIMITES=1, NEVARYS_CLE_LIMITES=CLE_A)
class BarriereConfigurationTests(TestCase):
    def test_premier_demarrage_enregistre_epoque_et_empreinte(self):
        s.consommer("t", "v", 5, FENETRE)
        self.assertEqual(LimiteClient.objects.get(cle=s.CLE_EPOQUE).compteur, 1)
        self.assertEqual(LimiteClient.objects.filter(cle__startswith=s.PREFIXE_EMPREINTE_CONFIG).count(), 1)

    def test_meme_configuration_admise_sans_nouvel_enregistrement(self):
        s.consommer("t", "v", 5, FENETRE)
        s.consommer("t", "v", 5, FENETRE)
        self.assertEqual(LimiteClient.objects.filter(cle__startswith=s.PREFIXE_EMPREINTE_CONFIG).count(), 1)

    def test_cle_divergente_est_refusee_sans_ecriture(self):
        s.consommer("t", "v", 5, FENETRE)
        avant = LimiteClient.objects.count()
        with override_settings(NEVARYS_CLE_LIMITES=CLE_B):
            with self.assertRaises(s.ConfigurationIncompatible):
                s.consommer("t", "autre", 5, FENETRE)
        self.assertEqual(LimiteClient.objects.count(), avant, "aucune ligne écrite par une configuration refusée")

    def test_epoque_differente_est_refusee(self):
        s.consommer("t", "v", 5, FENETRE)
        with override_settings(NEVARYS_EPOQUE_LIMITES=2):
            with self.assertRaises(s.ConfigurationIncompatible):
                s.consommer("t", "v", 5, FENETRE)

    def test_registre_multiple_est_refuse_pour_tous(self):
        s.consommer("t", "v", 5, FENETRE)
        LimiteClient.objects.create(cle=s.PREFIXE_EMPREINTE_CONFIG + "0" * 32, debut=timezone.now())
        with self.assertRaises(s.ConfigurationIncompatible):
            s.consommer("t", "v", 5, FENETRE)

    def test_erreur_de_configuration_est_une_indisponibilite_503(self):
        self.assertTrue(issubclass(s.ConfigurationIncompatible, s.LimiteIndisponible))
        self.assertTrue(issubclass(s.BudgetAtteint, s.LimiteIndisponible))

    @override_settings(NEVARYS_VERIFIER_CONFIGURATION_LIMITES=False, NEVARYS_CLE_LIMITES=CLE_B)
    def test_barriere_desactivee_ne_verifie_rien(self):
        LimiteClient.objects.create(cle=s.PREFIXE_EMPREINTE_CONFIG + "1" * 32, debut=timezone.now())
        s.consommer("t", "v", 5, FENETRE)  # hors production : pas de contrôle (défaut de développement)

    def test_rotation_prepare_puis_active_avec_arret_controle(self):
        s.consommer("t", "v", 5, FENETRE)
        LimiteClient.objects.filter(cle=s.CLE_EPOQUE).update(debut=timezone.now() - timedelta(hours=2))
        with override_settings(
            NEVARYS_EPOQUE_LIMITES=2, NEVARYS_CLE_LIMITES=CLE_B, NEVARYS_CLE_LIMITES_PRECEDENTE=CLE_A
        ):
            etat = s.preparer_epoque()
            self.assertEqual(etat["empreintes_enregistrees"], 2)
            with self.assertRaises(s.ConfigurationIncompatible):
                s.consommer("t", "v", 5, FENETRE)  # arrêt contrôlé pendant la préparation
            s.activer_epoque()
            s.consommer("t", "v", 5, FENETRE)  # nouvelle configuration admise
        with override_settings(NEVARYS_EPOQUE_LIMITES=1, NEVARYS_CLE_LIMITES=CLE_A):
            with self.assertRaises(s.ConfigurationIncompatible):
                s.consommer("t", "v", 5, FENETRE)  # l'ancienne configuration est refusée après activation

    def _tourner(self):
        """Rotation complète A → B ; l'époque 2 vient d'être activée."""
        s.consommer("rot", "v", None, FENETRE)
        LimiteClient.objects.filter(cle=s.CLE_EPOQUE).update(debut=timezone.now() - timedelta(hours=2))
        with override_settings(
            NEVARYS_EPOQUE_LIMITES=2, NEVARYS_CLE_LIMITES=CLE_B, NEVARYS_CLE_LIMITES_PRECEDENTE=CLE_A
        ):
            s.preparer_epoque()
            s.activer_epoque()

    def test_processus_sans_la_cle_precedente_refuse_pendant_la_fenetre(self):
        # Sans ce contrôle, ce processus ignorerait les compteurs antérieurs à la rotation (perte silencieuse).
        self._tourner()
        for precedente in ("", CLE_C):
            with self.subTest(precedente=bool(precedente)):
                with override_settings(
                    NEVARYS_EPOQUE_LIMITES=2, NEVARYS_CLE_LIMITES=CLE_B, NEVARYS_CLE_LIMITES_PRECEDENTE=precedente
                ):
                    with self.assertRaises(s.ConfigurationIncompatible):
                        s.consommer("rot", "v", None, FENETRE)
        with override_settings(
            NEVARYS_EPOQUE_LIMITES=2, NEVARYS_CLE_LIMITES=CLE_B, NEVARYS_CLE_LIMITES_PRECEDENTE=CLE_A
        ):
            self.assertEqual(s.consommer("rot", "v", None, FENETRE).compteur, 2, "continuité du compteur")

    def test_cle_precedente_retirable_apres_la_fenetre(self):
        self._tourner()
        LimiteClient.objects.filter(cle=s.CLE_EPOQUE).update(debut=timezone.now() - timedelta(minutes=61))
        with override_settings(NEVARYS_EPOQUE_LIMITES=2, NEVARYS_CLE_LIMITES=CLE_B, NEVARYS_CLE_LIMITES_PRECEDENTE=""):
            self.assertTrue(s.consommer("rot", "v", None, FENETRE).autorise)

    def test_preparation_refusee_sans_cle_precedente(self):
        s.consommer("t", "v", 5, FENETRE)
        with override_settings(NEVARYS_EPOQUE_LIMITES=2, NEVARYS_CLE_LIMITES=CLE_B, NEVARYS_CLE_LIMITES_PRECEDENTE=""):
            with self.assertRaises(s.ConfigurationIncompatible):
                s.preparer_epoque()

    def test_preparation_refusee_si_la_chaine_ne_concorde_pas(self):
        s.consommer("t", "v", 5, FENETRE)
        LimiteClient.objects.filter(cle=s.CLE_EPOQUE).update(debut=timezone.now() - timedelta(hours=2))
        with override_settings(
            NEVARYS_EPOQUE_LIMITES=2, NEVARYS_CLE_LIMITES=CLE_B, NEVARYS_CLE_LIMITES_PRECEDENTE=CLE_C
        ):
            with self.assertRaises(s.ConfigurationIncompatible):
                s.preparer_epoque()

    def test_preparation_refusee_pendant_la_fenetre_de_rotation(self):
        s.consommer("t", "v", 5, FENETRE)  # époque activée à l'instant : une rotation immédiate est refusée
        with override_settings(
            NEVARYS_EPOQUE_LIMITES=2, NEVARYS_CLE_LIMITES=CLE_B, NEVARYS_CLE_LIMITES_PRECEDENTE=CLE_A
        ):
            with self.assertRaises(s.ConfigurationIncompatible):
                s.preparer_epoque()

    def test_activation_refusee_sans_preparation(self):
        s.consommer("t", "v", 5, FENETRE)
        with override_settings(NEVARYS_EPOQUE_LIMITES=2, NEVARYS_CLE_LIMITES=CLE_B):
            with self.assertRaises(s.ConfigurationIncompatible):
                s.activer_epoque()


@override_settings(NEVARYS_LIMITES_BUDGET_LIGNES=3)
class BudgetTests(TestCase):
    @override_settings(NEVARYS_LIMITES_BUDGET_LIGNES=10)
    def test_compteur_exact_apres_creations(self):
        for n in range(5):
            s.consommer(f"b{n}", "v", None, FENETRE)
        self.assertEqual(_compteur(s.CLE_BUDGET), 5)
        self.assertEqual(_identites(), 5)

    def test_budget_atteint_refuse_sans_aucune_ecriture(self):
        for n in range(3):
            s.consommer(f"b{n}", "v", None, FENETRE)
        avant = LimiteClient.objects.count()
        with self.assertRaises(s.BudgetAtteint):
            s.consommer("nouvelle", "v", None, FENETRE)
        self.assertEqual(LimiteClient.objects.count(), avant, "rien n'est inséré au-delà du budget")
        self.assertEqual(_compteur(s.CLE_BUDGET), 3)

    def test_identite_existante_ne_consomme_pas_le_budget(self):
        for n in range(3):
            s.consommer(f"b{n}", "v", None, FENETRE)
        s.consommer("b0", "v", None, FENETRE)  # identité déjà présente : compteur de fenêtre seulement
        self.assertEqual(_compteur(s.CLE_BUDGET), 3)

    @override_settings(NEVARYS_LIMITES_BUDGET_LIGNES=0)
    def test_budget_desactive_maintient_quand_meme_le_compteur(self):
        s.consommer("x", "v", None, FENETRE)
        s.consommer("y", "v", None, FENETRE)
        self.assertEqual(_compteur(s.CLE_BUDGET), 2)

    def test_purge_decremente_le_budget_et_protege_les_lignes_de_configuration(self):
        for n in range(3):
            s.consommer(f"b{n}", "v", None, FENETRE)
        # Ligne de configuration ANCIENNE : elle doit survivre à la purge (préfixe cfg- exclu).
        LimiteClient.objects.create(cle=s.CLE_EPOQUE, compteur=1, debut=timezone.now() - timedelta(days=30))
        LimiteClient.objects.exclude(cle__startswith=s.PREFIXE_CONFIG).update(debut=timezone.now() - timedelta(days=1))
        supprimees = s.purger_limites(timezone.now())
        self.assertEqual(supprimees, 3)
        self.assertEqual(_compteur(s.CLE_BUDGET), 0)
        self.assertTrue(LimiteClient.objects.filter(cle=s.CLE_EPOQUE).exists(), "la configuration n'est jamais purgée")
        self.assertTrue(LimiteClient.objects.filter(cle=s.CLE_BUDGET).exists())

    def test_reinitialiser_limite_decremente_le_budget(self):
        s.consommer("portee", "valeur", None, FENETRE)
        s.consommer("autre", "v", None, FENETRE)
        s.reinitialiser_limite("portee", "valeur")
        self.assertEqual(_compteur(s.CLE_BUDGET), 1)

    def test_etat_ne_contient_aucune_valeur_secrete(self):
        etat = s.etat_configuration()
        self.assertNotIn("CLE", "".join(str(v) for v in etat.values()))
        self.assertNotIn(CLE_A, str(etat))


class ReservationTests(TestCase):
    def test_demande_metier_consommee_dans_le_lot_avec_reservation(self):
        decision = s.consommer_lot([s.Demande("creer:contact", "x", 5, FENETRE)])[0]
        self.assertTrue(decision.autorise)
        self.assertIsNotNone(decision.reservation)
        self.assertEqual(_compteur(decision.reservation[0]), 1)

    def test_liberer_annule_exactement_un_increment(self):
        decision = s.consommer_lot([s.Demande("creer:contact", "x", 5, FENETRE)])[0]
        self.assertEqual(s.liberer_reservation(decision.reservation), 1)
        self.assertEqual(_compteur(decision.reservation[0]), 0)
        self.assertEqual(s.liberer_reservation(decision.reservation), 0, "une seconde libération ne décrémente rien")

    def test_liberer_ne_touche_pas_une_fenetre_reouverte(self):
        decision = s.consommer_lot([s.Demande("creer:contact", "x", 5, FENETRE)])[0]
        cle, _debut = decision.reservation
        LimiteClient.objects.filter(cle=cle).update(debut=timezone.now() - timedelta(days=1))
        self.assertEqual(s.liberer_reservation(decision.reservation), 0)

    def test_lot_refuse_ne_reserve_rien(self):
        for _ in range(2):
            s.consommer_lot([s.Demande("creer:contact", "x", 2, FENETRE)])
        avant = _compteur(s._cles_de_lecture("creer:contact", "x")[0])
        decision = s.consommer_lot(
            [s.Demande("creer:ip", "1.2.3.4", 99, FENETRE), s.Demande("creer:contact", "x", 2, FENETRE)]
        )[1]
        self.assertFalse(decision.autorise)
        self.assertEqual(_compteur(s._cles_de_lecture("creer:contact", "x")[0]), avant)
        self.assertIsNone(LimiteClient.objects.filter(cle=s._cles_de_lecture("creer:ip", "1.2.3.4")[0]).first())

    def test_demande_non_consommee_n_incremente_pas(self):
        s.consommer_lot([s.Demande("verif", "x", 5, FENETRE, consommer=False)])
        self.assertFalse(LimiteClient.objects.filter(cle=s._cles_de_lecture("verif", "x")[0]).exists())


class CommandeConfigurationTests(TestCase):
    def test_etat_sans_secret_en_sortie(self):
        sortie = StringIO()
        call_command("nevarys_limites_configuration", "--etat", stdout=sortie)
        texte = sortie.getvalue()
        self.assertIn("epoque_active", texte)
        self.assertNotIn(CLE_A, texte)

    def test_une_seule_action_a_la_fois(self):
        with self.assertRaises(CommandError):
            call_command("nevarys_limites_configuration", "--etat", "--activer")

    def test_activer_sans_preparation_est_une_erreur_explicite(self):
        s.consommer("t", "v", 5, FENETRE)
        with override_settings(NEVARYS_EPOQUE_LIMITES=2, NEVARYS_CLE_LIMITES=CLE_B):
            with self.assertRaises(CommandError):
                call_command("nevarys_limites_configuration", "--activer")


@override_settings(NEVARYS_VERIFIER_CONFIGURATION_LIMITES=False, NEVARYS_LIMITES_BUDGET_LIGNES=25)
class ConcurrenceTests(TransactionTestCase):
    """Vraie concurrence : un connecteur PostgreSQL par thread."""

    def _lancer(self, nombre, action):
        barriere = threading.Barrier(nombre)
        resultats, erreurs = [], []
        verrou = threading.Lock()

        def travail(n):
            try:
                barriere.wait()
                issue = action(n)
                with verrou:
                    resultats.append(issue)
            except Exception as exc:  # noqa: BLE001 — recensé et vérifié par le test
                with verrou:
                    erreurs.append(exc)
            finally:
                connection.close()

        fils = [threading.Thread(target=travail, args=(n,)) for n in range(nombre)]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join(60)
        return resultats, erreurs

    def test_trente_threads_meme_nouvelle_cle_comptee_une_fois(self):
        resultats, erreurs = self._lancer(30, lambda n: s.consommer("meme", "cle", None, FENETRE))
        self.assertEqual(erreurs, [])
        self.assertEqual(len(resultats), 30)
        self.assertEqual(_compteur(s._cles_de_lecture("meme", "cle")[0]), 30)
        self.assertEqual(_compteur(s.CLE_BUDGET), _identites(), "budget = identités réellement présentes")

    def test_budget_exact_sous_concurrence(self):
        def action(n):
            try:
                s.consommer(f"id{n}", "v", None, FENETRE)
                return "admis"
            except s.BudgetAtteint:
                return "refuse"

        resultats, erreurs = self._lancer(40, action)
        self.assertEqual(erreurs, [])
        self.assertEqual(resultats.count("admis"), 25, "exactement le budget, jamais au-delà")
        self.assertEqual(resultats.count("refuse"), 15)
        self.assertEqual(_identites(), 25)
        self.assertEqual(_compteur(s.CLE_BUDGET), 25)

    def test_identites_connues_n_attendent_pas_le_verrou_du_budget(self):
        """Contre-audit E02-A : le verrou global ne sert qu'à créer. Une création bloquée ne bloque pas les autres."""
        s.consommer("connue", "a", None, FENETRE)
        tenu, relacher, resultat = threading.Event(), threading.Event(), {}

        def tenir():
            try:
                with transaction.atomic():
                    s._verrouiller_budget()
                    tenu.set()
                    relacher.wait(10)
            finally:
                connection.close()

        fil = threading.Thread(target=tenir)
        fil.start()
        try:
            self.assertTrue(tenu.wait(10))
            resultat["connue"] = s.consommer("connue", "a", None, FENETRE).compteur
            with self.assertRaises(s.LimiteIndisponible):  # création : attend le budget, puis 503 après 2 s
                s.consommer("nouvelle", "b", None, FENETRE)
        finally:
            relacher.set()
            fil.join(10)
        self.assertEqual(resultat["connue"], 2)

    def test_identite_purgee_entre_l_apercu_et_le_verrou_est_recreee(self):
        s.consommer("p", "v", None, FENETRE)
        cle = s._cles_de_lecture("p", "v")[0]
        original, appels = s._decider_sous_verrous, []

        def purge_puis_decide(*args):
            if not appels:
                s.reinitialiser_limite("p", "v")
            appels.append(1)
            return original(*args)

        with patch.object(s, "_decider_sous_verrous", purge_puis_decide):
            self.assertEqual(s.consommer("p", "v", None, FENETRE).compteur, 1)
        self.assertEqual(len(appels), 2)
        self.assertEqual(_compteur(cle), 1)
        self.assertEqual(_compteur(s.CLE_BUDGET), _identites())

    def test_quota_metier_jamais_depasse_sous_concurrence(self):
        def action(n):
            decision = s.consommer_lot([s.Demande("creer:contact", "mail", 10, FENETRE)])[0]
            return decision.autorise

        resultats, erreurs = self._lancer(50, action)
        self.assertEqual(erreurs, [])
        self.assertEqual(resultats.count(True), 10, "le quota métier de 10 n'est jamais dépassé")
        self.assertEqual(_compteur(s._cles_de_lecture("creer:contact", "mail")[0]), 10)
