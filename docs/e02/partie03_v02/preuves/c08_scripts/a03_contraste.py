# Contraste texte / fond le plus clair (99e centile) sous chaque libellé. Seuil WCAG 1.4.3 : 4,5:1.
import json
import re
import sys

from PIL import Image


def lum(c):
    v = [x / 255 for x in c[:3]]
    v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


pire = {}
ko = 0
for m in json.load(open(sys.argv[1] + "/mesures.json", encoding="utf-8")):
    texte = lum([float(x) for x in re.findall(r"[\d.]+", m["couleur"])][:3])
    fonds = sorted(lum(p) for p in Image.open(m["fichier"]).convert("RGB").getdata())
    fond = fonds[int(len(fonds) * 0.99)]
    r = (max(texte, fond) + 0.05) / (min(texte, fond) + 0.05)
    ko += r < 4.5
    print(f"{m['cas']:<22} {m['texte']:<16} contraste le plus faible {r:5.2f}:1 {'INSUFFISANT' if r < 4.5 else 'ok'}")
print(f"libellés sous 4,5:1 : {ko}")
