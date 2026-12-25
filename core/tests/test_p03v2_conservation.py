"""P03 V02 C4 : conservation des tables de blocage de connexion (R-149), inactive par défaut."""

from datetime import timedelta
from io import StringIO

from axes.models import AccessAttempt, AccessFailureLog, AccessLog
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

MODELES = (AccessAttempt, AccessFailureLog, AccessLog)


def creer(modele, age_jours):
    champs = {"failures_since_start": 1} if modele is AccessAttempt else {}
    if modele is AccessFailureLog:
        champs = {"locked_out": False}
    ligne = modele.objects.create(username=f"fictif-{age_jours}@exemple.test", ip_address="192.0.2.10", **champs)
    modele.objects.filter(pk=ligne.pk).update(attempt_time=timezone.now() - timedelta(days=age_jours))


def purger(*args):
    sortie = StringIO()
    call_command("nevarys_purge_clients", *args, stdout=sortie)
    return sortie.getvalue()


class ConservationDesJournauxDeConnexionTests(TestCase):
    def setUp(self):
        for modele in MODELES:
            creer(modele, 200)
            creer(modele, 1)

    def effectifs(self):
        return [modele.objects.count() for modele in MODELES]

    def test_sans_duree_validee_rien_n_est_supprime(self):
        sortie = purger("--appliquer")
        self.assertEqual(self.effectifs(), [2, 2, 2])
        self.assertIn("journaux de connexion : durée non définie", sortie)

    @override_settings(NEVARYS_JOURNAUX_CONNEXION_JOURS=90)
    def test_simulation_compte_sans_supprimer(self):
        sortie = purger()
        self.assertEqual(self.effectifs(), [2, 2, 2])
        self.assertIn("journaux de connexion concernés : 3", sortie)

    @override_settings(NEVARYS_JOURNAUX_CONNEXION_JOURS=90)
    def test_application_supprime_seulement_les_anciens(self):
        sortie = purger("--appliquer")
        self.assertEqual(self.effectifs(), [1, 1, 1])
        self.assertIn("journaux de connexion supprimés : 3", sortie)
        self.assertNotIn("exemple.test", sortie)
