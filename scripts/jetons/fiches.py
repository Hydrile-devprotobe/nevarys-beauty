"""Écrit docs/e02/partie02_v01/COMPOSANTS.csv depuis core/composants.py (une fiche par composant)."""

import csv
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))
from core.composants import REGISTRE  # noqa: E402

CIBLE = RACINE / "docs/e02/partie02_v01/COMPOSANTS.csv"
ENTETE = ("cle", "nom", "usage", "clavier_et_annonce", "equivalent_mobile", "etats_au_catalogue")


def lignes():
    return [ENTETE, *((c.cle, c.nom, c.usage, c.clavier, c.mobile, ", ".join(c.etats)) for c in REGISTRE)]


if __name__ == "__main__":
    with open(CIBLE, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, delimiter=";", lineterminator="\n").writerows(lignes())
    print(f"{len(REGISTRE)} fiches")
