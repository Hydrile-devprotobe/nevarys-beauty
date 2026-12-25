"""E02-K K03 : associe chaque appel de l'application mobile (mobile/src/client.ts) à une route et à une méthode.

Lecture statique, sans réseau. Un appel sans route ou avec une méthode refusée reste sans route dans la sortie.

Usage : DJANGO_SETTINGS_MODULE=nevarys.settings.test python scripts/e02/contrats_mobile.py > contrats_mobile.csv
"""

import csv
import importlib.util
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
CLIENT = RACINE / "mobile/src/client.ts"
METHODES = {"get": "GET", "blob": "GET", "post": "POST", "put": "PUT", "patch": "PATCH", "del": "DELETE"}
APPEL = re.compile(r"\bhttp\.(get|post|put|patch|del|blob)\b")
APPEL_ET_CHEMIN = re.compile(APPEL.pattern + r"[^\n]*?[`'](/[^`'?]*)")


def _inventaire():
    spec = importlib.util.spec_from_file_location("inventaire_api", RACINE / "scripts/e02/inventaire_api.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.inventaire()


def appels(source=None, inventaire=None):
    """Une ligne par appel : méthode, chemin écrit dans l'application, route du serveur ("" si aucune)."""
    source = CLIENT.read_text(encoding="utf-8") if source is None else source
    trouves = APPEL_ET_CHEMIN.findall(source)
    if len(trouves) != len(APPEL.findall(source)):
        raise ValueError("un appel http sans chemin littéral échappe à la lecture de client.ts")
    routes = [
        (re.compile(re.sub(r"<[^>]+>", "[^/]+", r["route"]) + r"\Z"), r)
        for r in (_inventaire() if inventaire is None else inventaire)
        if r["route"].startswith("api/")
    ]
    lignes = []
    for methode_ts, chemin_ts in trouves:
        chemin = "api" + re.sub(r"\$\{[^}]*\}", "x", chemin_ts)
        methode = METHODES[methode_ts]
        route = next((r["route"] for motif, r in routes if motif.match(chemin) and methode in r["methodes"]), "")
        lignes.append({"methode": methode, "chemin_mobile": chemin_ts, "route": route})
    return lignes


if __name__ == "__main__":
    sys.path.insert(0, str(RACINE))
    import django

    django.setup()
    ecrire = csv.DictWriter(sys.stdout, ["methode", "chemin_mobile", "route"], delimiter=";", lineterminator="\n")
    ecrire.writeheader()
    ecrire.writerows(appels())
