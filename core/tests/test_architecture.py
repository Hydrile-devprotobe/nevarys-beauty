"""E02 V02 §1 : cliquet d'architecture. Aucun cycle d'import au chargement ; la dette restante (imports tardifs
réciproques, dans des fonctions) est énumérée et ne peut que diminuer."""

import importlib.util
from pathlib import Path
from unittest import skipUnless

from django.test import SimpleTestCase

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "e02" / "graphe_imports.py"

# Paires encore réciproques par des imports tardifs. Retirer une ligne quand elle est résolue ; ne jamais en ajouter.
DETTE_ADMISE = {
    ("accounts", "operations"),
    ("affiliation", "commissions"),
    ("affiliation", "reservations"),
    ("boxes", "operations"),
    ("campaigns", "media"),
    ("catalog", "media"),
    ("catalog", "orders"),
    ("commissions", "retraits"),
    ("core", "promotions"),
    ("customers", "loyalty"),
    ("customers", "operations"),
    ("giftcards", "orders"),
    ("giftcards", "payments"),
    ("loyalty", "payments"),
    ("loyalty", "promotions"),
    ("messaging", "operations"),
    ("operations", "orders"),
    ("operations", "reservations"),
    ("orders", "payments"),
    ("promotions", "reservations"),
}


@skipUnless(SCRIPT.exists(), "scripts absents (image de conteneur)")
class CliquetDArchitecture(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        spec = importlib.util.spec_from_file_location("graphe_imports", SCRIPT)
        cls.graphe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.graphe)
        cls.chargement, cls.tardif = cls.graphe.graphe()

    def test_aucun_cycle_au_chargement(self):
        self.assertEqual(self.graphe.composantes(set(self.chargement)), [])

    def test_aucune_nouvelle_paire_reciproque(self):
        aretes = set(self.chargement) | set(self.tardif)
        paires = {tuple(sorted(a)) for a in aretes if a[::-1] in aretes}
        self.assertEqual(sorted(paires - DETTE_ADMISE), [], "nouvelle dépendance réciproque entre applications")
        self.assertEqual(sorted(DETTE_ADMISE - paires), [], "paire résolue : la retirer de DETTE_ADMISE")

    def test_le_socle_ne_depend_d_aucun_domaine_au_chargement(self):
        self.assertEqual(sorted(b for a, b in self.chargement if a == "core"), [])
