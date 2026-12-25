"""Inventaire des routes des deux hôtes (E02-K, K01) : méthodes, gardes, exemption CSRF, limite, objets désignés.

Lecture statique : les décorateurs sont retrouvés en suivant les fermetures et `__wrapped__` à partir de la fonction
enregistrée dans l'URLconf. Les fermetures sont nécessaires : `@wraps(vue)` posé au-dessus de `@never_cache` écrase
`__wrapped__` et masquerait les gardes de session.

Usage : DJANGO_SETTINGS_MODULE=nevarys.settings.test python scripts/e02/inventaire_api.py > inventaire.csv
"""

import csv
import inspect
import re
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import django

    django.setup()

from django.urls import URLResolver, get_resolver  # noqa: E402

HOTES = {"beauty": "nevarys.urls_beauty", "workshop": "nevarys.urls_workshop"}
# Nom de la fonction fabriquant la garde -> type de garde.
GARDES = {
    "jeton_requis": "jeton",
    "connexion_requise": "client",
    "connecte_requis": "affilie",
    "affilie_requis": "affilie",
    "actif_requis": "affilie-actif",
    "_anonyme": "anonyme-seulement",
    "permission": "equipe",
    "AdminSite": "equipe",
    "NevarysAdminSite": "equipe",
    "ModelAdmin": "equipe",
}
LIMITES = re.compile(
    r"limitation\.verifier\(|_controle_anonyme\(|_controle_mot_de_passe\(|essai_mot_de_passe\(|consommer\(|_admettre|reserver\("
    r"|authentifier\("
)
COLONNES = ["hote", "route", "nom", "vue", "methodes", "gardes", "csrf_exempte", "limite_dans_la_vue", "parametres"]


def _fonctions(vue):
    """Toutes les fonctions atteignables depuis la vue enregistrée (décorateurs compris)."""
    vues, pile, trouvees, listes = set(), [vue], [], []
    while pile:
        f = pile.pop()
        if id(f) in vues:
            continue
        vues.add(id(f))
        trouvees.append(f)
        suivant = getattr(f, "__wrapped__", None)
        if suivant is not None:
            pile.append(suivant)
        for cellule in getattr(f, "__closure__", None) or ():
            contenu = cellule.cell_contents
            if inspect.isfunction(contenu) or inspect.ismethod(contenu):
                pile.append(contenu)
            elif isinstance(contenu, (list, tuple)) and contenu and all(isinstance(x, str) for x in contenu):
                if all(x.isupper() for x in contenu):
                    listes.append(contenu)
    return trouvees, listes


def _appelees(f, vues):
    """La fonction et les fonctions du même module qu'elle appelle (la limite est souvent posée dans l'une d'elles)."""
    if id(f) in vues or not inspect.isfunction(f) or f.__module__.split(".")[0] == "django":
        return
    vues.add(id(f))
    yield f
    for nom in f.__code__.co_names:
        autre = f.__globals__.get(nom)
        if inspect.isfunction(autre) and autre.__module__ == f.__module__:
            yield from _appelees(autre, vues)


def _nom_fabrique(f):
    code = getattr(f, "__code__", None)
    return code.co_qualname.split(".")[0] if code else type(f).__name__


def _decrire(prefixe, motif, espace):
    fonctions, listes = _fonctions(motif.callback)
    finale = inspect.unwrap(motif.callback)
    finale = getattr(finale, "view_class", finale)
    gardes = sorted({GARDES[n] for n in map(_nom_fabrique, fonctions) if n in GARDES})
    methodes = sorted({m for liste in listes for m in liste})
    try:
        vues = set()
        limite = any(LIMITES.search(inspect.getsource(g)) for f in fonctions for g in _appelees(f, vues))
    except (OSError, TypeError):
        limite = False
    route = prefixe + str(motif.pattern)
    return {
        "route": route,
        "nom": f"{espace}:{motif.name}" if espace else (motif.name or ""),
        "vue": f"{finale.__module__}.{getattr(finale, '__name__', type(finale).__name__)}",
        "methodes": methodes,
        "gardes": gardes,
        "csrf_exempte": bool(getattr(motif.callback, "csrf_exempt", False)),
        "limite_dans_la_vue": limite,
        "parametres": re.findall(r"<(?:\w+:)?(\w+)>", route),
    }


def inventaire():
    def parcourir(motifs, prefixe, espace):
        for m in motifs:
            if isinstance(m, URLResolver):
                yield from parcourir(m.url_patterns, prefixe + str(m.pattern), m.namespace or espace)
            else:
                yield _decrire(prefixe, m, espace)

    lignes = []
    for hote, urlconf in HOTES.items():
        for ligne in parcourir(get_resolver(urlconf).url_patterns, "", ""):
            lignes.append({"hote": hote, **ligne})
    return sorted(lignes, key=lambda r: (r["hote"], r["route"], r["nom"]))


if __name__ == "__main__":
    ecrire = csv.DictWriter(sys.stdout, COLONNES, delimiter=";", lineterminator="\n")
    ecrire.writeheader()
    for ligne in inventaire():
        ecrire.writerow({k: " ".join(v) if isinstance(v, list) else v for k, v in ligne.items()})
