"""E02 partie 02 — mesure des 24 écrans contre les maquettes contractuelles (réutilise scripts/r2/v4/compare.py).

    python3 scripts/e02/visuel/mesurer.py <dossier des 24 PNG> <dossier captures> <sortie> [--images] [--ids B01,W02]

Métriques, sans masque sauf fichier masques.json documenté :
- SSIM natif et ΔE00 moyen natif (mêmes définitions que R2 V04) ;
- composition : SSIM et ΔE00 après réduction par blocs de 16 px (masses, fonds et lumière, sans le détail du texte et
  des photographies de produits, qui sont des données réelles différentes de celles de la maquette) ;
- zones : recouvrement (IoU) entre chaque zone relevée sur le PNG (zones.json) et la zone mesurée dans la page.
Mesure de travail reproductible ; jamais une validation du propriétaire.
"""

import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "r2" / "v4"))
import compare  # noqa: E402

ICI = Path(__file__).resolve().parent


def lire(p):
    return json.loads(p.read_text()) if p.exists() else {}


def reference(dossier, ident):
    trouves = sorted(Path(dossier).rglob(f"{ident}_*.png"))
    if len(trouves) != 1:
        raise SystemExit(f"{ident} : {len(trouves)} maquette(s) trouvée(s)")
    return trouves[0]


def blocs(a, k=16):
    h, w = a.shape[0] // k * k, a.shape[1] // k * k
    return a[:h, :w].reshape(h // k, k, w // k, k, 3).mean(axis=(1, 3))


def iou(a, b):
    x = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    y = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    union = a[2] * a[3] + b[2] * b[3] - x * y
    return x * y / union if union else 0.0


def mesurer(args):
    ident, ref, cap, sortie, images, zones, masques, capture = args
    r, c0, c = compare.preparer(ref, cap)
    ra, ca = np.asarray(r, dtype=np.float64), np.asarray(c, dtype=np.float64).copy()
    for m in masques:  # zone dynamique documentée : neutralisée dans la capture ET signalée dans la mesure
        x, y, larg, haut = m["boite"]
        ca[y : y + haut, x : x + larg] = ra[y : y + haut, x : x + larg]
    gris = lambda x: 0.299 * x[..., 0] + 0.587 * x[..., 1] + 0.114 * x[..., 2]  # noqa: E731
    rb, cb = blocs(ra), blocs(ca)
    res = {
        "id": ident,
        "ssim": round(float(compare.ssim(gris(ra), gris(ca)).mean()), 4),
        "de00": round(float(compare.ciede2000(compare.lab(ra), compare.lab(ca)).mean()), 2),
        "ssim_composition": round(float(compare.ssim(gris(rb), gris(cb)).mean()), 4),
        "de00_composition": round(float(compare.ciede2000(compare.lab(rb), compare.lab(cb)).mean()), 2),
        "masques": len(masques),
    }
    mesurees = {z["nom"]: z for z in capture.get("zones", [])}
    detail = []
    for z in zones:
        m = mesurees.get(z["nom"], {"absent": True})
        v = 0.0 if m.get("absent") else iou(z["boite"], (m["x"], m["y"], m["l"], m["h"]))
        detail.append({"nom": z["nom"], "iou": round(v, 3), "absent": bool(m.get("absent"))})
    if detail:
        v = [d["iou"] for d in detail]
        res |= {
            "zones": len(detail),
            "zones_presentes": sum(not d["absent"] for d in detail),
            "iou_median": round(float(np.median(v)), 3),
            "zones_iou_05": sum(x >= 0.5 for x in v),
            "detail": detail,
        }
    if images:
        compare.main(ref, cap, Path(sortie) / ident, ident)
    return res


def main():
    pos = [a for a in sys.argv[1:] if not a.startswith("--")]
    refs, caps, sortie = pos[:3]
    ids = pos[3].split(",") if len(pos) > 3 else None
    ecrans = lire(ICI / "ecrans.json")
    masques = lire(ICI / "masques.json")
    captures = {c["id"]: c for c in lire(Path(caps) / "captures.json") or []}
    Path(sortie).mkdir(parents=True, exist_ok=True)
    travaux = [
        (i, str(reference(refs, i)), str(Path(caps) / f"{i}.png"), sortie, "--images" in sys.argv, e.get("zones", []),
         masques.get(i, []), captures.get(i, {}))
        for i, e in ecrans.items()
        if (not ids or i in ids) and (Path(caps) / f"{i}.png").exists()
    ]  # fmt: skip
    with ProcessPoolExecutor(3) as pool:
        res = sorted(pool.map(mesurer, travaux), key=lambda r: r["id"])
    (Path(sortie) / "mesures.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    champs = ["id", "ssim", "de00", "ssim_composition", "de00_composition", "zones", "zones_presentes", "iou_median"]
    champs += ["zones_iou_05", "masques"]
    with open(Path(sortie) / "mesures.csv", "w", newline="") as f:
        w = csv.DictWriter(f, champs, extrasaction="ignore", delimiter=";")
        w.writeheader()
        w.writerows(res)
    for r in res:
        print(" ".join(f"{k}={r[k]}" for k in champs if k in r))
        if "--detail" in sys.argv:
            print("   ", " | ".join(f"{d['nom']} {'ABSENT' if d['absent'] else d['iou']}" for d in r.get("detail", [])))


if __name__ == "__main__":
    main()
