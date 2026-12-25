"""P03 V02 C06 (E1) — les contrôles d'interface (gestes, barres, tableaux, recette mobile) font partie du workflow."""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

CONTROLES = ("gestes.js", "barres.js", "tables.js", "natif.js")


def jobs_du_workflow():
    workflow = (settings.BASE_DIR / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    tete, corps = workflow.split("\njobs:\n", 1)
    morceaux = re.split(r"^  ([a-z_]+):\n", corps, flags=re.M)[1:]
    return tete, dict(zip(morceaux[::2], morceaux[1::2], strict=True))


class ContratDuWorkflowTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tete, cls.jobs = jobs_du_workflow()

    def test_un_job_lance_les_controles_d_interface_avec_la_recette_mobile(self):
        job = self.jobs["interface"]
        self.assertIn("scripts/e02/controles_navigateur.sh --mobile", job)
        self.assertRegex(job, r"image: postgres:17-alpine@sha256:[0-9a-f]{64}")
        self.assertIn("working-directory: mobile", job)
        self.assertIn("AXE=", job)
        self.assertNotIn("continue-on-error", job)

    def test_permissions_minimales_et_aucun_secret_pour_une_contribution_externe(self):
        texte = self.tete + "".join(self.jobs.values())
        self.assertIn("\npermissions:\n  contents: read\n", self.tete)
        self.assertEqual(texte.count("permissions:"), 1)
        self.assertNotRegex(texte, r"\$\{\{\s*secrets\b")
        self.assertNotIn("pull_request_target", texte)

    def test_actions_epinglees_par_empreinte_complete(self):
        usages = re.findall(r"uses: (\S+)", "".join(self.jobs.values()))
        self.assertGreater(len(usages), 5)
        for usage in usages:
            with self.subTest(action=usage):
                self.assertRegex(usage, r"^[\w./-]+@[0-9a-f]{40}$")

    def test_chaque_job_a_un_delai_maximal(self):
        for nom, job in self.jobs.items():
            with self.subTest(job=nom):
                self.assertRegex(job, r"(?m)^    timeout-minutes: \d+$")


class ControlesReellementLancesTests(SimpleTestCase):
    """Le script est exécuté avec des outils factices : un contrôle retiré ou un échec avalé se voit."""

    def lancer(self, en_echec=""):
        with tempfile.TemporaryDirectory() as dossier:
            racine = Path(dossier)
            for chemin in ("scripts/e02", "mobile", "outils", "var"):
                (racine / chemin).mkdir(parents=True)
            shutil.copy(settings.BASE_DIR / "scripts/e02/controles_navigateur.sh", racine / "scripts/e02")
            (racine / "axe.min.js").write_text("", encoding="utf-8")
            trace = racine / "trace"
            node = f'echo "$*" >> "{trace}"\ncase "$*" in *"{en_echec or "aucun-echec"}"*) echo KO; exit 1 ;; esac'
            for nom, corps in (("uv", ""), ("node", node), ("npm", ""), ("npx", ""), ("curl", ""), ("openssl", "")):
                (racine / "outils" / nom).write_text(f"#!/bin/sh\n{corps}\n", encoding="utf-8")
                (racine / "outils" / nom).chmod(0o755)
            env = {
                "PATH": f"{racine / 'outils'}{os.pathsep}/usr/bin{os.pathsep}/bin",
                "NEVARYS_BASE_ADMIN": "postgres://essai:essai@127.0.0.1:5432/postgres",
                "AXE": str(racine / "axe.min.js"),
            }
            r = subprocess.run(
                [shutil.which("bash"), "scripts/e02/controles_navigateur.sh", "--mobile"],
                cwd=racine,
                env=env,
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            lances = trace.read_text(encoding="utf-8") if trace.exists() else ""
            return r, lances

    def test_les_quatre_controles_sont_lances(self):
        r, lances = self.lancer()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for controle in CONTROLES:
            with self.subTest(controle=controle):
                self.assertIn(controle, lances)
                self.assertRegex(r.stdout, rf"OK +{controle[:-3]} ")

    def test_un_controle_en_echec_fait_echouer_le_script(self):
        for controle in CONTROLES:
            with self.subTest(controle=controle):
                r, _ = self.lancer(en_echec=controle)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(f"ÉCHEC {controle[:-3]}", r.stdout)
