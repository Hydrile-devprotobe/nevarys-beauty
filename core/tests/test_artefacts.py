"""E02 V02 §2 : aucun artefact généré n'est versionné."""

import re
import shutil
import subprocess
from pathlib import Path
from unittest import skipUnless

from django.test import SimpleTestCase

RACINE = Path(__file__).resolve().parents[2]
INTERDITS = re.compile(
    r"(^|/)(__pycache__|node_modules|var|staticfiles|dist|build|coverage|htmlcov|\.expo|test-results|playwright-report)/"
    r"|\.(pyc|log|apk|aab|tsbuildinfo|sqlite3|dump|bak|orig|rej|swp)$"
    r"|(^|/)(\.coverage[^/]*|\.DS_Store)$"
)
# À la racine, seuls ces fichiers de données sont des sources. Un résultat d'outil s'écrit dans var/.
DONNEES_RACINE = re.compile(r"\.(json|csv|xml)$")


@skipUnless((RACINE / ".git").exists() and shutil.which("git"), "dépôt Git absent (image)")
class AucunArtefactVersionneTests(SimpleTestCase):
    def suivis(self):
        sortie = subprocess.run(
            [shutil.which("git"), "ls-files", "-z"], cwd=RACINE, capture_output=True, text=True, check=True
        )
        return [c for c in sortie.stdout.split("\0") if c]

    def test_aucun_artefact_genere(self):
        self.assertEqual([c for c in self.suivis() if INTERDITS.search(c)], [])

    def test_aucun_fichier_de_resultats_a_la_racine(self):
        self.assertEqual([c for c in self.suivis() if "/" not in c and DONNEES_RACINE.search(c)], [])
