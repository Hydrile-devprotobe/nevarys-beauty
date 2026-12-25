"""Matrice route × rôle × méthode : code HTTP réel de chaque route, à comparer entre deux versions du code.

Les objets demandés n'existent pas : 403 = droit refusé, 404 = droit accordé. Chaque appel est annulé en base.
Usage, depuis la racine de chaque version (bases de test distinctes) :
  PYTHONPATH=<ce dossier> MAT_SURFACE=workshop|beauty MAT_SORTIE=<fichier.json> manage.py test matrice_droits
"""

import json
import os
import re

from django.db import transaction
from django.test import TestCase
from django.urls import URLResolver, get_resolver

from accounts.roles import NOMS
from accounts.tests.outils import MOT_DE_PASSE, client_beauty, client_workshop, connecter, creer_compte

FAUX = {"int": "999999", "uuid": "00000000-0000-4000-8000-000000000000"}


def routes(resolveur, prefixe=""):
    for p in resolveur.url_patterns:
        chemin = prefixe + str(p.pattern)
        if isinstance(p, URLResolver):
            if not str(p.pattern).startswith(("admin", "static", "media")):
                yield from routes(p, chemin)
            continue
        chemin = re.sub(r"<(?:(\w+):)?\w+>", lambda m: FAUX.get(m[1], "inexistant"), chemin)
        chemin = re.sub(r"\(\?P<\w+>[^)]*\)", "inexistant", chemin)
        yield "/" + re.sub(r"\\Z|[\^$\\]", "", chemin).lstrip("/")


class Annulation(Exception):
    pass


def appeler(nav, methode, url):
    code = "?"
    try:
        with transaction.atomic():
            try:
                r = getattr(nav, methode)(url)
                if getattr(r, "streaming", False):
                    b"".join(r.streaming_content)
                code = str(r.status_code)
                if r.status_code in (301, 302):
                    code += " " + r["Location"].split("?")[0]
            except Exception as e:
                code = "exception " + type(e).__name__
            raise Annulation
    except Annulation:
        return code


def profils_workshop():
    profils = {"anonyme": client_workshop()}
    for i, nom in enumerate(NOMS):
        profils[nom] = client_workshop()
        connecter(profils[nom], creer_compte(email=f"m{i}@nevarys.test", role=nom))
    sans = creer_compte(email="mfa@nevarys.test", role="Direction")
    profils["Direction sans second facteur"] = client_workshop()
    profils["Direction sans second facteur"].post(
        "/comptes/connexion/", {"username": sans.email, "password": MOT_DE_PASSE}
    )
    profils["sans rôle"] = client_workshop()
    connecter(profils["sans rôle"], creer_compte(email="sansrole@nevarys.test"))
    return profils


def profils_beauty():
    from affiliation.tests.outils import MDP, actif, ouvrir

    ouvrir()
    affilie = actif(creer_compte(email="dir@nevarys.test", role="Direction"))
    nav = client_beauty()
    nav.post("/affilies/connexion/", {"email": affilie.email, "mot_de_passe": MDP})
    return {"anonyme": client_beauty(), "affilié (mot de passe)": nav}


class Matrice(TestCase):
    def test_matrice(self):
        surface, codes = os.environ["MAT_SURFACE"], {}
        urls = sorted(set(routes(get_resolver("nevarys.urls_" + surface))))
        profils = profils_workshop() if surface == "workshop" else profils_beauty()
        for nom, nav in profils.items():
            cookies = nav.cookies.copy()
            for url in urls:
                for methode in ("get", "post"):
                    if "deconnexion" in url and methode == "post":
                        continue
                    nav.cookies = cookies.copy()
                    codes[f"{surface} {methode.upper()} {url} [{nom}]"] = appeler(nav, methode, url)
        with open(os.environ["MAT_SORTIE"], "w", encoding="utf-8") as f:
            json.dump({"routes": len(urls), "profils": list(profils), "codes": codes}, f, ensure_ascii=False, indent=0)
