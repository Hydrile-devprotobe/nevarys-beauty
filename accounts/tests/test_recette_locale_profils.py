"""Intégration : les profils créés par la recette locale (scripts/lot08) entrent réellement dans WORKSHOP."""

import os
import re
from io import StringIO
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.management import call_command
from django.test import TestCase

from accounts.tests.outils import client_workshop

SCRIPT = Path(settings.BASE_DIR) / "scripts" / "lot08" / "recette_locale.sh"
PROFILS = ("direction1", "direction2", "finance1", "finance2", "ventes1", "logistique1")


class ProfilsRecetteLocaleTests(TestCase):
    def test_chaque_profil_du_lanceur_peut_entrer_et_activer_son_second_facteur(self):
        # Le code exécuté est celui du script lui-même : une copie dans le test laisserait le script dériver.
        code = re.search(r'shell --no-imports -c "\n(.*?)\n"\n', SCRIPT.read_text(encoding="utf-8"), re.S).group(1)
        mdp = "Profil-fictif-Or-2026!"
        with mock.patch.dict(os.environ, {"MDP_PROFILS": mdp}), mock.patch("sys.stdout", new_callable=StringIO):
            call_command("shell", command=code, no_imports=True)
        for nom in PROFILS:
            with self.subTest(nom):
                client = client_workshop()
                reponse = client.post(
                    "/comptes/connexion/", {"username": f"recette.{nom}@nevarys.test", "password": mdp}
                )
                self.assertEqual(reponse.status_code, 302)
                self.assertContains(client.get("/comptes/enrolement/"), "secret-mfa")
