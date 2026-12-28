"""E02 V02 §3 : aucune cible par défaut dans les workflows et scripts ; refus explicite quand elle manque."""

import ipaddress
import os
import re
import shutil
import subprocess
from pathlib import Path

from django.test import SimpleTestCase

RACINE = Path(__file__).resolve().parents[2]
WORKFLOWS = sorted((RACINE / ".github" / "workflows").glob("*.yml"))
GARDE = RACINE / "scripts" / "ci" / "exiger-variables.sh"


def fichiers():
    autres = [  # node_modules : code tiers installé par le contrôle local, hors dépôt
        p
        for d in ("scripts", "deploy")
        for p in (RACINE / d).rglob("*")
        if p.is_file() and "node_modules" not in p.parts
    ]
    return WORKFLOWS + [p for p in autres if p.suffix in {".sh", ".py", ".js", ".yml", ".env", ".example", ""}]


class AucuneCibleParDefautTests(SimpleTestCase):
    def test_aucune_adresse_publique_en_dur(self):
        fautes = []
        for chemin in fichiers():
            texte = chemin.read_text(encoding="utf-8", errors="ignore")
            for brute in re.findall(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])", texte):
                try:
                    if ipaddress.ip_address(brute).is_global:
                        fautes.append(f"{chemin.relative_to(RACINE)} : adresse publique")
                except ValueError:
                    pass
            if re.search(r"\d{1,3}(-\d{1,3}){3}\.(sslip|nip)\.io", texte):
                fautes.append(f"{chemin.relative_to(RACINE)} : nom d'hôte contenant une adresse")
        self.assertEqual(fautes, [])

    def test_aucun_repli_sur_les_variables_de_la_vm(self):
        for chemin in WORKFLOWS:
            for repli in re.findall(
                r"(?:vars|secrets)\.VM_(?:HOTE|UTILISATEUR)\s*\|\|\s*'([^']*)'", chemin.read_text()
            ):
                self.assertEqual(repli, "", f"{chemin.name} : valeur par défaut")

    def test_chaque_workflow_qui_vise_la_vm_appelle_la_garde(self):
        for chemin in WORKFLOWS:
            texte = chemin.read_text()
            if "vars.VM_HOTE" in texte:
                self.assertIn("scripts/ci/exiger-variables.sh VM_HOTE VM_UTILISATEUR", texte, chemin.name)

    def test_api_android_sans_valeur_par_defaut(self):
        texte = (RACINE / ".github" / "workflows" / "android.yml").read_text()
        bloc = texte.split("      api:", 1)[1].split("      publier_site:", 1)[0]
        self.assertNotIn("default:", bloc)
        self.assertIn("required: true", bloc)

    def lancer(self, **variables):
        env = {"PATH": os.environ["PATH"], **variables}
        return subprocess.run(
            [shutil.which("bash"), str(GARDE), "VM_HOTE", "VM_UTILISATEUR"], env=env, capture_output=True, text=True
        )

    def test_refus_si_absente_ou_vide(self):
        for variables in ({}, {"VM_HOTE": "hote.invalid"}, {"VM_HOTE": "", "VM_UTILISATEUR": "x"}):
            r = self.lancer(**variables)
            self.assertEqual(r.returncode, 1, variables)
            self.assertIn("VM_", r.stdout)

    def test_presence_acceptee_sans_afficher_la_valeur(self):
        r = self.lancer(VM_HOTE="valeur-confidentielle.invalid", VM_UTILISATEUR="compte-confidentiel")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))


class ChaineDAssemblageTests(SimpleTestCase):
    """E02-N N08 : actions figées par empreinte, droits en lecture par défaut, artefacts sans fichier secret."""

    ECRITURES_ADMISES = {
        ("deploiement-vm.yml", "packages: write"),  # pousser l'image
        ("publication.yml", "id-token: write"),  # jeton OIDC court, aucune clé longue
    }
    SECRET = re.compile(r"(\.env\b|\.pem\b|\.key\b|\.jks\b|\.keystore\b|\.ssh\b|credentials)", re.I)

    def test_chaque_action_est_figee_par_empreinte_de_commit(self):
        self.assertTrue(WORKFLOWS)
        fautes = []
        for chemin in WORKFLOWS:
            for usage in re.findall(r"^\s*(?:-\s+)?uses:\s*([^\s#]+)", chemin.read_text(encoding="utf-8"), re.M):
                if not (usage.startswith("./") or re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", usage)):
                    fautes.append(f"{chemin.name} : {usage}")
        self.assertEqual(fautes, [])

    def test_droits_en_lecture_par_defaut_et_ecritures_declarees(self):
        for chemin in WORKFLOWS:
            texte = chemin.read_text(encoding="utf-8")
            with self.subTest(chemin.name):
                bloc = re.search(r"(?m)^permissions:\n((?:  .+\n)+)", texte)
                self.assertIsNotNone(bloc, "bloc permissions absent")
                self.assertEqual([ligne for ligne in bloc.group(1).splitlines() if not ligne.endswith(": read")], [])
                self.assertNotIn("write-all", texte)
                ecritures = {(chemin.name, m) for m in re.findall(r"(?m)^\s+([a-z-]+: write)\b", texte)}
                self.assertLessEqual(ecritures, self.ECRITURES_ADMISES)

    def test_aucun_artefact_ne_publie_un_fichier_secret_ni_le_depot_entier(self):
        fautes = []
        for chemin in WORKFLOWS:
            blocs = chemin.read_text(encoding="utf-8").split("actions/upload-artifact@")[1:]
            for bloc in blocs:
                envoi = re.search(r"(?m)^\s+path:\s*(.+)$", bloc).group(1).strip()
                if envoi in {".", "./", "${{ github.workspace }}", "|"} or self.SECRET.search(envoi):
                    fautes.append(f"{chemin.name} : {envoi}")
        self.assertEqual(fautes, [])


class ChaineDeDeploiementTests(SimpleTestCase):
    """DEC-459 : une seule chaîne ; jamais d'image ni de release sans CI verte sur le commit exact."""

    def setUp(self):
        dossier = RACINE / ".github" / "workflows"
        self.deploiement = (dossier / "deploiement-vm.yml").read_text(encoding="utf-8")
        self.ci = (dossier / "ci.yml").read_text(encoding="utf-8")

    def test_release_deploie_et_ne_lance_pas_deux_ci(self):
        self.assertIn("  push:\n    branches: [release]\n", self.deploiement)
        self.assertIn("branches-ignore: [release]", self.ci)
        self.assertNotIn("pull_request", self.deploiement.split("\njobs:")[0])

    def test_image_exige_une_ci_verte(self):
        image = self.deploiement.split("\n  image:\n", 1)[1].split("\n  deployer:\n", 1)[0]
        self.assertIn("needs.ci.result == 'success' || needs.ci-existante.outputs.verte == 'oui'", image)
        self.assertIn("head_sha=$GITHUB_SHA&event=push&status=success", self.deploiement)

    def test_scripts_de_release_ne_recreent_pas_les_dependances(self):
        """« compose run » sans --no-deps recrée base et réseau sous les conteneurs en service (panne du 2026-12-28)."""
        for nom in ("deployer.sh", "sauvegarder.sh", "retour-arriere.sh"):
            texte = (RACINE / "deploy" / "scripts" / nom).read_text(encoding="utf-8")
            for ligne in re.findall(r"compose run .*|\(run .*?\)", texte):
                if "« compose run »" not in ligne and not ligne.startswith("compose run »"):
                    self.assertIn("--no-deps", ligne, nom)
