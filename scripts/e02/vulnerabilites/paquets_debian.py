"""Paquets Debian d'une image face à une copie locale du suivi de sécurité Debian et des flux NVD (rien n'est envoyé).

Usage : python -I paquets_debian.py <debian.json> <dossier_nvd> <paquets.txt> <release> [chargees.txt]
paquets.txt : sortie de `dpkg-query -W -f='${Package} ${source:Package} ${source:Version}\\n'`
chargees.txt : un paquet par ligne (ceux dont une bibliothèque est chargée par l'application).
"""

import collections
import glob
import gzip
import json
import subprocess
import sys

suivi, nvd_dir, paquets, release = sys.argv[1:5]
charges = set(open(sys.argv[5]).read().split()) if len(sys.argv) > 5 else set()
with open(suivi) as f:
    deb = json.load(f)
nvd = {}
for flux in glob.glob(f"{nvd_dir}/*.json.gz"):
    with gzip.open(flux) as f:
        for element in json.load(f)["vulnerabilities"]:
            cve = element["cve"]
            notes = [
                (
                    m.get("type") == "Primary" and m.get("source") == "nvd@nist.gov",
                    m["cvssData"]["baseScore"],
                    m["cvssData"].get("baseSeverity") or m.get("baseSeverity"),
                )
                for cle, liste in cve.get("metrics", {}).items()
                if cle.startswith("cvssMetric")
                for m in liste
            ]
            if notes:  # score du NVD s'il existe, sinon le plus élevé des autres sources
                nvd[cve["id"]] = max([n for n in notes if n[0]] or notes, key=lambda n: n[1])[1:]
sources = {}
with open(paquets) as f:
    for ligne in f:
        binaire, source, version = ligne.split()
        sources.setdefault((source, version), []).append(binaire)


def plus_ancienne(a, b):
    return subprocess.run(["dpkg", "--compare-versions", a, "lt", b], check=False).returncode == 0  # noqa: S603, S607


corrigees, ouvertes = [], []
for (source, version), binaires in sorted(sources.items()):
    for identifiant, avis in deb.get(source, {}).items():
        etat = avis["releases"].get(release)
        if not etat:
            continue
        if etat["status"] == "resolved":
            corrige = etat.get("fixed_version", "0")
            if corrige != "0" and plus_ancienne(version, corrige):
                corrigees.append((source, identifiant, corrige))
        elif etat["status"] == "open" and etat.get("urgency") != "unimportant":
            score, gravite = nvd.get(identifiant, (None, "NON NOTÉE"))
            ouvertes.append((score or 0, gravite, source, identifiant, bool(set(binaires) & charges)))


def compte(liste):
    return dict(collections.Counter(x[1] for x in liste))


chargees = [x for x in ouvertes if x[4]]
print(f"{release} : {len(sources)} paquets sources ; correctifs publiés manquants : {len(corrigees)}")
print(f"ouvertes retenues : {len(ouvertes)} {compte(ouvertes)}")
print(f"dont paquet source d'une bibliothèque chargée : {len(chargees)} {compte(chargees)}")
for score, gravite, source, identifiant, charge in sorted(ouvertes, reverse=True):
    print(f"{score:4} {gravite:9} {source:14} {identifiant:22} {'chargé' if charge else 'non chargé'}")
