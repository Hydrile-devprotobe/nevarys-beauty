"""E02-N N05 : tout CSV des livrables se lit avec un lecteur standard (un tableau, des lignes de même largeur)."""

import csv
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


def lignes_fautives(chemin):
    texte = chemin.read_text(encoding="utf-8-sig")
    premiere = texte.split("\n", 1)[0]
    separateur = ";" if premiere.count(";") > premiere.count(",") else ","
    lignes = list(csv.reader(texte.splitlines(keepends=True), delimiter=separateur, strict=True))
    return [i for i, ligne in enumerate(lignes, 1) if ligne and len(ligne) != len(lignes[0])]


class CsvDesLivrables(SimpleTestCase):
    def test_tous_les_csv_sont_bien_formes(self):
        fichiers = sorted(Path(settings.BASE_DIR, "docs").rglob("*.csv"))
        if not fichiers:
            self.skipTest("docs absents de cette copie")
        fautifs = {str(f.relative_to(settings.BASE_DIR)): lignes_fautives(f)[:3] for f in fichiers}
        self.assertEqual({f: n for f, n in fautifs.items() if n}, {})
