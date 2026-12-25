"""E02 partie 02 V02 — planches comparatives MAQUETTE / V01 / V02 des 24 écrans.

    python3 scripts/e02/visuel/planches.py <maquettes> <captures V01> <captures V02> <sortie>

Chaque image est montrée en entier, réduite à la même largeur sans recadrage, masque ni retouche ; les hauteurs
différentes restent visibles. La sortie contient aussi empreintes.sha256 (fichiers sources et planches).
"""

import hashlib
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw

LARGEUR, MARGE, TITRE = 720, 16, 34
# Libellés des trois colonnes, remplaçables pour une autre comparaison : PLANCHES_COLONNES="a|b|c".
COLONNES = tuple(os.environ.get("PLANCHES_COLONNES", "MAQUETTE ORIGINALE|V01 (551197c)|V02").split("|"))


def empreinte(chemin):
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


def planche(ident, sources, sortie):
    images = []
    for chemin in sources:
        im = Image.open(chemin).convert("RGB")
        taille = (LARGEUR, round(im.height * LARGEUR / im.width))
        images.append((im.size, im.resize(taille, Image.LANCZOS)))
    largeur = 3 * LARGEUR + 4 * MARGE
    page = Image.new("RGB", (largeur, TITRE + max(i.height for _, i in images) + MARGE), (255, 255, 255))
    dessin = ImageDraw.Draw(page)
    for n, (nom, (natif, im)) in enumerate(zip(COLONNES, images, strict=True)):
        x = MARGE + n * (LARGEUR + MARGE)
        dessin.text((x, 11), f"{ident}  {nom}  {natif[0]}x{natif[1]}", fill=(0, 0, 0))
        page.paste(im, (x, TITRE))
    page.save(sortie, optimize=True)


def main(maquettes, v01, v02, sortie):
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    lignes = []
    identifiants = [
        f"{lettre}{n:02d}" for lettre, total in (("B", 10), ("A", 6), ("W", 8)) for n in range(1, total + 1)
    ]
    for ident in identifiants:
        trouves = sorted(Path(maquettes).rglob(f"{ident}_*.png"))
        if len(trouves) != 1:
            raise SystemExit(f"{ident} : {len(trouves)} maquette(s) trouvée(s)")
        sources = (trouves[0], Path(v01) / f"{ident}.png", Path(v02) / f"{ident}.png")
        cible = sortie / f"{ident}.png"
        planche(ident, sources, cible)
        lignes += [
            f"{empreinte(s)}  {nom}/{ident}.png" for nom, s in zip(("maquette", "v01", "v02"), sources, strict=True)
        ]
        lignes.append(f"{empreinte(cible)}  planche/{ident}.png")
    (sortie / "empreintes.sha256").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    print(f"{len(identifiants)} planches")


if __name__ == "__main__":
    main(*sys.argv[1:5])
