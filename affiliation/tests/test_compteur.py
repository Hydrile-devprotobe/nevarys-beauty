"""Compteur de limite affilié : la ligne peut être supprimée (essai réussi) pendant qu'une autre requête la crée."""

import threading
from datetime import timedelta

from django.db import connection
from django.test import TransactionTestCase

from affiliation import comptes
from affiliation.models import LimiteAffilie


def _ailleurs(action):
    """Exécute l'action sur une AUTRE connexion, validée immédiatement."""

    def faire():
        try:
            action()
        finally:
            connection.close()

    fil = threading.Thread(target=faire)
    fil.start()
    fil.join(timeout=10)


class SuppressionPendantLaCreationTests(TransactionTestCase):
    def test_compter_reussit_si_la_ligne_concurrente_disparait(self):
        cle = comptes._cle("essai", "x")
        intercale = []

        def intercaler(execute, sql, params, many, context):
            if intercale or not sql.startswith('INSERT INTO "affiliation_limiteaffilie"'):
                return execute(sql, params, many, context)
            intercale.append(True)
            _ailleurs(lambda: LimiteAffilie.objects.create(cle=cle))
            try:
                return execute(sql, params, many, context)
            finally:
                _ailleurs(lambda: LimiteAffilie.objects.filter(cle=cle).delete())

        with connection.execute_wrapper(intercaler):
            self.assertEqual(comptes.compter("essai", "x", timedelta(minutes=1)), 1)
        self.assertTrue(intercale, "l'entrelacement n'a pas eu lieu : le test serait vide")
        self.assertEqual(LimiteAffilie.objects.get(cle=cle).compteur, 1)
