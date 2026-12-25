"""Paquets Alpine sans un correctif publié (copie locale de secdb.alpinelinux.org).

secdb ne liste QUE les failles corrigées : les failles ouvertes sans correctif n'y figurent pas.
Usage : python -I paquets_alpine.py <installed> <secdb_main.json> <secdb_community.json>
<installed> : copie de /lib/apk/db/installed."""

import json
import re
import sys

RANGS = {"_alpha": -4, "_beta": -3, "_pre": -2, "_rc": -1, "_git": 1.4, "_p": 1.5}


def cle(version):
    base, _, revision = version.partition("-r")
    morceaux = []
    for m in re.finditer(r"(\d+)|(_alpha|_beta|_pre|_rc|_p|_git)|([a-z])", base):
        if m[1]:
            morceaux.append((2, int(m[1])))
        else:
            morceaux.append((RANGS[m[2]], 0) if m[2] else (1, ord(m[3])))
    return [*morceaux, (0, 0)], int(revision or 0)


installes = {}
with open(sys.argv[1]) as f:
    for bloc in f.read().split("\n\n"):
        champs = dict(ligne.split(":", 1) for ligne in bloc.splitlines() if ":" in ligne)
        if "P" in champs:
            installes[champs.get("o", champs["P"])] = champs["V"]
corrections = {}
for chemin in sys.argv[2:]:
    with open(chemin) as f:
        for paquet in json.load(f)["packages"]:
            corrections.setdefault(paquet["pkg"]["name"], {}).update(paquet["pkg"]["secfixes"])
manquants = [
    (nom, version, corrige, [c.split()[0] for c in ids])
    for nom, version in sorted(installes.items())
    for corrige, ids in corrections.get(nom, {}).items()
    if corrige != "0" and cle(version) < cle(corrige)
]
identifiants = {c for m in manquants for c in m[3]}
print(f"{len(installes)} paquets sources ; {len({m[0] for m in manquants})} sans un correctif publié")
print(f"identifiants : {len(identifiants)}")
for nom, version, corrige, ids in manquants:
    print(f"  {nom} {version} -> {corrige} : {' '.join(ids)}")
