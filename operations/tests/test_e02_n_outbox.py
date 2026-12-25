"""E02-N (R-115) : toute application qui met des messages en file doit avoir inscrit sa fabrique de contexte."""

from django.test import SimpleTestCase

from operations import outbox


class InscriptionsDeLaFile(SimpleTestCase):
    def test_chaque_cle_de_contexte_a_sa_fabrique(self):
        self.assertEqual(set(outbox._fabriques), {*outbox.CLES_CONTEXTE, None})

    def test_la_notification_dans_le_compte_est_branchee(self):
        self.assertEqual([f.__name__ for f in outbox._suites], ["notifier_depuis_outbox"])
