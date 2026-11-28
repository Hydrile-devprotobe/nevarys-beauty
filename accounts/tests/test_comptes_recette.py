from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from customers.models import Client


class ComptesRecetteTests(TestCase):
    @override_settings(NEVARYS_ENV="recette")
    def test_comptes_par_role_et_client_verifie_avec_rotation(self):
        sortie = StringIO()
        call_command("nevarys_comptes_recette", stdout=sortie)
        premier = sortie.getvalue()
        self.assertEqual(premier.count("@nevarys.test"), 4)
        self.assertTrue(Client.objects.get(email="recette.client@nevarys.test").verifie)
        sortie2 = StringIO()
        call_command("nevarys_comptes_recette", stdout=sortie2)
        self.assertNotEqual(premier, sortie2.getvalue())  # mots de passe renouvelés

    @override_settings(NEVARYS_ENV="production")
    def test_refuse_en_production(self):
        with self.assertRaises(CommandError):
            call_command("nevarys_comptes_recette", stdout=StringIO())
