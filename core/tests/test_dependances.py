"""R-113 : Pillow 13.0.0 (CVE-2026-137940, division dans ImageMath) n'a pas de version corrigée.

La faille reste non atteignable tant que l'application n'utilise pas ImageMath : ce test l'impose. Quand une version
corrigée est installée, il peut être retiré."""

from pathlib import Path

from django.test import SimpleTestCase

RACINE = Path(__file__).resolve().parents[2]


class ImageMathNonUtiliseTests(SimpleTestCase):
    def test_aucune_application_n_utilise_imagemath(self):
        applications = [p.parent for p in RACINE.glob("*/apps.py")]
        fichiers = [f for a in applications for f in a.rglob("*.py") if "tests" not in f.relative_to(RACINE).parts]
        self.assertGreater(len(fichiers), 100, "aucun fichier examiné : le contrôle serait vide")
        fautes = [str(f.relative_to(RACINE)) for f in fichiers if "ImageMath" in f.read_text(encoding="utf-8")]
        self.assertEqual(fautes, [])
