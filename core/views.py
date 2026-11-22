"""Sondes et pages d'erreur.

Les sondes répondent en texte brut, sans version, nom d'hôte ni détail
d'erreur. Les pages d'erreur choisissent leur gabarit selon la surface.
"""

import logging

from django.db import connection
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseNotFound, HttpResponseServerError
from django.template import loader
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

journal = logging.getLogger("nevarys.sondes")


def _texte(contenu, status=200):
    reponse = HttpResponse(contenu, status=status, content_type="text/plain; charset=utf-8")
    reponse["Cache-Control"] = "no-store"
    return reponse


@never_cache
@require_GET
def healthz(request):
    """Le processus répond. Aucune dépendance interrogée."""
    return _texte("ok\n")


@never_cache
@require_GET
def readyz(request):
    """La base répond à une requête simple."""
    try:
        with connection.cursor() as curseur:
            curseur.execute("SELECT 1")
            curseur.fetchone()
    except Exception:  # noqa: BLE001 — aucune information interne renvoyée
        journal.warning("readyz : base de données indisponible")
        return _texte("indisponible\n", status=503)
    return _texte("pret\n")


def _surface(request):
    return getattr(request, "surface", None) if getattr(request, "surface", None) in {"beauty", "workshop"} else None


def _rendre(request, code, status):
    surface = _surface(request)
    if surface is None:
        return HttpResponse(f"{status}\n", status=status, content_type="text/plain; charset=utf-8")
    gabarit = loader.get_template(f"{'storefront' if surface == 'beauty' else 'workshop'}/{code}.html")
    return HttpResponse(gabarit.render({"surface": surface}, request), status=status)


def page_400(request, exception=None):
    return _rendre(request, "erreur", 400)


def page_403(request, exception=None):
    return _rendre(request, "403", 403)


def page_404(request, exception=None):
    return _rendre(request, "404", 404)


def page_500(request):
    """Gabarit autonome, sans base ni utilisateur (la panne peut venir de là)."""
    surface = _surface(request)
    if surface is None:
        return HttpResponseServerError("500\n", content_type="text/plain; charset=utf-8")
    nom = "storefront/500.html" if surface == "beauty" else "workshop/500.html"
    return HttpResponseServerError(loader.get_template(nom).render({"surface": surface}))


def echec_csrf(request, reason=""):
    return _rendre(request, "403", 403)


def hote_refuse(request, exception=None):
    return HttpResponseBadRequest("Hôte non reconnu.\n", content_type="text/plain; charset=utf-8")


def sonde_404(request, exception=None):
    return HttpResponseNotFound("introuvable\n", content_type="text/plain; charset=utf-8")


def sonde_500(request):
    return HttpResponseServerError("erreur\n", content_type="text/plain; charset=utf-8")
