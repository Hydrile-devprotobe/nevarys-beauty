"""BEAUTY — découverte (E02-G) : Univers, recherche et aperçu rapide. Lecture seule, sans compte, données réelles."""

from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from boxes.models import FormuleAbonnement
from catalog import vitrine
from catalog.models import Nature
from contents import services as contenus
from contents.models import TypeContenu
from promotions import services as promos
from reviews import services as avis_services

from .views import _contexte, contexte_fiche

LONGUEUR_MIN = 2
LONGUEUR_MAX = 80
RECENTES_MAX = 4


def nombre(marche, nature):
    return vitrine.produits(marche, natures=(nature,)).count() if marche else 0


@require_GET
def univers(request):
    """Les univers hors boutique. Chaque tuile mène à une page existante ; les nombres viennent de la base."""
    contexte = _contexte(request)
    marche = contexte["marche"]
    return render(
        request,
        "storefront/univers.html",
        {
            **contexte,
            "collections": list(vitrine.collections_publiees()) if marche else [],
            "nb_coffrets": nombre(marche, Nature.COFFRET),
            "nb_box": nombre(marche, Nature.BOX),
            "nb_formules": FormuleAbonnement.objects.filter(actif=True).count(),
            "nb_promotions": len(promos.publiques()),
            "nb_conseils": contenus.visibles().exclude(type=TypeContenu.PAGE).count(),
        },
    )


def resultats(marche, texte):
    """Résultats d'une recherche : trois fiches, cinq suggestions au plus, collections et univers qui correspondent."""
    texte = " ".join(texte.split())[:LONGUEUR_MAX]
    if marche is None or len(texte) < LONGUEUR_MIN:
        return {"recherche": texte, "trouves": [], "total": 0, "suggestions": [], "collections": []}
    trouves = vitrine.produits(marche, recherche=texte)
    suggestions = list(trouves[:5])
    collections = [c for c in vitrine.collections_publiees() if texte.casefold() in c.nom.casefold()]
    return {
        "recherche": texte,
        "trouves": avis_services.noter(suggestions[:3]),
        "suggestions": suggestions,
        "total": trouves.count(),
        "collections": collections[:2],
    }


def _recherche(request, gabarit):
    contexte = _contexte(request)
    marche = contexte["marche"]
    contexte |= resultats(marche, request.GET.get("q", ""))
    if not contexte["collections"] and marche:
        contexte["collections"] = list(vitrine.collections_publiees()[:2])
    return render(request, gabarit, {**contexte, "noindex": True})


def _retenir(request, texte):
    """Recherches récentes : dans la session déjà ouverte (panier ou compte), jamais pour en créer une.

    Aucun cookie supplémentaire et aucun stockage dans le navigateur ; quatre termes, effacés avec la session."""
    if request.session.session_key and len(texte) >= LONGUEUR_MIN:
        anciennes = [r for r in request.session.get("recherches", []) if r.casefold() != texte.casefold()]
        request.session["recherches"] = [texte, *anciennes][:RECENTES_MAX]


@require_GET
def recherche(request):
    """Page de recherche complète : fonctionne sans JavaScript ; la fenêtre de recherche affiche le même contenu."""
    _retenir(request, " ".join(request.GET.get("q", "").split())[:LONGUEUR_MAX])
    return _recherche(request, "storefront/recherche.html")


@require_GET
def recherche_resultats(request):
    """Fragment rendu dans la fenêtre pendant la saisie (même gabarit que la page)."""
    return _recherche(request, "storefront/_recherche_resultats.html")


@require_POST
def recherche_oublier(request):
    """Efface les recherches récentes de la session."""
    request.session.pop("recherches", None)
    return redirect("recherche")


@require_GET
def apercu(request, slug):
    """Fragment de l'aperçu rapide : mêmes données et mêmes refus que la fiche produit."""
    contexte = _contexte(request)
    obj = vitrine.produit(contexte["marche"], slug)
    if obj is None:
        raise Http404
    return render(
        request,
        "storefront/_apercu.html",
        {**contexte, **contexte_fiche(contexte["marche"], obj, request.GET.get("variante")), "rapide": True},
    )
