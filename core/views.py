"""Sondes et pages d'erreur.

Les sondes répondent en texte brut, sans version, nom d'hôte ni détail
d'erreur. Les pages d'erreur choisissent leur gabarit selon la surface.
"""

import logging

from django.db import connection
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseNotFound, HttpResponseServerError
from django.template import loader
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

journal = logging.getLogger("nevarys.sondes")


def _texte(contenu, status=200):
    reponse = HttpResponse(contenu, status=status, content_type="text/plain; charset=utf-8")
    reponse["Cache-Control"] = "no-store"
    return reponse


@never_cache
@require_GET
def version(request):
    """Numéro de version et commit de la plateforme (sans secret ni donnée d'environnement)."""
    from django.conf import settings
    from django.http import JsonResponse

    reponse = JsonResponse({"version": settings.NEVARYS_VERSION, "commit": settings.NEVARYS_COMMIT})
    reponse["Cache-Control"] = "no-store"
    return reponse


@never_cache
@require_http_methods(["GET", "POST"])
def affichage(request):
    """Niveau de mouvement choisi par la personne, gardé dans son navigateur. Aucune donnée personnelle, aucun droit."""
    from django.conf import settings
    from django.contrib import messages
    from django.shortcuts import redirect, render
    from django.utils.translation import gettext as _

    from core.context_processors import NIVEAUX_MOUVEMENT, mouvement_choisi

    if request.method == "POST":
        choix = request.POST.get("mouvement")
        if choix not in (*NIVEAUX_MOUVEMENT, "auto"):
            return HttpResponseBadRequest(_("Choix inconnu."), content_type="text/plain; charset=utf-8")
        messages.success(request, _("Affichage enregistré."))
        reponse = redirect("affichage")
        if choix == "auto":
            reponse.delete_cookie("nv_mouvement", samesite="Lax")
        else:
            reponse.set_cookie(
                "nv_mouvement",
                choix,
                max_age=31_536_000,
                samesite="Lax",
                httponly=True,
                secure=settings.SESSION_COOKIE_SECURE,
            )
        return reponse
    niveaux = (
        ("auto", _("Automatique"), _("Selon votre appareil et votre connexion.")),
        ("essentiel", _("Essentiel"), _("Aucune animation.")),
        ("standard", _("Standard"), _("Ouvertures de fenêtres et retours aux actions.")),
        ("immersif", _("Immersif"), _("Profondeur et entrées en scène, dans la boutique seulement.")),
    )
    contexte = {"niveaux": niveaux, "choix": mouvement_choisi(request) or "auto"}
    return render(request, "storefront/affichage.html", contexte)


@never_cache
@require_POST
def theme_etude(request):
    """Thème d'étude (E02-E) : témoin posé par le serveur, valeur en liste fermée. Introuvable en production."""
    from django.conf import settings
    from django.http import Http404

    from core.context_processors import THEMES

    if not settings.NEVARYS_THEMES_ETUDE:
        raise Http404
    theme = request.POST.get("theme")
    if theme not in THEMES:
        return HttpResponseBadRequest("Choix inconnu.", content_type="text/plain; charset=utf-8")
    reponse = HttpResponse(status=204)
    reponse.set_cookie(
        "nv_theme",
        theme,
        max_age=2_592_000,
        samesite="Lax",
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
    )
    return reponse


@never_cache
@require_GET
def catalogue_composants(request):
    """Catalogue interne des composants (E02-D). Introuvable (404) tant que le réglage n'est pas activé : production."""
    from django.conf import settings
    from django.http import Http404
    from django.shortcuts import render

    from core.composants import MATIERES, REGISTRE

    if not settings.NEVARYS_CATALOGUE_COMPOSANTS:
        raise Http404
    plateformes, themes = ("beauty", "affilier", "workshop", "mobile"), ("imperial", "quiet")
    plateforme, theme = request.GET.get("plateforme"), request.GET.get("theme")
    contexte = {
        "registre": REGISTRE,
        "composants": {c.cle.replace("-", "_"): c for c in REGISTRE},
        "matieres": MATIERES,
        "plateformes": plateformes,
        "themes": themes,
        "plateforme": plateforme if plateforme in plateformes else "beauty",
        "theme": theme if theme in themes else "imperial",
    }
    return render(request, "nv/catalogue.html", contexte)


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


@never_cache
@require_GET
def metriques(request):
    """Indicateurs d'exploitation au format texte Prometheus (hôte de sonde
    seulement, réseau privé). Agrégats sans donnée client ni référence."""
    from django.db.models import Count
    from django.utils import timezone

    from operations.models import OutboxMessage
    from orders.models import Commande
    from payments.models import TentativePaiement

    lignes = []

    def serie(nom, aide, valeurs):
        lignes.append(f"# HELP nevarys_{nom} {aide}")
        lignes.append(f"# TYPE nevarys_{nom} gauge")
        for etiquettes, valeur in valeurs:
            suffixe = "{" + ",".join(f'{k}="{v}"' for k, v in etiquettes.items()) + "}" if etiquettes else ""
            lignes.append(f"nevarys_{nom}{suffixe} {valeur}")

    commandes = Commande.objects.values("statut_paiement").annotate(n=Count("pk"))
    serie(
        "commandes",
        "Commandes par statut de paiement.",
        [({"paiement": c["statut_paiement"]}, c["n"]) for c in commandes],
    )
    a_preparer = Commande.objects.filter(statut_logistique="a_preparer").count()
    serie("commandes_a_preparer", "Commandes payées à préparer.", [({}, a_preparer)])
    tentatives = TentativePaiement.objects.filter(active=True).values("statut").annotate(n=Count("pk"))
    serie(
        "tentatives_actives",
        "Tentatives de paiement actives par statut.",
        [({"statut": t["statut"]}, t["n"]) for t in tentatives],
    )
    file = OutboxMessage.objects.values("statut").annotate(n=Count("pk"))
    serie("messages", "File de messages par statut.", [({"statut": m["statut"]}, m["n"]) for m in file])
    plus_ancien = (
        OutboxMessage.objects.filter(statut="en_attente").order_by("cree_le").values_list("cree_le", flat=True).first()
    )
    age = int((timezone.now() - plus_ancien).total_seconds()) if plus_ancien else 0
    serie("messages_attente_age_secondes", "Âge du plus ancien message en attente.", [({}, age)])
    reponse = _texte("\n".join(lignes) + "\n")
    reponse["Content-Type"] = "text/plain; version=0.0.4; charset=utf-8"
    return reponse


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
