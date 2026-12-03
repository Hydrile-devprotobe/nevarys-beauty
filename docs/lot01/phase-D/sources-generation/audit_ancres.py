"""Audit des liens des maquettes : classe chaque href (navigation réelle, simulation, contact indisponible, externe)."""

import csv
import re
import sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2] / "phase-C" / "maquettes"
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "ANCRES_REGISTRE.csv"


def classer(fichier, href, ids):
    if href.startswith("http"):
        return "externe", "lien de partage WhatsApp générique (sans numéro) : à valider, non envoyé"
    if href == "#lien-simule":
        return "simulation", "maquette statique : ne navigue pas ; le prototype interactif réalise le parcours"
    if href == "#numero-a-configurer":
        return "contact indisponible", "numéro non configuré : bouton masqué dans le produit"
    if href.startswith("#"):
        return (
            ("navigation réelle", "ancre interne résolue")
            if href[1:] in ids[fichier]
            else ("CASSÉ", "ancre sans cible")
        )
    cible = href.split("#")[0]
    if (RACINE / cible).exists():
        frag = href.split("#")[1] if "#" in href else ""
        if not frag or frag in ids[cible]:
            return "navigation réelle", "lien entre pages résolu"
    return "CASSÉ", "cible absente"


def main():
    ids = {f.name: set(re.findall(r'\bid="([^"]+)"', f.read_text("utf-8"))) for f in RACINE.glob("*.html")}
    lignes, cpt = [], Counter()
    for f in sorted(RACINE.glob("*.html")):
        for m in re.finditer(r'<a\b[^>]*\shref="([^"]*)"[^>]*>(.*?)</a>', f.read_text("utf-8"), re.S):
            href, texte = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
            c, note = classer(f.name, href, ids)
            cpt[c] += 1
            lignes.append((f.name, href, texte[:60], c, note))
    with SORTIE.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["fichier", "href", "texte", "classe", "note"])
        w.writerows(lignes)
    print(len(lignes), dict(cpt))


main()
