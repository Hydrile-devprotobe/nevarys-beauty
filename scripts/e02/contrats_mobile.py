"""Appels d'API de l'application mobile relevés dans `mobile/src/client.ts` (E02-J, FN1).

Module pur : le relevé est comparé aux routes du serveur par `core/tests/test_contrats_mobile.py`.
Usage : python scripts/e02/contrats_mobile.py  → CSV fonction, méthode, chemin, jeton du compte."""

import csv
import re
import sys
from pathlib import Path

CLIENT = Path(__file__).resolve().parents[2] / "mobile/src/client.ts"
METHODES = {"get": "GET", "post": "POST", "put": "PUT", "patch": "PATCH", "del": "DELETE", "blob": "GET"}
FONCTION = re.compile(r"^    (\w+): ", re.M)
FIN_APPEL = r"(?=\bhttp\.|\n    \w+: |\n\s*(?://|/\*)|\Z)"
APPEL = re.compile(r"http\.(\w+)(?:<[^\n]*?>)?\(\s*(['`])(/.*?)\2(.*?)" + FIN_APPEL, re.S)


def appels(source: str | None = None) -> list[dict]:
    source = source if source is not None else CLIENT.read_text(encoding="utf-8")
    corps = source[source.index("export function createApi") : source.index("export type Api")]
    fonctions = [(m.start(), m.group(1)) for m in FONCTION.finditer(corps)]
    sortie = []
    for m in APPEL.finditer(corps):
        sortie.append(
            {
                "fonction": next(nom for debut, nom in reversed(fonctions) if debut <= m.start()),
                "methode": METHODES[m.group(1)],
                "chemin": "/api" + re.sub(r"\$\{(?:encodeURIComponent\()?(\w+)\)?\}", r"{\1}", m.group(3)),
                "anonyme": "anonymous: true" in m.group(4),
            }
        )
    return sortie


def nombre_attendu(source: str | None = None) -> int:
    """Nombre brut d'appels `http.xxx(` : un appel que le relevé ne saurait pas lire se verrait ici."""
    source = source if source is not None else CLIENT.read_text(encoding="utf-8")
    return len(re.findall(r"\bhttp\.(?:get|post|put|patch|del|blob)\b", source))


if __name__ == "__main__":
    ecrire = csv.DictWriter(sys.stdout, ["fonction", "methode", "chemin", "anonyme"], lineterminator="\n")
    ecrire.writeheader()
    ecrire.writerows(appels())
