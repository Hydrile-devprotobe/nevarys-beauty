"""Duplications, dépendances et tailles des modules (E02 V02 §1). Usage : python scripts/e02/duplications.py

Analyse statique seule (bibliothèque standard). Deux fonctions sont « dupliquées » quand leur arbre syntaxique est
identique après retrait de la docstring ; seuls les corps d'au moins 5 instructions comptent."""

import ast
import collections
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
EXCLUS = {"tests", "migrations"}


def fichiers():
    for app in sorted(p.parent.name for p in RACINE.glob("*/apps.py")):
        for chemin in sorted((RACINE / app).rglob("*.py")):
            rel = chemin.relative_to(RACINE)
            if not (EXCLUS & set(rel.parts)) and not rel.name.startswith("test"):
                yield app, chemin


def main():
    corps, tailles = collections.defaultdict(list), []
    entrants, sortants = collections.defaultdict(set), collections.defaultdict(set)
    apps = {p.parent.name for p in RACINE.glob("*/apps.py")}
    for app, chemin in fichiers():
        texte = chemin.read_text(encoding="utf-8")
        rel = chemin.relative_to(RACINE).as_posix()
        tailles.append((len(texte.splitlines()), rel))
        for noeud in ast.walk(ast.parse(texte)):
            if isinstance(noeud, ast.ImportFrom) and noeud.level == 0 and noeud.module:
                cible = noeud.module.split(".")[0]
                if cible in apps and cible != app:
                    sortants[app].add(cible)
                    entrants[cible].add(app)
            if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef)):
                suite = noeud.body
                if (
                    suite
                    and isinstance(suite[0], ast.Expr)
                    and isinstance(getattr(suite[0], "value", None), ast.Constant)
                ):
                    suite = suite[1:]
                if sum(isinstance(n, ast.stmt) for s in suite for n in ast.walk(s)) >= 5:
                    cle = ast.dump(ast.Module(body=suite, type_ignores=[]))
                    corps[cle].append(f"{rel}:{noeud.lineno} {noeud.name}")
    doublons = [v for v in corps.values() if len(v) > 1]
    print(f"fonctions examinées : {sum(len(v) for v in corps.values())} ; groupes identiques : {len(doublons)}")
    for groupe in doublons:
        print("  " + " | ".join(groupe))
    print("dépendances entrantes (nombre d'applications qui importent) :")
    print("  " + ", ".join(f"{a} {len(v)}" for a, v in sorted(entrants.items(), key=lambda x: -len(x[1]))[:8]))
    print("dépendances sortantes (nombre d'applications importées) :")
    print("  " + ", ".join(f"{a} {len(v)}" for a, v in sorted(sortants.items(), key=lambda x: -len(x[1]))[:8]))
    print("plus gros modules (lignes) :")
    for n, rel in sorted(tailles, reverse=True)[:8]:
        print(f"  {n:5d}  {rel}")


if __name__ == "__main__":
    main()
