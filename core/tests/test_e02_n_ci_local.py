"""E02-N — l'équivalent local de la CI suit le workflow : chaque job, chaque script et chaque commande de contrôle."""

import re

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
