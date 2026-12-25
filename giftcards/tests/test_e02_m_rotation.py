"""E02-M : une rotation de DJANGO_SECRET_KEY ne doit pas obliger à casser les codes cadeaux déjà distribués."""

from django.test import override_settings

from giftcards import services
from giftcards.tests.test_cartes_d09 import Base

NOUVELLE_CLE = "rotation-fictive-" + "y" * 50


class RotationDesCartesTests(Base):
    def test_un_code_distribue_reste_reconnu_seulement_si_l_ancienne_cle_est_declaree(self):
        carte, code = self.carte_active()
        ancienne = services.settings.SECRET_KEY

        with override_settings(SECRET_KEY=NOUVELLE_CLE):
            self.assertIsNone(services.trouver(code))  # sans déclaration : code refusé
            with override_settings(NEVARYS_ANCIENNES_CLES_CARTES=[ancienne]):
                self.assertEqual(services.trouver(code), carte)
                self.assertIsNone(services.trouver("ABCD-EFGH-JKMN-PQRS"))
