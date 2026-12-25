"""Écart pixel à pixel entre deux séries de captures. Usage : python3 ecart_pixels.py <avant> <après> [seuil %]
Un pixel est compté « changé » si un canal varie de plus de 2 niveaux sur 255 (bruit de rastérisation)."""

import sys
from pathlib import Path

import numpy as np
from PIL import Image

avant, apres = Path(sys.argv[1]), Path(sys.argv[2])
seuil = float(sys.argv[3]) if len(sys.argv) > 3 else 0.1
echecs = 0
captures = sorted(avant.glob("*.png"))
if not captures:
    sys.exit(f"aucune capture dans {avant} : rien n'a été comparé")
for a in captures:
    b = apres / a.name
    if not b.exists():
        print(a.stem, "absent")
        echecs += 1
        continue
    x, y = (np.asarray(Image.open(f).convert("RGB")).astype(int) for f in (a, b))
    if x.shape != y.shape:
        print(a.stem, "dimensions", x.shape, y.shape)
        echecs += 1
        continue
    d = np.abs(x - y).max(axis=2) > 2
    part = 100 * d.mean()
    zone = ""
    if d.any():
        ly, lx = np.where(d)
        zone = f" zone x={lx.min()}-{lx.max()} y={ly.min()}-{ly.max()}"
    echecs += part > seuil
    print(f"{a.stem} {part:.4f} %{' > seuil' if part > seuil else ''}{zone}")
print(f"écrans au-delà de {seuil} % : {echecs}")
sys.exit(bool(echecs))
