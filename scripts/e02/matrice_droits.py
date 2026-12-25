"""E02-K K18 : matrice rôles × routes de WORKSHOP, lue dans l'URLconf et accounts.roles (aucune liste à la main).

« oui » = le rôle détient toutes les permissions exigées par le décorateur de la route. Une vue peut exiger davantage
(voir accounts/tests/test_matrice_routes.py, qui vérifie la matrice en exécutant les requêtes).

Usage : DJANGO_SETTINGS_MODULE=nevarys.settings.test python scripts/e02/matrice_droits.py > matrice_droits.csv
"""

import csv
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import django

    django.setup()

from django.urls import URLResolver, get_resolver  # noqa: E402

from accounts.roles import NOMS, ROLES  # noqa: E402


def routes(motifs, prefixe=""):
    for motif in motifs:
        chemin = prefixe + str(motif.pattern)
        if isinstance(motif, URLResolver):
            yield from routes(motif.url_patterns, chemin)
        else:
            yield chemin, motif


def matrice():
    droits = {role: {f"{app}.{code}" for app, code in ROLES[role]} for role in NOMS}
    for chemin, motif in routes(get_resolver("nevarys.urls_workshop").url_patterns):
        if chemin.startswith("admin/"):
            continue  # administration Django : droits par modèle
        requises = getattr(motif.callback, "permissions_requises", None)
        ligne = {"route": chemin or "(accueil)", "permissions": " ".join(requises or ()) or "(voir la vue)"}
        for role in NOMS:
            ligne[role] = "" if requises is None else ("oui" if set(requises) <= droits[role] else "non")
        yield ligne


if __name__ == "__main__":
    ecrire = csv.DictWriter(sys.stdout, ["route", "permissions", *NOMS], delimiter=";", lineterminator="\n")
    ecrire.writeheader()
    ecrire.writerows(matrice())
