"""E02-N — l'équivalent local de la CI suit le workflow : chaque job, chaque script et chaque commande de contrôle."""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

COMMANDES = (
    "ruff check .",
    "ruff format --check .",
    "manage.py check --fail-level WARNING",
    "makemigrations --check --dry-run",
    "migrate --noinput",
    "coverage run manage.py test --noinput",
    "coverage report --skip-covered --fail-under=85",
    "shellcheck -x -S warning deploy/scripts/*.sh scripts/e02/*.sh",
    "config --quiet",
    "caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile",
    "check --deploy --fail-level WARNING",
    "npm run typecheck",
    "npm test",
    "npm run test:recette",
    "--production --catalogue --achat --campagnes",
)


class EquivalentLocalDeLaCITests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.workflow = (settings.BASE_DIR / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        script = settings.BASE_DIR / "scripts/e02/controles_locaux.sh"
        cls.script = script.read_text(encoding="utf-8") if script.exists() else ""
        # SHELLCHECK="$SHELLCHECK" permet de choisir le binaire : la commande reste la même.
        cls.normalise = cls.script.replace('"$SHELLCHECK"', "shellcheck")

    def test_chaque_job_du_workflow_a_son_equivalent(self):
        jobs = re.findall(r"^  ([a-z_]+):$", self.workflow.split("\njobs:\n", 1)[1], re.M)
        self.assertGreaterEqual(len(jobs), 5)
        for job in jobs:
            with self.subTest(job=job):
                self.assertIn(f"job_{job}()", self.script)

    def test_chaque_script_appele_par_le_workflow_l_est_aussi(self):
        for chemin in sorted(set(re.findall(r"\bscripts/[\w/]+\.(?:sh|py)\b", self.workflow))):
            if chemin.endswith("controles_locaux.sh"):
                continue
            with self.subTest(script=chemin):
                self.assertIn(chemin, self.script)

    def test_les_commandes_de_controle_sont_les_memes_des_deux_cotes(self):
        for commande in COMMANDES:
            with self.subTest(commande=commande):
                self.assertIn(commande, self.workflow)
                self.assertIn(commande, self.normalise)

    def test_le_workflow_signale_l_equivalent_local(self):
        self.assertIn("scripts/e02/controles_locaux.sh", self.workflow)


class JeuLocalPreserveTests(SimpleTestCase):
    """E02-O : les données de la base jetable ne doivent pas remplacer le jeu local du poste (var/responsive)."""

    def test_le_controle_navigateur_remet_le_jeu_local_en_place(self):
        with tempfile.TemporaryDirectory() as dossier:
            racine = Path(dossier)
            (racine / "scripts/e02").mkdir(parents=True)
            shutil.copy(settings.BASE_DIR / "scripts/e02/controles_navigateur.sh", racine / "scripts/e02")
            jeu = racine / "var/responsive/fixtures.json"
            jeu.parent.mkdir(parents=True)
            jeu.write_text("jeu local", encoding="utf-8")
            faux = racine / "outils"
            faux.mkdir()
            # uv factice : comme les vrais scripts de données, il écrit le jeu ; node, npm et curl réussissent à vide.
            ecrit = 'case "$*" in *donnees*) echo jetable > var/responsive/fixtures.json ;; esac'
            for nom, corps in (("uv", ecrit), ("node", ""), ("npm", ""), ("curl", "")):
                (faux / nom).write_text(f"#!/bin/sh\ncat >/dev/null 2>&1 </dev/null\n{corps}\n", encoding="utf-8")
                (faux / nom).chmod(0o755)
            env = {
                "PATH": f"{faux}{os.pathsep}/usr/bin{os.pathsep}/bin",
                "NEVARYS_BASE_ADMIN": "postgres://essai:essai@127.0.0.1:5432/postgres",
            }
            r = subprocess.run(
                [shutil.which("bash"), "scripts/e02/controles_navigateur.sh"],
                cwd=racine,
                env=env,
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            self.assertIn("BILAN : 0", r.stdout, r.stderr)
            self.assertEqual(jeu.read_text(encoding="utf-8"), "jeu local")
