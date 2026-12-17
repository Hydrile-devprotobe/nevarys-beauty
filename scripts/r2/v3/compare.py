"""LOT R2 V03 — comparaison native : référence PNG vs capture (côte à côte, superposition 50 %, diff absolu,
carte d'écarts, SSIM, ΔE00 sur aplats).

    python3 -I scripts/r2/v3/compare.py <référence.png> <capture.png> <dossier de sortie> <ID>

Alignement : coin supérieur gauche, aucune mise à l'échelle ; la capture est recadrée/complétée (fond neutre)
à la taille de la référence.
SSIM : fenêtre uniforme 7×7 sur la luminance (formule de Wang et al. 2004, C1=(0,01·255)², C2=(0,03·255)²),
implémentée avec numpy.
Aucun masque n'est appliqué (diff non masqué). Mesure de travail, pas validation du propriétaire.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def box(a, k=7):
    p = k // 2
    a = np.pad(a, p, mode="reflect")
    c = a.cumsum(0).cumsum(1)
    c = np.pad(c, ((1, 0), (1, 0)))
    h, w = a.shape[0] - 2 * p, a.shape[1] - 2 * p
    return (c[k : k + h, k : k + w] - c[:h, k : k + w] - c[k : k + h, :w] + c[:h, :w]) / (k * k)


def ssim(a, b):
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    ma, mb = box(a), box(b)
    va, vb, cov = box(a * a) - ma * ma, box(b * b) - mb * mb, box(a * b) - ma * mb
    s = ((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2))
    return s


def lab(rgb):
    c = rgb / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m = np.array(
        [[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]]
    )
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def delta_e76(a, b):
    return np.sqrt(((lab(a) - lab(b)) ** 2).sum(-1))


def main(ref, cap, out, ident):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    r = Image.open(ref).convert("RGB")
    c0 = Image.open(cap).convert("RGB")
    c = Image.new("RGB", r.size, (128, 128, 128))
    c.paste(c0.crop((0, 0, *r.size)), (0, 0))
    ra, ca = np.asarray(r, dtype=np.float64), np.asarray(c, dtype=np.float64)
    gl = lambda x: 0.299 * x[..., 0] + 0.587 * x[..., 1] + 0.114 * x[..., 2]  # noqa: E731
    s = ssim(gl(ra), gl(ca))
    diff = np.abs(ra - ca)
    de = delta_e76(ra, ca)
    # côte à côte (réf. | capture), superposition 50 %, diff absolu amplifié, carte d'écarts (ΔE)
    w, h = r.size
    cote = Image.new("RGB", (2 * w + 20, h), "white")
    cote.paste(r, (0, 0))
    cote.paste(c, (w + 20, 0))
    cote.save(out / f"{ident}_cote_a_cote.png")
    Image.blend(r, c, 0.5).save(out / f"{ident}_superposition50.png")
    Image.fromarray(np.clip(diff * 2, 0, 255).astype("uint8")).save(out / f"{ident}_diff_absolu.png")
    t = np.clip(de / 40, 0, 1)
    heat = np.stack([255 * t, 255 * (1 - np.abs(2 * t - 1)), 255 * (1 - t)], -1).astype("uint8")
    Image.fromarray(heat).save(out / f"{ident}_carte_ecarts.png")
    m = {
        "id": ident,
        "ref": str(ref),
        "taille_ref": [w, h],
        "taille_capture": list(c0.size),
        "ssim_moyen": round(float(s.mean()), 4),
        "ecart_couleur_moyen_deltaE76": round(float(de.mean()), 2),
        "part_pixels_deltaE76_sup_10": round(float((de > 10).mean()), 4),
        "part_pixels_diff_sup_32": round(float((diff.max(-1) > 32).mean()), 4),
    }
    (out / f"{ident}_metriques.json").write_text(json.dumps(m, indent=1))
    print(json.dumps(m))


if __name__ == "__main__":
    main(*sys.argv[1:5])
