"""LOT R2 V04 — assemble les tableaux du dossier de recette B01 à partir des mesures brutes.

    python3 -I scripts/r2/v4/dossier_b01.py <dossier mesures> <png référence> <png capture> <sortie>
Entrées du dossier de mesures : ref_mesures.json, cur/dom.json, cur/ecarts.csv, interactions.json, a11y.json, perf.json.
Aucune valeur n'est saisie à la main hors des libellés de comportement (objets_ref.json) et du registre d'assets.
"""

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from compare import ciede2000, lab  # noqa: E402

# zones où la référence est un aplat (écart-type < 10 vérifié par le script) : x, y, w, h
APLATS = {
    "fond de page, marge gauche (section collections)": (2, 700, 24, 40),
    "fond de page, marge droite (section collections)": (1030, 700, 22, 40),
    "fond de page sous le titre Boutique": (400, 760, 60, 18),
    "fond de page sous la pagination": (4, 1282, 18, 14),
    "fond de page entre grille et bandeaux": (20, 1236, 360, 4),
    "bouton or CTA 1 (bande centrale)": (262, 336, 20, 6),
    "puce active Tout (bande centrale)": (340, 690, 12, 6),
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(mesures, ref_png, cap_png, sortie):
    m, out = Path(mesures), Path(sortie)
    out.mkdir(parents=True, exist_ok=True)
    ref = json.load(open(m / "ref_mesures.json", encoding="utf-8"))
    dom = {d["id"]: d for d in json.load(open(m / "cur" / "dom.json", encoding="utf-8"))}
    ecarts = {r["id"]: r for r in csv.DictReader(open(m / "cur" / "ecarts.csv", encoding="utf-8"))}
    with open(out / "FICHE_OBJETS.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "id",
                "parent",
                "libelle",
                "type",
                "ref_x",
                "ref_y",
                "ref_w",
                "ref_h",
                "ref_mesure",
                "rendu_x",
                "rendu_y",
                "rendu_w",
                "rendu_h",
                "dx",
                "dy",
                "dw",
                "dh",
                "dans_2px",
                "methode_rendu",
                "comportement",
                "asset",
            ]
        )
        for o in ref:
            x0, y0, x1, y1 = o["bbox"]
            d, e = dom.get(o["id"], {}), ecarts.get(o["id"], {})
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
                    d.get("x", ""),
                    d.get("y", ""),
                    d.get("w", ""),
                    d.get("h", ""),
                    e.get("dx", ""),
                    e.get("dy", ""),
                    e.get("dw", ""),
                    e.get("dh", ""),
                    e.get("dans_2px", ""),
                    e.get("methode_rendu", ""),
                    o["comportement"],
                    o.get("asset", ""),
                ]
            )
    # aplats : ΔE00 sur la couleur médiane de chaque zone (référence contre rendu)
    r = np.asarray(Image.open(ref_png).convert("RGB"), dtype=np.float64)
    c = np.asarray(Image.open(cap_png).convert("RGB"), dtype=np.float64)
    lignes = []
    for nom, (x, y, w_, h) in APLATS.items():
        zr, zc = r[y : y + h, x : x + w_], c[y : y + h, x : x + w_]
        sd = float(zr.reshape(-1, 3).std(0).max())
        mr, mc = np.median(zr.reshape(-1, 3), 0), np.median(zc.reshape(-1, 3), 0)
        de = float(ciede2000(lab(mr), lab(mc)))
        lignes.append(
            [
                nom,
                f"{x},{y},{w_},{h}",
                round(sd, 1),
                "x".join(str(int(v)) for v in mr),
                "x".join(str(int(v)) for v in mc),
                round(de, 2),
                "OUI" if de <= 3 else "NON",
            ]
        )
    objets = list(csv.DictReader(open(out / "FICHE_OBJETS.csv", encoding="utf-8")))
    mes = [o for o in objets if o["ref_mesure"] == "MESURÉE"]
    ok = sum(o["dans_2px"] == "OUI" for o in mes)
    glob = json.load(open(m / "cur" / "cmp" / "B01_metriques.json", encoding="utf-8"))
    with open(out / "FIDELITE.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["section", "mesure", "valeur", "seuil_de_travail", "atteint", "commentaire"])
        w.writerow(
            [
                "global",
                "SSIM moyen (7x7, luminance)",
                glob["ssim_moyen"],
                "—",
                "—",
                "SSIM n'est pas un pourcentage de fidélité",
            ]
        )
        w.writerow(
            ["global", "ΔE00 moyen (CIEDE2000)", glob["deltaE00_moyen"], "—", "—", "inclut photos et visuels absents"]
        )
        w.writerow(["global", "ΔE00 médian", glob["deltaE00_median"], "—", "—", ""])
        w.writerow(["global", "part de pixels ΔE00 > 3", glob["part_pixels_deltaE00_sup_3"], "—", "—", ""])
        w.writerow(
            [
                "ancres",
                f"objets mesurés dans ±2 px ({len(mes)} mesurés)",
                f"{ok}/{len(mes)}",
                "±2 px",
                "NON" if ok < len(mes) else "OUI",
                "boîtes DOM ; texte : encre mesurée avec le même algorithme que la référence",
            ]
        )
        for z in lignes:
            w.writerow(
                [
                    "aplat",
                    f"{z[0]} [{z[1]}] sd={z[2]} ref={z[3]} rendu={z[4]}",
                    z[5],
                    "ΔE00 ≤ 3",
                    z[6],
                    "zone de la maquette en aplat",
                ]
            )
    return len(objets), ok, len(mes), lignes


if __name__ == "__main__":
    n, ok, tot, lignes = main(*sys.argv[1:5])
    print(f"{n} objets ; ancres {ok}/{tot} ; aplats : " + ", ".join(f"{z[5]}" for z in lignes))
