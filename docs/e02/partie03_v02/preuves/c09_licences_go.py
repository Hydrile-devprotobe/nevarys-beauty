"""Licence de chaque module Go compilé dans le serveur web, lue dans le fichier de licence du module.

Usage : python3 -I classer.py <modules.txt> <sortie.csv>
Classement par formules caractéristiques du texte ; ce qui n'est pas reconnu reste « à vérifier ».
"""

import collections
import csv
import re
import sys
from pathlib import Path


def classer(texte):
    t = " ".join(texte.split())
    trouvees = []
    if "Apache License" in t and "Version 2.0" in t:
        trouvees.append("Apache-2.0")
    if "Permission is hereby granted, free of charge" in t:
        trouvees.append("MIT")
    if "Redistribution and use in source and binary forms" in t:
        trouvees.append(
            "BSD-3-Clause" if re.search(r"Neither the name|names? of .{0,80} may (not )?be used", t) else "BSD-2-Clause"
        )
    if re.search(r"Permission to use, copy, modify, and(/or)? distribute this software", t):
        trouvees.append("ISC")
    if "Mozilla Public License" in t and "2.0" in t:
        trouvees.append("MPL-2.0")
    if "GNU AFFERO GENERAL PUBLIC LICENSE" in t:
        trouvees.append("AGPL")
    elif "GNU LESSER GENERAL PUBLIC LICENSE" in t:
        trouvees.append("LGPL")
    elif "GNU GENERAL PUBLIC LICENSE" in t and "Mozilla Public License" not in t:
        trouvees.append("GPL")
    if "CC0 1.0" in t:
        trouvees.append("CC0-1.0")
    return trouvees


lignes = []
for ligne in Path(sys.argv[1]).read_text("utf-8").splitlines():
    nom, version, dossier = ligne.split("|")
    if not version:  # le module principal : le nôtre
        continue
    fichiers = sorted(
        p for p in Path(dossier).iterdir() if p.is_file() and re.match(r"(?i)^(licen[cs]e|copying)", p.name)
    )
    licences = []
    for f in fichiers:
        licences += [x for x in classer(f.read_text("utf-8", errors="replace")) if x not in licences]
    lignes.append(
        [
            "go (serveur web Caddy)",
            nom,
            version,
            " ; ".join(licences) or "à vérifier",
            " ; ".join(f.name for f in fichiers) or "aucun fichier de licence",
        ]
    )

with open(sys.argv[2], "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";", lineterminator="\n")
    w.writerow(["ecosysteme", "paquet", "version", "licence", "fichiers_lus"])
    w.writerows(lignes)
print(len(lignes), "modules")
for k, v in collections.Counter(x[3] for x in lignes).most_common():
    print(f"{v:4d}  {k}")
for x in lignes:
    if re.search(r"GPL|à vérifier|MPL", x[3]):
        print("   ->", x[1], x[2], x[3], "|", x[4])
