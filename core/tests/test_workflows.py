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
    autres = [p for d in ("scripts", "deploy") for p in (RACINE / d).rglob("*") if p.is_file()]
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
