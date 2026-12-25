"""E02-M : après une rotation de DJANGO_SECRET_KEY, le suivi sans compte redevient possible par réémission."""

from django.core.management import call_command
from django.test import TestCase, override_settings

from orders import services as commandes
from payments.tests.outils import passer_commande
from reservations.tests.outils import catalogue

NOUVELLE_CLE = "rotation-fictive-" + "y" * 50


class RotationDesJetonsTests(TestCase):
    def test_les_liens_sont_reemis_et_les_anciens_restent_refuses(self):
        marche, _zone, _variante = catalogue()
        commande, _tentative = passer_commande(marche)
        ancien = commandes.jeton_de(commande)
        self.assertEqual(commandes.commande_par_jeton(ancien), commande)

        with override_settings(SECRET_KEY=NOUVELLE_CLE):
            self.assertIsNone(commandes.commande_par_jeton(commandes.jeton_de(commande)))  # suivi rompu
            call_command("nevarys_reemettre_jetons", verbosity=0)
            commande.refresh_from_db()
            self.assertEqual(commandes.commande_par_jeton(commandes.jeton_de(commande)), commande)
            self.assertIsNone(commandes.commande_par_jeton(ancien))
