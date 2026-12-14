"""V1.1 : numéro de version affiché et exposé, cohérent avec le fichier VERSION."""

from pathlib import Path

from django.conf import settings
from django.test import TestCase

from accounts.tests.outils import BEAUTY


class Version(TestCase):
    def test_version_alignee_sur_le_fichier_et_au_format_semantique(self):
        attendu = (Path(settings.BASE_DIR) / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual(settings.NEVARYS_VERSION, attendu)
        self.assertRegex(attendu, r"^\d+\.\d+\.\d+$")
        self.assertEqual(attendu, "1.1.0")

    def test_endpoint_et_affichage_sur_beauty_et_workshop(self):
        r = self.client.get("/version.json", HTTP_HOST=BEAUTY)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["version"], "1.1.0")
        self.assertIn("no-store", r["Cache-Control"])
        self.assertEqual(
            self.client.get("/version.json", HTTP_HOST=WORKSHOP).status_code, 404
        )  # WORKSHOP : version affichée après connexion
        accueil = self.client.get("/", HTTP_HOST=BEAUTY)
        self.assertContains(accueil, "V1.1")
