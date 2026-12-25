"""E02-B — écrit la matrice rôles × routes réelle (URLconf BEAUTY et WORKSHOP, accounts.roles) en CSV « ; ».

Usage : DJANGO_SETTINGS_MODULE=nevarys.settings.test python scripts/e02/matrice_permissions.py sortie.csv
Lecture seule : aucune requête, aucune écriture en base. La vérification 403 est faite par
accounts/tests/test_matrice_routes.py.
"""

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main():
    import django

    django.setup()
    from django.urls import URLPattern, get_resolver

    from accounts.roles import NOMS, ROLES

    detenues = {role: {f"{a}.{c}" for a, c in ROLES[role]} for role in NOMS}

    def parcourir(resolveur, prefixe=""):
        for p in resolveur.url_patterns:
            chemin = prefixe + str(p.pattern)
            if isinstance(p, URLPattern):
                yield chemin, p
            else:
                yield from parcourir(p, chemin)

    bilan = {}
    with open(sys.argv[1], "w", newline="", encoding="utf-8") as f:
        ecrivain = csv.writer(f, delimiter=";")
        ecrivain.writerow(["surface", "route", "vue", "controle", "permissions", *NOMS])
        for surface in ("beauty", "workshop"):
            for chemin, motif in parcourir(get_resolver(f"nevarys.urls_{surface}")):
                vue = motif.callback
                nom = f"{vue.__module__}.{getattr(vue, '__name__', type(vue).__name__)}"
                requises = getattr(vue, "permissions_requises", ())
                if requises:
                    controle = "permission"
                elif chemin.startswith("admin/"):
                    controle = "administration Django"
                else:
                    controle = "public ou espace client et affilié" if surface == "beauty" else "contrôle interne"
                acces = [("oui" if set(requises) <= detenues[r] else "403") if requises else "" for r in NOMS]
                ecrivain.writerow([surface, "/" + chemin, nom, controle, " ".join(requises), *acces])
                bilan[(surface, controle)] = bilan.get((surface, controle), 0) + 1
    for (surface, controle), n in sorted(bilan.items()):
        print(f"{surface:9} {controle:36} {n}")
    print("total", sum(bilan.values()))


if __name__ == "__main__":
    main()
