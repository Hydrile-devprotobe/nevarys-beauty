"""LOT R2 V04 — écarts de position/dimension des objets : référence (mesurée) contre rendu.

    python3 -I scripts/r2/v4/ecarts.py <ref_mesures.json> <capture.png> <dom.json> <sortie.csv>

Texte : boîte d'encre mesurée sur la capture avec le MÊME algorithme que sur la référence (mesurer_ref.texte).
Autres objets : boîte DOM de l'élément (data-obj). Seuil de travail : ±2 px sur x, y, w, h. Aucune validation.
"""

import csv
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from mesurer_ref import texte  # noqa: E402


def main(ref_json, capture, dom_json, sortie):
    ref = json.load(open(ref_json, encoding="utf-8"))
    dom = {d["id"]: d for d in json.load(open(dom_json, encoding="utf-8"))}
    a = np.asarray(Image.open(capture).convert("RGB"), dtype=np.float64)
    lignes, ok, total = [], 0, 0
    for o in ref:
        d = dom.get(o["id"])
        rx, ry, rx1, ry1 = o["bbox"]
        if d is None or not d["visible"]:
            lignes.append([o["id"], o["libelle"], o["type"], o["mesure"], "ABSENT", "", "", "", "", ""])
            total += 1
            continue
        methode = "DOM"
        x, y, w, h = d["x"], d["y"], d["w"], d["h"]
        if o["snap"] == "text":
            t = texte(a, rx, ry, rx1, ry1)
            if t:
                x, y, w, h = t[0], t[1], t[2] - t[0], t[3] - t[1]
                methode = "ENCRE"
        dx, dy, dw, dh = x - rx, y - ry, w - (rx1 - rx), h - (ry1 - ry)
        conforme = max(abs(dx), abs(dy), abs(dw), abs(dh)) <= 2
        if o["mesure"] == "MESURÉE":
            total += 1
            ok += conforme
        lignes.append(
            [o["id"], o["libelle"], o["type"], o["mesure"], methode, dx, dy, dw, dh, "OUI" if conforme else "NON"]
        )
    with open(sortie, "w", newline="", encoding="utf-8") as f:
        w_ = csv.writer(f)
        w_.writerow(["id", "libelle", "type", "ref", "methode_rendu", "dx", "dy", "dw", "dh", "dans_2px"])
        w_.writerows(lignes)
    print(f"objets mesurés dans ±2 px : {ok}/{total}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
