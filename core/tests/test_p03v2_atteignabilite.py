"""P03 V02 C09 : contrôle d'atteignabilité des deux avis élevés de libstdc++ (CVE-2026-95619 et CVE-2026-102010)."""

import importlib.util
import shutil
import tempfile
from pathlib import Path
from unittest import skipUnless

from django.test import SimpleTestCase

CHEMIN = Path(__file__).resolve().parents[2] / "scripts/e02/vulnerabilites/atteignabilite_libstdcxx.py"


def module():
    spec = importlib.util.spec_from_file_location("atteignabilite_libstdcxx", CHEMIN)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class SymbolesTests(SimpleTestCase):
    def test_reconnait_les_quatre_formes_de_new_aligne(self):
        sortie = "\n".join(
            f"                 U {s}@GLIBCXX_3.4.21"
            for s in (
                "_ZnwmSt11align_val_t",
                "_ZnamSt11align_val_t",
                "_ZnwmSt11align_val_tRKSt9nothrow_t",
                "_ZnamSt11align_val_tRKSt9nothrow_t",
            )
        )
        self.assertEqual(len(module().news_alignes(sortie)), 4)

    def test_ignore_delete_aligne_et_new_ordinaire(self):
        sortie = "  U _ZdlPvSt11align_val_t\n  U _Znwm\n  U malloc\n"
        self.assertEqual(module().news_alignes(sortie), [])


@skipUnless(shutil.which("nm") and shutil.which("true"), "binutils absents")
class ArbreTests(SimpleTestCase):
    def setUp(self):
        self.racine = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.racine)

    def test_un_arbre_sans_binaire_ne_vaut_pas_controle(self):
        (self.racine / "texte").write_text("__gnu_pbds", "utf-8")
        self.assertEqual(module().controler(self.racine)[0], 2)

    def test_binaire_ordinaire_accepte_puis_binaire_marque_refuse(self):
        shutil.copyfile(shutil.which("true"), self.racine / "ordinaire")
        code, rapport = module().controler(self.racine)
        self.assertEqual(code, 0, rapport)
        (self.racine / "marque").write_bytes((self.racine / "ordinaire").read_bytes() + b"N10__gnu_pbds12insert_errorE")
        code, rapport = module().controler(self.racine)
        self.assertEqual(code, 1, rapport)
        self.assertIn("marque", rapport)
