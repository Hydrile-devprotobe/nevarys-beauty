"""Graphe des imports entre applications (E02 V02 §1). Usage : python scripts/e02/graphe_imports.py [--details]

« chargement » : import au niveau du module (crée un cycle réel à l'import) ; « tardif » : dans une fonction."""

import ast
import sys
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
EXCLUS = ("tests", "migrations", "__pycache__")


def applications():
    return sorted(p.parent.name for p in RACINE.glob("*/apps.py"))


def graphe():
    apps = set(applications())
    chargement, tardif = defaultdict(set), defaultdict(set)
    for app in apps:
        for fichier in (RACINE / app).rglob("*.py"):
            if any(part in EXCLUS for part in fichier.relative_to(RACINE).parts):
                continue
            arbre = ast.parse(fichier.read_text(encoding="utf-8"))

            def visiter(noeud, dans_fonction, fichier=fichier, app=app):
                if isinstance(noeud, ast.Import | ast.ImportFrom):
                    noms = [a.name for a in noeud.names] if isinstance(noeud, ast.Import) else [noeud.module or ""]
                    for nom in noms:
                        cible = nom.split(".")[0]
                        absolu = not isinstance(noeud, ast.ImportFrom) or noeud.level == 0
                        if absolu and cible in apps and cible != app:
                            (tardif if dans_fonction else chargement)[app, cible].add(
                                f"{fichier.relative_to(RACINE).as_posix()}:{noeud.lineno} {nom}"
                            )
                dans = dans_fonction or isinstance(noeud, ast.FunctionDef | ast.AsyncFunctionDef)
                for enfant in ast.iter_child_nodes(noeud):
                    visiter(enfant, dans)

            visiter(arbre, False)
    return chargement, tardif


def composantes(aretes):
    """Composantes fortement connexes de taille ≥ 2 (Tarjan)."""
    voisins = defaultdict(set)
    for a, b in aretes:
        voisins[a].add(b)
    index, bas, pile, dedans, resultat = {}, {}, [], set(), []

    def explorer(v):
        index[v] = bas[v] = len(index)
        pile.append(v)
        dedans.add(v)
        for w in sorted(voisins[v]):
            if w not in index:
                explorer(w)
                bas[v] = min(bas[v], bas[w])
            elif w in dedans:
                bas[v] = min(bas[v], index[w])
        if bas[v] == index[v]:
            groupe = []
            while True:
                w = pile.pop()
                dedans.discard(w)
                groupe.append(w)
                if w == v:
                    break
            if len(groupe) > 1:
                resultat.append(sorted(groupe))

    for v in sorted({x for arete in aretes for x in arete}):
        if v not in index:
            explorer(v)
    return sorted(resultat)


if __name__ == "__main__":
    chargement, tardif = graphe()
    tout = set(chargement) | set(tardif)
    print(f"applications : {len(applications())}")
    for titre, aretes in (("chargement", set(chargement)), ("chargement + tardifs", tout)):
        paires = sorted({tuple(sorted(a)) for a in aretes if a[::-1] in aretes})
        print(f"[{titre}] arêtes={len(aretes)} paires réciproques={len(paires)} composantes={composantes(aretes)}")
        for a, b in paires:
            print(f"    {a} <-> {b}")
    if "--details" in sys.argv:
        for (a, b), lignes in sorted(chargement.items()):
            if (b, a) in chargement or (b, a) in tardif:
                for ligne in sorted(lignes):
                    print(f"  {a} -> {b} : {ligne}")
