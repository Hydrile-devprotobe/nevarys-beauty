"""Licences déclarées par chaque paquet Debian de l'image applicative (fichiers copyright de l'image).

Usage : python3 -I debian.py <rootfs extrait> <sortie.csv>
Les champs « License: » du format lisible par machine sont repris tels quels ; un fichier sans ce format est signalé
« texte libre » et renvoie au fichier copyright de l'image.
"""

import collections
import csv
import re
import sys
from pathlib import Path

racine = Path(sys.argv[1])
paquets, courant = [], {}
for ligne in (racine / "var/lib/dpkg/status").read_text("utf-8", errors="replace").splitlines() + [""]:
    if not ligne:
        if courant.get("Status", "").endswith("installed"):
            paquets.append((courant["Package"], courant.get("Version", "")))
        courant = {}
    elif not ligne.startswith(" ") and ":" in ligne:
        cle, _, valeur = ligne.partition(":")
        courant[cle] = valeur.strip()
if not paquets:  # image sans champ Status : un fichier par paquet
    sys.exit("aucun paquet lu")

lignes = []
for nom, version in sorted(paquets):
    f = racine / "usr/share/doc" / nom / "copyright"
    if not f.exists():
        lignes.append(["debian (image applicative)", nom, version, "à vérifier", "fichier copyright absent"])
        continue
    texte = f.read_text("utf-8", errors="replace")
    declarees = []
    for m in re.finditer(r"(?m)^License:[ \t]*(\S[^\n]*)", texte):
        v = m.group(1).strip()
        if v not in declarees:
            declarees.append(v)
    lignes.append(
        [
            "debian (image applicative)",
            nom,
            version,
            " | ".join(declarees) or "texte libre",
            f"usr/share/doc/{nom}/copyright",
        ]
    )

with open(sys.argv[2], "w", newline="", encoding="utf-8-sig") as sortie:
    w = csv.writer(sortie, delimiter=";", lineterminator="\n")
    w.writerow(["ecosysteme", "paquet", "version", "licence", "source"])
    w.writerows(lignes)
print(
    len(lignes),
    "paquets ;",
    dict(collections.Counter("déclarée" if x[3] not in ("texte libre", "à vérifier") else x[3] for x in lignes)),
)
for x in lignes:
    if "AGPL" in x[3] or x[3] == "à vérifier":
        print("   ->", x[1], x[3][:120])
