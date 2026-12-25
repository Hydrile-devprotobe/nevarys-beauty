"""P03 V02 C06 — distributeur d'alertes d'exploitation : déclenchement, déduplication, échec d'envoi, reprise,
rappel, acquittement et résolution, avec un destinataire fictif. Le script tourne sur la VM (bibliothèque standard)."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

SCRIPT = Path(settings.BASE_DIR) / "deploy" / "scripts" / "alertes.py"


class Distributeur(SimpleTestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.racine = Path(dossier.name)
        self.boite = self.racine / "boite.jsonl"
        self.panne = self.racine / "panne"
        envoi = self.racine / "envoi.sh"
        # Destinataire fictif : ajoute le message reçu à une boîte, sauf si la panne simulée est active.
        envoi.write_text(
            f'#!/bin/sh\n[ ! -e "{self.panne}" ] || exit 1\ncat >> "{self.boite}"\necho >> "{self.boite}"\n'
        )
        envoi.chmod(0o755)
        self.env = {
            "PATH": os.environ["PATH"],
            "NEVARYS_ETAT": str(self.racine / "etat"),
            "NEVARYS_ALERTE_COMMANDE": str(envoi),
            "NEVARYS_ALERTE_DESTINATAIRE": "astreinte-fictive",
            "NEVARYS_ALERTE_ESCALADE": "direction-fictive",
            "NEVARYS_ALERTE_RENOTIFIER_MIN": "30",
        }

    def lancer(self, *arguments, **env):
        resultat = subprocess.run(
            [sys.executable, "-I", str(SCRIPT), *arguments],
            env={**self.env, **env},
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(resultat.returncode, 0, resultat.stderr)
        return resultat.stdout

    def recus(self):
        if not self.boite.exists():
            return []
        return [json.loads(ligne) for ligne in self.boite.read_text().splitlines() if ligne.strip()]

    def ouvertes(self):
        return json.loads(self.lancer("etat"))

    def journal(self):
        lignes = (Path(self.env["NEVARYS_ETAT"]) / "alertes" / "journal.jsonl").read_text().splitlines()
        return [json.loads(ligne) for ligne in lignes]

    def test_une_alerte_est_envoyee_une_fois_puis_dedupliquee(self):
        self.lancer("signaler", "base", "critique", "base injoignable")
        self.lancer("signaler", "base", "critique", "base injoignable")

        [message] = self.recus()
        self.assertEqual(message["type"], "alerte")
        self.assertEqual(message["destinataire"], "astreinte-fictive")
        self.assertRegex(message["ouverte_le"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(self.ouvertes()[0]["occurrences"], 2)

    def test_un_envoi_en_echec_est_repris(self):
        self.panne.touch()
        self.lancer("signaler", "disque", "elevee", "disque à 90 %")
        self.assertEqual(self.recus(), [])
        self.assertIsNone(self.ouvertes()[0]["envoyee_le"])

        self.panne.unlink()
        self.lancer("relancer")

        self.assertEqual([m["cle"] for m in self.recus()], ["disque"])
        self.assertEqual([e["evenement"] for e in self.journal()], ["signalee", "echec_envoi", "envoyee"])

    def test_sans_acquittement_rappel_a_l_escalade_apres_le_delai(self):
        self.lancer("signaler", "base", "critique", "base injoignable")
        self.lancer("relancer")
        self.assertEqual(len(self.recus()), 1)

        self.lancer("relancer", NEVARYS_ALERTE_RENOTIFIER_MIN="0")

        rappel = self.recus()[-1]
        self.assertEqual((rappel["type"], rappel["destinataire"]), ("rappel", "direction-fictive"))

    def test_une_alerte_acquittee_n_est_plus_rappelee(self):
        self.lancer("signaler", "base", "critique", "base injoignable")
        self.lancer("acquitter", "base", "gardien-fictif")

        self.lancer("relancer", NEVARYS_ALERTE_RENOTIFIER_MIN="0")

        self.assertEqual(len(self.recus()), 1)
        self.assertEqual(self.ouvertes()[0]["acquittee_par"], "gardien-fictif")

    def test_la_resolution_est_annoncee_et_ferme_l_alerte(self):
        self.lancer("signaler", "base", "critique", "base injoignable")
        self.lancer("resoudre", "base")
        self.lancer("resoudre", "base")  # déjà fermée : sans effet

        self.assertEqual([m["type"] for m in self.recus()], ["alerte", "resolution"])
        self.assertEqual(self.ouvertes(), [])
        self.lancer("signaler", "base", "critique", "base injoignable")
        self.assertEqual(self.recus()[-1]["type"], "alerte")

    def test_aucune_donnee_personnelle_ne_sort_ni_n_est_conservee(self):
        self.lancer("signaler", "x", "elevee", "échec pour cliente@exemple.test, +237699000001, depuis 203.0.113.9")

        texte = self.boite.read_text() + (Path(self.env["NEVARYS_ETAT"]) / "alertes" / "journal.jsonl").read_text()
        for interdit in ("cliente@exemple.test", "699000001", "203.0.113.9"):
            self.assertNotIn(interdit, texte)

    def test_acces_restreint_aux_fichiers_d_alerte(self):
        self.lancer("signaler", "base", "critique", "base injoignable")

        dossier = Path(self.env["NEVARYS_ETAT"]) / "alertes"
        self.assertEqual(dossier.stat().st_mode & 0o077, 0)
        for fichier in dossier.iterdir():
            self.assertEqual(fichier.stat().st_mode & 0o077, 0, fichier.name)

    def test_sans_canal_configure_l_alerte_reste_en_attente_et_signalee(self):
        sortie = self.lancer("signaler", "base", "critique", "base injoignable", NEVARYS_ALERTE_COMMANDE="")

        self.assertIn("non transmise", sortie)
        self.assertIsNone(self.ouvertes()[0]["envoyee_le"])

    def test_signalements_concurrents_un_seul_envoi(self):
        processus = [
            subprocess.Popen(
                [sys.executable, "-I", str(SCRIPT), "signaler", "base", "critique", "base injoignable"],
                env=self.env,
                stdout=subprocess.DEVNULL,
            )
            for _ in range(6)
        ]
        for p in processus:
            self.assertEqual(p.wait(timeout=60), 0)

        self.assertEqual(len(self.recus()), 1)
        self.assertEqual(self.ouvertes()[0]["occurrences"], 6)
