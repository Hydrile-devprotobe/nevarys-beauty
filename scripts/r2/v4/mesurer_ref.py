"""LOT R2 V04 — mesure les boîtes des objets d'une référence PNG à partir de ses pixels.

    python3 -I scripts/r2/v4/mesurer_ref.py <référence.png> <objets_ref.json> <sortie.csv>

Chaque objet porte une boîte approximative relevée à l'œil et un mode :
  edge : chaque bord est affiné sur le gradient de luminance maximal (±9 px autour de la boîte approximative) ;
  text : boîte serrée des pixels différant du fond local (médiane) de plus de 45 niveaux, boîte élargie de 8 px ;
  est  : estimation visuelle conservée (image, décor, icône) — marquée « estimée ».
La colonne `mesure` distingue MESURÉE et ESTIMÉE ; aucune valeur n'est présentée comme plus précise qu'elle n'est.
"""

import csv
import json
import sys

import numpy as np
from PIL import Image

R = 9


def lum(im):
    a = np.asarray(im.convert("RGB"), dtype=np.float64)
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def bord(g, x0, y0, x1, y1, cote):
    h, w = g.shape
    if cote in ("g", "d"):
        x = x0 if cote == "g" else x1
        ys = slice(max(0, y0 + 6), min(h, y1 - 6))
        lo, hi = max(1, x - R), min(w - 1, x + R)
        prof = g[ys, lo - 1 : hi + 1].mean(0)
        i = np.abs(np.diff(prof)).argmax()
        return lo + i + (1 if cote == "d" else 0)
    y = y0 if cote == "h" else y1
    xs = slice(max(0, x0 + 6), min(w, x1 - 6))
    lo, hi = max(1, y - R), min(h - 1, y + R)
    prof = g[lo - 1 : hi + 1, xs].mean(1)
    i = np.abs(np.diff(prof)).argmax()
    return lo + i + (1 if cote == "b" else 0)


def texte(a, x0, y0, x1, y1):
    m = 8
    X0, Y0, X1, Y1 = max(0, x0 - m), max(0, y0 - m), min(a.shape[1], x1 + m), min(a.shape[0], y1 + m)
    z = a[Y0:Y1, X0:X1]
    fond = np.median(z.reshape(-1, 3), axis=0)
    masque = np.abs(z - fond).max(-1) > 45
    if masque.sum() < 6:
        return None
    ys, xs = np.where(masque)
    return X0 + xs.min(), Y0 + ys.min(), X0 + xs.max() + 1, Y0 + ys.max() + 1


def main(png, objets, sortie):
    im = Image.open(png).convert("RGB")
    a = np.asarray(im, dtype=np.float64)
    g = lum(im)
    out = []
    for o in json.load(open(objets, encoding="utf-8")):
        x0, y0, x1, y1 = o["box"]
        mode, etat = o["snap"], "ESTIMÉE"
        b = (x0, y0, x1, y1)
        if mode == "edge":
            b = (
                bord(g, x0, y0, x1, y1, "g"),
                bord(g, x0, y0, x1, y1, "h"),
                bord(g, x0, y0, x1, y1, "d"),
                bord(g, x0, y0, x1, y1, "b"),
            )
            etat = "MESURÉE"
        elif mode == "text":
            t = texte(a, x0, y0, x1, y1)
            if t:
                b, etat = t, "MESURÉE"
        out.append({**o, "bbox": b, "mesure": etat})
    with open(sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "parent", "libelle", "type", "x", "y", "w", "h", "mesure", "comportement", "asset"])
        for o in out:
            x0, y0, x1, y1 = [int(v) for v in o["bbox"]]
            w.writerow(
                [
                    o["id"],
                    o["parent"],
                    o["libelle"],
                    o["type"],
                    x0,
                    y0,
                    x1 - x0,
                    y1 - y0,
                    o["mesure"],
                    o["comportement"],
                    o.get("asset", ""),
                ]
            )
    with open(sortie.replace(".csv", ".json"), "w", encoding="utf-8") as f:
        json.dump([{**o, "bbox": [int(v) for v in o["bbox"]]} for o in out], f, ensure_ascii=False)
    print(len(out), sum(o["mesure"] == "MESURÉE" for o in out), "mesurées")


if __name__ == "__main__":
    main(*sys.argv[1:4])
