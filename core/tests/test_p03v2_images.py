"""E02 partie 03 V02, C02 — images épinglées, Caddy recompilé et corrections qui ne doivent pas régresser."""

import re

from django.conf import settings
from django.test import SimpleTestCase

from nevarys.settings.env import database_from_env

RACINE = settings.BASE_DIR
CADDY = "localhost/nevarys-caddy:2.11.9-n1"
EMPREINTE = r"@sha256:[0-9a-f]{64}"


def lire(chemin):
    return (RACINE / chemin).read_text(encoding="utf-8")


class ImagesTests(SimpleTestCase):
    def test_image_applicative_debian_13_epinglee(self):
        self.assertRegex(lire("Dockerfile"), rf"(?m)^ARG PYTHON_IMAGE=python:3\.13-slim-trixie{EMPREINTE}$")

    def test_caddy_construit_depuis_des_bases_epinglees_sans_distribution(self):
        texte = lire("deploy/caddy-image/Dockerfile")
        images = re.findall(r"(?m)^ARG (?:GO_IMAGE|CADDY_OFFICIEL)=(\S+)$", texte)
        self.assertEqual(len(images), 2)
        for image in images:
            with self.subTest(image=image):
                self.assertRegex(image, EMPREINTE)
        self.assertEqual(re.findall(r"(?m)^FROM (\S+)", texte)[-1], "scratch")

    def test_modules_go_au_moins_a_la_version_corrigee(self):
        texte = lire("deploy/caddy-image/go.mod")
        minimums = {
            "github.com/caddyserver/caddy/v2": (2, 11, 9),
            "github.com/go-chi/chi/v5": (5, 5, 0),
            "github.com/klauspost/compress": (1, 20, 2),
            "go.opentelemetry.io/otel": (1, 47, 0),
            "go.opentelemetry.io/otel/sdk": (1, 47, 0),
            "go.opentelemetry.io/otel/sdk/log": (1, 47, 0),
            "go.opentelemetry.io/otel/trace": (1, 47, 0),
            "golang.org/x/crypto": (0, 60, 0),
            "golang.org/x/net": (0, 64, 0),
        }
        for module, minimum in minimums.items():
            with self.subTest(module=module):
                trouve = re.search(rf"(?m)^(?:require |\t){re.escape(module)} v(\d+)\.(\d+)\.(\d+)", texte)
                self.assertIsNotNone(trouve)
                self.assertGreaterEqual(tuple(map(int, trouve.groups())), minimum)

    def test_la_production_et_les_controles_utilisent_la_meme_image_caddy(self):
        composition = lire("deploy/compose.prod.yml")
        self.assertIn(f"image: ${{CADDY_IMAGE:-{CADDY}}}", composition)
        self.assertIn('test: ["CMD", "caddy", "sonde", "http://127.0.0.1:2019/config/"]', composition)
        controles = ("controles_locaux.sh", "verifier_acces_caddy.sh")
        for chemin in (".github/workflows/ci.yml", *(f"scripts/e02/{n}" for n in controles)):
            with self.subTest(chemin=chemin):
                texte = lire(chemin)
                self.assertIn(CADDY, texte)
                self.assertNotIn("caddy:2.10", texte)
        self.assertNotRegex(lire("deploy/.env.example"), r"(?m)^CADDY_IMAGE=")

    def test_postgresql_epingle_par_la_meme_empreinte_partout(self):
        chemins = [".github/workflows/ci.yml", "deploy/compose.prod.yml", "deploy/.env.example"]
        chemins += [f"deploy/scripts/{n}" for n in ("restaurer.sh", "restaurer-instant.sh", "archiver-version.sh")]
        empreintes = set()
        for chemin in chemins:
            for reference in re.findall(r"postgres:17-alpine\S*", lire(chemin)):
                with self.subTest(chemin=chemin, reference=reference):
                    trouve = re.match(rf"postgres:17-alpine({EMPREINTE})", reference)
                    self.assertIsNotNone(trouve)
                    empreintes.add(trouve.group(1))
        self.assertEqual(len(empreintes), 1)

    def test_aucun_serveur_acme_configure(self):
        """go-jose v3 (avis sans correctif) n'est atteint que par le serveur ACME et l'autorité à provisionneurs."""
        directives = re.sub(r"(?m)#.*$", "", lire("deploy/Caddyfile"))
        self.assertNotRegex(directives, r"(?m)^\s*(acme_server|pki)\b")

    def test_libpq_n_emprunte_jamais_gssapi(self):
        """krb5 1.22.2 embarqué dans la roue psycopg : code GSSAPI rendu inatteignable (avis corrigés en 1.22.3)."""
        options = database_from_env("postgres://u:p@h/db")["OPTIONS"]
        self.assertEqual(options["gssencmode"], "disable")
        self.assertEqual(options["require_auth"], "!gss,!sspi")

    def test_le_deploiement_ne_construit_jamais_sur_la_vm(self):
        # deployer.sh : base, bascule, et les deux remises en service (avant et après la bascule).
        for nom, attendu in (("deployer.sh", 4), ("retour-arriere.sh", 1), ("release-ci.sh", 1)):
            script = lire(f"deploy/scripts/{nom}")
            montees = [ligne for ligne in script.splitlines() if "compose up" in ligne]
            with self.subTest(nom):
                self.assertEqual(len(montees), attendu)
                self.assertNotRegex(script, r"(?:compose|docker) build")
                for ligne in montees:
                    self.assertIn("--no-build", ligne)
