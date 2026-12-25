"""P03 V02 C06 (E3, B-35) — contrôle local avant revue : ce que le script refuse et ce qu'il signale."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

SCRIPT = "scripts/e02/controle_revue.sh"


class ControleRevueTests(SimpleTestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.depot = Path(dossier.name)
        (self.depot / "scripts/e02").mkdir(parents=True)
        shutil.copy(settings.BASE_DIR / SCRIPT, self.depot / SCRIPT)
        self.env = {"PATH": os.environ["PATH"], "HOME": str(self.depot), "GIT_CONFIG_NOSYSTEM": "1"}
        self.git("init", "-q", "-b", "travail")
        for cle, valeur in (("user.name", "Essai"), ("user.email", "essai@exemple.test"), ("commit.gpgsign", "false")):
            self.git("config", cle, valeur)
        self.ecrire("boutique/migrations/0001_initial.py", "A = 1\n")
        self.base = self.valider("base")

    def git(self, *args):
        r = subprocess.run(
            [shutil.which("git"), *args], cwd=self.depot, env=self.env, capture_output=True, text=True, check=True
        )
        return r.stdout.strip()

    def ecrire(self, chemin, contenu):
        fichier = self.depot / chemin
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_text(contenu, encoding="utf-8")

    def valider(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def controler(self, base=None):
        return subprocess.run(
            [shutil.which("bash"), SCRIPT, base or self.base],
            cwd=self.depot,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

    def test_changement_additif_accepte_zones_sensibles_et_empreintes_listees(self):
        self.ecrire("deploy/essai.sh", "true\n")
        self.ecrire("boutique/migrations/0002_ajout.py", "B = 2\n")
        self.valider("ajout")
        r = self.controler()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"[0-9a-f]{64}  deploy/essai\.sh")
        self.assertIn("boutique/migrations/0002_ajout.py", r.stdout)
        self.assertIn("commits sans signature : 1", r.stdout)
        self.assertIn("ne remplace pas la protection de branche", r.stdout)

    def test_migration_existante_modifiee_refusee(self):
        self.ecrire("boutique/migrations/0001_initial.py", "A = 3\n")
        self.valider("réécriture")
        r = self.controler()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("REFUS : migration existante modifiée ou supprimée", r.stdout)

    def test_arbre_non_propre_refuse(self):
        self.ecrire("oubli.txt", "x\n")
        r = self.controler()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("REFUS : arbre de travail non propre", r.stdout)

    def test_commit_de_fusion_refuse(self):
        self.git("switch", "-q", "-c", "cote")
        self.ecrire("cote.txt", "x\n")
        self.valider("côté")
        self.git("switch", "-q", "travail")
        self.ecrire("tronc.txt", "x\n")
        self.valider("tronc")
        self.git("merge", "-q", "--no-ff", "-m", "fusion", "cote")
        r = self.controler()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("REFUS : commit de fusion", r.stdout)

    def test_base_qui_n_est_pas_un_ancetre_refusee(self):
        self.git("switch", "-q", "--orphan", "ailleurs")
        self.ecrire("scripts/e02/controle_revue.sh", (settings.BASE_DIR / SCRIPT).read_text(encoding="utf-8"))
        self.valider("sans filiation")
        r = self.controler()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("REFUS : la base n'est pas un ancêtre", r.stdout)
