"""LOT R2 V03 — extraction REPRODUCTIBLE des éléments décoratifs sans texte depuis les maquettes contractuelles.

    python3 -I scripts/r2/v3/assets.py <dossier 01_MAQUETTES_CONTRACTUELLES> <dossier de sortie static/v3>
    <registre.csv>

Chaque entrée = (nom, ID de maquette, boîte x0,y0,x1,y1 en pixels natifs). Aucun texte ni donnée métier n'est
visé ; les images
d'ambiance (portrait, scène, fleur, cristal) viennent des maquettes fournies par le propriétaire : droits
d'exploitation à confirmer par lui.
Les PNG sources restent hors dépôt et hors statiques.
"""

import csv
import sys
from pathlib import Path

from PIL import Image

BOITES = {
    # nom : (id, (x0, y0, x1, y1))
    "b01-modele": ("B01", (0, 62, 245, 480)),
    "b01-scene": ("B01", (655, 60, 1055, 430)),
    "b01-elixirs": ("B01", (440, 492, 630, 646)),
    "b01-soin": ("B01", (800, 492, 1020, 646)),
    "b01-concierge": ("B01", (25, 1302, 205, 1472)),
    "b01-privilege": ("B01", (545, 1340, 735, 1474)),
    "b02-modele": ("B02", (680, 92, 1224, 300)),
    "b02-lotus": ("B02", (0, 1118, 185, 1262)),
    "b02-bokeh": ("B02", (0, 130, 60, 300)),
    "w01-cadenas": ("W01", (520, 232, 870, 620)),
    "w02-trophee": ("W02", (0, 520, 292, 830)),
    "w02-globe": ("W02", (850, 66, 1410, 250)),
}


def trouver(dossier, ident):
    return next(p for p in Path(dossier).rglob("*.png") if p.name.startswith(ident + "_"))


def main(dossier, sortie, registre):
    out = Path(sortie)
    out.mkdir(parents=True, exist_ok=True)
    lignes = [["fichier", "maquette", "boite_px", "dimensions", "octets", "source", "droits"]]
    for nom, (ident, boite) in BOITES.items():
        im = Image.open(trouver(dossier, ident)).convert("RGB").crop(boite)
        f = out / f"{nom}.webp"
        im.save(f, "WEBP", quality=88, method=6)
        lignes.append(
            [
                f.name,
                ident,
                str(boite),
                f"{im.width}x{im.height}",
                f.stat().st_size,
                "maquette contractuelle V03 (aplatie)",
                "propriétaire : à confirmer",
            ]
        )
    with open(registre, "w", newline="", encoding="utf-8-sig") as fh:
        csv.writer(fh, delimiter=";").writerows(lignes)
    print(len(lignes) - 1, "assets")


if __name__ == "__main__":
    main(*sys.argv[1:4])
