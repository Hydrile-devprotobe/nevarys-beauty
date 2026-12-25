"""E02-N : inventaire des licences des dépendances d'exécution (Python et application mobile), sans réseau.

Usage, environnement installé (uv sync, npm ci dans mobile/) : .venv/bin/python scripts/e02/licences.py sortie.csv
Sources : uv.lock et les métadonnées installées ; mobile/package-lock.json (hors développement). Ce relevé est
déclaratif : il reprend la licence annoncée par chaque paquet, sans analyse juridique."""

import csv
import importlib.metadata
import json
import re
import sys
import tomllib
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]


def python():
    verrou = {p["name"]: p for p in tomllib.loads((RACINE / "uv.lock").read_text())["package"]}
    declarees = tomllib.loads((RACINE / "pyproject.toml").read_text())["project"]["dependencies"]
    vus, file = set(), [re.split(r"[\[<>=!~ ;]", d)[0].lower() for d in declarees]
    while file:
        nom = file.pop()
        if nom in vus or nom not in verrou:
            continue
        vus.add(nom)
        file += [d["name"] for d in verrou[nom].get("dependencies", [])]
        for groupe in verrou[nom].get("optional-dependencies", {}).values():
            file += [d["name"] for d in groupe]
    for nom in sorted(vus):
        try:
            meta = importlib.metadata.metadata(nom)
        except importlib.metadata.PackageNotFoundError:
            yield "python", nom, verrou[nom]["version"], "non relevée (paquet non installé sur cette plateforme)"
            continue
        classes = [c.split(" :: ")[-1] for c in meta.get_all("Classifier", []) if c.startswith("License ::")]
        texte = (meta.get("License") or "").strip().split("\n")[0][:60]
        yield "python", nom, verrou[nom]["version"], meta.get("License-Expression") or "; ".join(classes) or texte


def mobile():
    verrou = json.loads((RACINE / "mobile/package-lock.json").read_text())["packages"]
    for chemin, paquet in sorted(verrou.items()):
        if not chemin or paquet.get("dev"):
            continue
        licence = paquet.get("license")
        manifeste = RACINE / "mobile" / chemin / "package.json"
        if not licence and manifeste.is_file():
            licence = json.loads(manifeste.read_text()).get("license")
        if isinstance(licence, dict):
            licence = licence.get("type")
        yield "mobile", chemin.rsplit("node_modules/", 1)[-1], paquet.get("version", ""), licence or "non déclarée"


def main():
    lignes = sorted(set(python()) | set(mobile()))
    with open(sys.argv[1], "w", encoding="utf-8", newline="") as sortie:
        ecrivain = csv.writer(sortie, delimiter=";", lineterminator="\n")
        ecrivain.writerow(["ecosysteme", "paquet", "version", "licence"])
        ecrivain.writerows(lignes)
    a_voir = [ligne for ligne in lignes if re.search(r"GPL|MPL|CC-BY|non |^$", ligne[3])]
    print(f"{len(lignes)} paquets ; à examiner avant diffusion (GPL, MPL, CC-BY, non relevée) : {len(a_voir)}")
    for ligne in a_voir:
        print("  ", " ".join(ligne))


if __name__ == "__main__":
    main()
