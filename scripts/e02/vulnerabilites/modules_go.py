"""Modules d'un binaire Go face à une copie locale de vuln.go.dev/vulndb.zip.

Comparaison de versions seulement : aucune analyse des appels (un avis listé n'est pas forcément atteignable).
Usage : python -I modules_go.py <build-info.txt> <vulndb.zip>   (ex. sortie de `caddy build-info`)"""

import json
import re
import sys
import zipfile


def cle(version):
    base, _, pre = version.removeprefix("go").removeprefix("v").split("+")[0].partition("-")
    nombres = [int(x) for x in re.findall(r"\d+", base)[:3]]
    return nombres + [0] * (3 - len(nombres)), 0 if pre else 1, pre


modules = {}
with open(sys.argv[1]) as f:
    for ligne in f:
        champs = [c for c in ligne.rstrip("\n").split("\t") if c]
        if champs and champs[0] == "go":
            modules["stdlib"] = champs[1]
        elif champs and champs[0] == "dep":
            modules[champs[1]] = champs[2]

avis = {}
with zipfile.ZipFile(sys.argv[2]) as archive:
    for nom in archive.namelist():
        if not re.match(r"ID/GO-.*\.json$", nom):
            continue
        fiche = json.loads(archive.read(nom))
        if fiche.get("withdrawn"):
            continue
        for touche in fiche.get("affected", []):
            module = touche["package"]["name"]
            if module not in modules:
                continue
            installee = cle(modules[module])
            for intervalle in touche.get("ranges", []):
                actif, corrige = False, None
                for evenement in intervalle["events"]:
                    introduit = evenement.get("introduced")
                    if introduit is not None and (introduit == "0" or cle(introduit) <= installee):
                        actif = True
                    if "fixed" in evenement:
                        if cle(evenement["fixed"]) <= installee:
                            actif = False
                        elif actif and corrige is None:
                            corrige = evenement["fixed"]
                if actif:
                    avis[fiche["id"]] = (module, modules[module], corrige, (fiche.get("aliases") or [""])[0])

print(f"{len(modules)} modules ; {len(avis)} avis applicables à la version")
for identifiant, (module, version, corrige, alias) in sorted(avis.items(), key=lambda a: (a[1][0], a[0])):
    print(f"  {module} {version} {identifiant} {alias} corrigé en {corrige or 'aucune version'}")
