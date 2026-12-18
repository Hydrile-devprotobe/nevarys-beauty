"""Rapports de contraste WCAG sur les captures « texte transparent » produites par contrastes.js (couleurs rendues).

    python3 -I scripts/r2/contrastes.py <dossier>

Pour chaque zone de texte : couleur calculée (alpha et opacité composés) contre les pixels de fond de la zone,
au 5e centile le plus défavorable. Seuil 4,5:1 (3:1 pour le grand texte). Mesure de laboratoire sur des captures :
elle ne remplace pas un contrôle manuel ; les éléments invisibles (opacité nulle) ou réservés aux lecteurs d'écran
sont écartés.
"""

import json
import re
import sys
from pathlib import Path

from PIL import Image


def lin(c):
    c /= 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def lum(rgb):
    return 0.2126 * lin(rgb[0]) + 0.7152 * lin(rgb[1]) + 0.0722 * lin(rgb[2])


def ratio(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def parse(couleur):
    m = [float(x) for x in re.findall(r"[\d.]+", couleur)]
    return m[0], m[1], m[2], (m[3] if len(m) > 3 else 1.0)


def pixels(crop):
    px = list(crop.get_flattened_data()) if hasattr(crop, "get_flattened_data") else list(crop.getdata())
    return px[:: len(px) // 600] if len(px) > 600 else px


def analyser(dossier):
    resume, pires = [], []
    for jf in sorted(dossier.glob("*.json")):
        if jf.name == "resume.json":
            continue
        im = Image.open(jf.with_suffix(".png")).convert("RGB")
        largeur, hauteur = im.size
        zones, bas = 0, []
        for e in json.loads(jf.read_text()):
            x0, y0 = int(max(0, e["x"])), int(max(0, e["y"]))
            x1, y1 = int(min(largeur, e["x"] + e["w"])), int(min(hauteur, e["y"] + e["h"]))
            if x1 - x0 < 2 or y1 - y0 < 2 or e["o"] < 0.05 or "sr-only" in e["cls"]:
                continue
            r, g, b, a = parse(e["c"])
            a *= e["o"]
            valeurs = sorted(
                ratio(tuple(a * f + (1 - a) * fond for f, fond in zip((r, g, b), p, strict=True)), p)
                for p in pixels(im.crop((x0, y0, x1, y1)))
            )
            pire = valeurs[int(len(valeurs) * 0.05)]
            grand = e["fs"] >= 24 or (e["fs"] >= 18.66 and e["fw"] >= 700)
            seuil = 3.0 if grand else 4.5
            zones += 1
            if pire < seuil:
                bas.append(
                    {"texte": e["t"], "ratio": round(pire, 2), "seuil": seuil, "classe": e["cls"], "taille": e["fs"]}
                )
                pires.append((jf.stem, e["t"], round(pire, 2), seuil, e["cls"]))
        resume.append({"page": jf.stem, "zones": zones, "sous_seuil": len(bas), "details": bas[:12]})
    (dossier / "resume.json").write_text(json.dumps(resume, ensure_ascii=False, indent=1))
    return resume, pires


if __name__ == "__main__":
    res, pires = analyser(Path(sys.argv[1]))
    print(f"{sum(r['zones'] for r in res)} zones de texte, {sum(r['sous_seuil'] for r in res)} sous le seuil")
    for p in sorted(pires, key=lambda x: x[2])[:25]:
        print(p)
