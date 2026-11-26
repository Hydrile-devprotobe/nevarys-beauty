"""Synthèse d'un audit responsive (sortie JSON de audit.js).

python3 scripts/responsive/synth.py var/responsive/apres.json
"""

import collections
import json
import sys


def largeur(vp):
    return int(vp.split("x")[0])


def regrouper(mesures, cle, tronque):
    groupes = collections.defaultdict(set)
    for m in mesures:
        for valeur in m.get(cle, []):
            groupes[(m["page"], valeur[:tronque])].add(m["vp"])
    return sorted(groupes.items())


def main(chemin):
    mesures = json.load(open(chemin, encoding="utf-8"))
    echecs = [m for m in mesures if "echec" in m]
    print(f"mesures {len(mesures)}, échecs de chargement {len(echecs)}")
    statuts = collections.Counter((m["page"], m.get("statut")) for m in mesures if m.get("statut") not in (200, None))
    print("statuts non 200 :", dict(statuts))

    print("\n== Débordement horizontal du document (> 1 px)")
    for m in mesures:
        if m.get("debordementDocument", 0) > 1:
            print(f"  {m['page']:28} {m['vp']:10} +{m['debordementDocument']} px", m["debord"][:3])

    print("\n== Éléments hors écran (hors zone défilante)")
    for m in mesures:
        if m.get("nbDebord", 0) and m.get("debordementDocument", 0) <= 1:
            print(f"  {m['page']:28} {m['vp']:10}", m["debord"][:2])

    for titre, cle, tronque in [
        ("Cibles < 24 px (WCAG 2.5.8)", "petites24", 70),
        ("Éléments interactifs masqués", "masques", 110),
        ("Texte coupé sans ellipse", "coupes", 90),
        ("Erreurs JavaScript", "erreursJS", 120),
        ("Zones à défilement horizontal localisé (information)", "defileurs", 70),
    ]:
        print(f"\n== {titre}")
        for (page, valeur), vps in regrouper(mesures, cle, tronque):
            print(f"  {page:26} {valeur} [{len(vps)} viewports, dès {min(vps, key=largeur)}]")

    print("\n== Cibles de 24 à 44 px sous 1024 px (maximum par page)")
    maxima = collections.defaultdict(int)
    for m in mesures:
        if largeur(m["vp"]) < 1024:
            maxima[m["page"]] = max(maxima[m["page"]], m.get("nb44", 0))
    for page, n in sorted(maxima.items()):
        if n:
            print(f"  {page:28} {n}")


if __name__ == "__main__":
    main(sys.argv[1])
