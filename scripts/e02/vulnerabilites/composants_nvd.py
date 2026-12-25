"""Composants hors gestionnaire de paquets (CPython, bibliothèques embarquées des roues) : deux croisements.

Usage : python -I composants_nvd.py <dossier_nvd> <debian.json> <composants.txt>
composants.txt : « éditeur:produit version source_debian » par ligne (noms CPE ; « - » sans paquet Debian).

1. CPE des flux NVD : version embarquée dans un intervalle déclaré vulnérable.
2. Suivi Debian, branche sid : version AMONT du correctif postérieure à la version embarquée (ou aucun correctif).

Limites : les entrées NVD non analysées n'ont pas de CPE ; une version Debian peut porter un correctif sans changer de
version amont (faux négatifs) ; aucune analyse d'atteignabilité."""

import glob
import gzip
import json
import re
import sys


def cle(version):
    amont = re.split(r"[-+~]", version.split(":")[-1])[0]
    return [int(x) for x in re.findall(r"\d+", amont)[:4]] + [0] * 4


def concerne(critere, version):
    champs = critere["criteria"].split(":")
    exacte = champs[5]
    if exacte not in ("*", "-"):
        return cle(exacte)[:4] == cle(version)[:4] and champs[6] in ("*", "-")
    bornes = {
        "versionStartIncluding": lambda b: cle(version) >= cle(b),
        "versionStartExcluding": lambda b: cle(version) > cle(b),
        "versionEndIncluding": lambda b: cle(version) <= cle(b),
        "versionEndExcluding": lambda b: cle(version) < cle(b),
    }
    return all(test(critere[nom]) for nom, test in bornes.items() if nom in critere)


def gravite(cve):
    notes = [
        (m.get("source") == "nvd@nist.gov", m["cvssData"]["baseScore"], m["cvssData"].get("baseSeverity", "?"))
        for nom, liste in cve.get("metrics", {}).items()
        if nom in ("cvssMetricV31", "cvssMetricV40", "cvssMetricV30")
        for m in liste
    ]
    return max(notes)[1:] if notes else (0.0, "NON NOTÉE")


composants = {}
with open(sys.argv[3], encoding="utf-8") as f:
    for ligne in f:
        if ligne.strip() and not ligne.startswith("#"):
            nom, version, source = ligne.split()[:3]
            composants[nom] = (version, source)

notes, par_cpe = {}, {nom: set() for nom in composants}
for flux in sorted(glob.glob(f"{sys.argv[1]}/*.json.gz")):
    with gzip.open(flux) as f:
        elements = json.load(f)["vulnerabilities"]
    for element in elements:
        cve = element["cve"]
        if cve.get("vulnStatus") == "Rejected":
            continue
        notes[cve["id"]] = gravite(cve)
        for configuration in cve.get("configurations", []):
            for noeud in configuration.get("nodes", []):
                for c in noeud.get("cpeMatch", []):
                    nom = ":".join(c["criteria"].split(":")[3:5])
                    if c.get("vulnerable") and nom in composants and concerne(c, composants[nom][0]):
                        par_cpe[nom].add(cve["id"])

with open(sys.argv[2], encoding="utf-8") as f:
    debian = json.load(f)

for nom, (version, source) in composants.items():
    posterieures, ouvertes = set(), set()
    for identifiant, avis in debian.get(source, {}).items():
        etat = avis["releases"].get("sid")
        if not etat or etat.get("urgency") == "unimportant":
            continue
        if etat["status"] == "open":
            ouvertes.add(identifiant)
        elif etat["status"] == "resolved" and cle(etat.get("fixed_version", "0"))[:3] > cle(version)[:3]:
            posterieures.add(identifiant)
    groupes = (
        ("NVD/CPE", par_cpe[nom]),
        ("corrigé en amont après", posterieures),
        ("sans correctif (Debian)", ouvertes),
    )
    print(f"{nom} {version} : " + " ; ".join(f"{titre} {len(ids)}" for titre, ids in groupes))
    for titre, ids in groupes:
        for score, niveau, identifiant in sorted(((*notes.get(i, (0.0, "NON NOTÉE")), i) for i in ids), reverse=True):
            if niveau in ("CRITICAL", "HIGH"):
                print(f"    {score:4} {niveau:9} {identifiant:20} {titre}")
