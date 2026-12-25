"""P03 V02 C07 — verdict des budgets de performance : chaque passage compte, rien d'absent n'est un succès.

Le verdict est une fonction pure (scripts/e02/visuel/verdict.js) exécutée ici par Node, avec des passages fabriqués : un
dépassement placé seulement au deuxième ou au dernier passage doit faire échouer l'écran.
"""

import json
import shutil
import subprocess
from pathlib import Path

from django.test import SimpleTestCase

VISUEL = Path(__file__).resolve().parents[2] / "scripts" / "e02" / "visuel"
SEUILS = {"css": 35, "js": 40, "polices": 60, "total": 300}
SEUILS_TBT = {**SEUILS, "tbt": 200, "cls": 0.1}
LANCEUR = (
    "const {evaluer} = require(process.argv[1]); const e = JSON.parse(process.argv[2]);"
    "console.log(JSON.stringify(evaluer(e.passages, e.seuils, e.options)));"
)


LANCEUR_KIO = "const {kio} = require(process.argv[1]); console.log(JSON.stringify(kio(JSON.parse(process.argv[2]))))"


def kio(*octets):
    """Somme des requêtes telle que budgets.js la calcule (verdict.kio)."""
    sortie = subprocess.run(  # noqa: S603 — chemin et arguments fixés par le test
        [shutil.which("node"), "-e", LANCEUR_KIO, str(VISUEL / "verdict.js"), json.dumps([{"o": o} for o in octets])],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    return json.loads(sortie.stdout)


def passage(**ecarts):
    return {
        "html": 8.0,
        "css": 30.0,
        "js": 12.0,
        "polices": 55.0,
        "images": 90.0,
        "total": 195.0,
        "fcp": 120,
        "lcp": 200,
        "cls": 0.0,
        "tbt": 0,
        "incompletes": [],
        **ecarts,
    }


class VerdictBudgetsTests(SimpleTestCase):
    def evaluer(self, passages, seuils=SEUILS, attendus=3, surcouche=False):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js est requis pour ce contrôle")
        entree = {
            "passages": passages,
            "seuils": seuils,
            "options": {"attendus": attendus, "surcouche": surcouche},
        }
        sortie = subprocess.run(  # noqa: S603 — chemin et arguments fixés par le test
            [node, "-e", LANCEUR, str(VISUEL / "verdict.js"), json.dumps(entree)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(sortie.returncode, 0, sortie.stderr)
        return json.loads(sortie.stdout)

    def assert_refus(self, verdict, depasse=(), motif=None):
        self.assertFalse(verdict["conforme"], verdict)
        self.assertEqual(verdict["depasse"], list(depasse), verdict)
        if motif:
            self.assertTrue(any(motif in m for m in verdict["bloque"]), verdict)

    def test_trois_passages_conformes(self):
        verdict = self.evaluer([passage(), passage(), passage()])
        self.assertEqual(verdict, {"conforme": True, "depasse": [], "bloque": []})

    def test_depassement_au_deuxieme_passage_seulement(self):
        verdict = self.evaluer([passage(), passage(polices=62.3), passage()])
        self.assert_refus(verdict, depasse=["polices"])

    def test_depassement_au_dernier_passage_seulement(self):
        verdict = self.evaluer([passage(), passage(), passage(total=300.1)])
        self.assert_refus(verdict, depasse=["total"])

    def test_surcouche_hors_budget_au_deuxieme_passage(self):
        ok = {"html": 9.0, "css": 30.0, "js": 12.0, "polices": 55.0, "total": 200.0}
        passages = [passage(surcouche=ok), passage(surcouche={**ok, "js": 41.0}), passage(surcouche=ok)]
        self.assert_refus(self.evaluer(passages, surcouche=True), depasse=["js"])

    def test_surcouche_attendue_mais_absente(self):
        ok = {"html": 9.0, "css": 30.0, "js": 12.0, "polices": 55.0, "total": 200.0}
        passages = [passage(surcouche=ok), passage(surcouche=ok), passage()]
        self.assert_refus(self.evaluer(passages, surcouche=True), motif="surcouche")

    def test_passage_manquant(self):
        self.assert_refus(self.evaluer([passage(), passage()]), motif="absent")

    def test_passage_en_erreur(self):
        verdict = self.evaluer([passage(), {"erreur": "navigation expirée"}, passage()])
        self.assert_refus(verdict, motif="navigation expirée")

    def test_ressource_non_terminee(self):
        verdict = self.evaluer([passage(), passage(), passage(incompletes=["police.woff2"])])
        self.assert_refus(verdict, motif="police.woff2")

    def test_mesure_absente_ou_nulle(self):
        for ecart, seuils in (
            ({"polices": None}, SEUILS),
            ({"html": 0}, SEUILS),
            ({"fcp": 0}, SEUILS_TBT),
            ({"lcp": 0}, {**SEUILS, "lcp": 4000}),
        ):
            with self.subTest(ecart=ecart):
                self.assert_refus(
                    self.evaluer([passage(), passage(**ecart), passage()], seuils=seuils), motif="passage 2"
                )

    def test_temps_un_passage_lent_suffit_a_refuser(self):
        verdict = self.evaluer([passage(), passage(tbt=260), passage()], seuils=SEUILS_TBT)
        self.assert_refus(verdict, depasse=["tbt"])

    def test_le_script_de_mesure_utilise_ce_verdict(self):
        source = (VISUEL / "budgets.js").read_text(encoding="utf-8")
        self.assertIn("require('./verdict.js')", source)
        self.assertNotIn("Object.entries(SEUILS).filter", source)

    def test_le_budget_se_compare_a_l_octet_pres(self):
        """61 440 octets font 60 Kio : un seul octet de plus doit échouer, sans arrondi avant la comparaison."""
        self.assertTrue(self.evaluer([passage(polices=kio(30000, 31440))] * 3)["conforme"])
        self.assert_refus(self.evaluer([passage(polices=kio(30000, 31441))] * 3), depasse=["polices"])

    def test_la_mesure_passe_par_ce_calcul_sans_arrondi(self):
        source = (VISUEL / "budgets.js").read_text(encoding="utf-8")
        self.assertIn("const somme = (f) => kio(", source)
        self.assertNotIn("toFixed", source)
