"""LOT R2 V04 — comparaison native : côte à côte, superposition 50 %, diff absolu, carte des écarts, SSIM et ΔE00
(CIEDE2000 réel, Sharma, Wu & Dalal 2005), sans masque.

    python3 -I scripts/r2/v4/compare.py <référence.png> <capture.png> <dossier sortie> <ID> [--autotest]

Méthode : alignement coin supérieur gauche, aucune mise à l'échelle ; capture recadrée / complétée par un gris neutre
à la taille de la référence. Conversion sRGB (D65) -> XYZ -> Lab (illuminant D65 : 0,95047 ; 1 ; 1,08883).
SSIM : luminance Rec.601, fenêtre uniforme 7x7, C1=(0,01·255)², C2=(0,03·255)² (Wang et al. 2004).
numpy ; aucune dépendance supplémentaire. Mesure de travail, jamais une validation du propriétaire.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

M = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])
BLANC = np.array([0.95047, 1.0, 1.08883])


def lab(rgb):
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = c @ M.T / BLANC
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def ciede2000(l1, l2):
    """ΔE00 entre deux tableaux Lab (…,3) ; kL=kC=kH=1."""
    L1, a1, b1 = l1[..., 0], l1[..., 1], l1[..., 2]
    L2, a2, b2 = l2[..., 0], l2[..., 1], l2[..., 2]
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cm = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cm**7 / (Cm**7 + 25**7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    dh = np.where(C1p * C2p == 0, 0, dh)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))
    Lpm, Cpm = (L1 + L2) / 2, (C1p + C2p) / 2
    hs = h1p + h2p
    hm = np.where(np.abs(h1p - h2p) <= 180, hs / 2, np.where(hs < 360, (hs + 360) / 2, (hs - 360) / 2))
    hm = np.where(C1p * C2p == 0, hs, hm)
    T = (
        1
        - 0.17 * np.cos(np.radians(hm - 30))
        + 0.24 * np.cos(np.radians(2 * hm))
        + 0.32 * np.cos(np.radians(3 * hm + 6))
        - 0.20 * np.cos(np.radians(4 * hm - 63))
    )
    dth = 30 * np.exp(-(((hm - 275) / 25) ** 2))
    Rc = 2 * np.sqrt(Cpm**7 / (Cpm**7 + 25**7))
    Sl = 1 + 0.015 * (Lpm - 50) ** 2 / np.sqrt(20 + (Lpm - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cpm, 1 + 0.015 * Cpm * T
    Rt = -np.sin(np.radians(2 * dth)) * Rc
    return np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


def autotest():
    """Vecteurs de test publiés (Sharma et al., table 1) : ΔE00 attendus à 1e-4."""
    cas = [
        ((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425),
        ((50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485), 2.8615),
        ((50.0, 2.8361, -74.0200), (50.0, 0.0, -82.7485), 3.4412),
        ((50.0, -1.3802, -84.2814), (50.0, 0.0, -82.7485), 1.0000),
        ((50.0, 2.5, 0.0), (50.0, 0.0, -2.5), 4.3065),
        ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
        ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082),
    ]
    maxi = 0.0
    for a, b, attendu in cas:
        v = float(ciede2000(np.array(a), np.array(b)))
        maxi = max(maxi, abs(v - attendu))
    return maxi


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
    return ((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2))


def preparer(ref, cap):
    r = Image.open(ref).convert("RGB")
    c0 = Image.open(cap).convert("RGB")
    c = Image.new("RGB", r.size, (128, 128, 128))
    c.paste(c0.crop((0, 0, *r.size)), (0, 0))
    return r, c0, c


def main(ref, cap, out, ident):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    r, c0, c = preparer(ref, cap)
    ra, ca = np.asarray(r, dtype=np.float64), np.asarray(c, dtype=np.float64)
    gl = lambda x: 0.299 * x[..., 0] + 0.587 * x[..., 1] + 0.114 * x[..., 2]  # noqa: E731
    s = ssim(gl(ra), gl(ca))
    diff = np.abs(ra - ca)
    de = ciede2000(lab(ra), lab(ca))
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
        "taille_ref": [w, h],
        "taille_capture": list(c0.size),
        "ssim_moyen": round(float(s.mean()), 4),
        "deltaE00_moyen": round(float(de.mean()), 2),
        "deltaE00_median": round(float(np.median(de)), 2),
        "part_pixels_deltaE00_sup_3": round(float((de > 3).mean()), 4),
        "part_pixels_deltaE00_sup_10": round(float((de > 10).mean()), 4),
        "methode": "CIEDE2000 (Sharma 2005) ; SSIM 7x7 luminance Rec.601 ; sans masque ; coin sup. gauche",
    }
    (out / f"{ident}_metriques.json").write_text(json.dumps(m, indent=1, ensure_ascii=False))
    print(json.dumps(m, ensure_ascii=False))


if __name__ == "__main__":
    if "--autotest" in sys.argv:
        e = autotest()
        print(f"écart max aux vecteurs de Sharma : {e:.2e}")
        sys.exit(0 if e < 1e-3 else 1)
    main(*sys.argv[1:5])
