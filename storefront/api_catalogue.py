"""API mobile v1 — catalogue : accueil, filtres, recherche, liste paginée, fiche produit, marques, familles
olfactives, collections, recommandations. Lecture seule, mêmes règles de visibilité que le web
(`catalog.vitrine` : produits publiés, variantes actives, prix du marché actif). Montants en FCFA entiers."""

from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET

from campaigns.services import campagne_affichee
from catalog import recommandations, vitrine
from catalog.models import Nature, marche_actif
from customers.api import _erreur, jeton_requis
from media.templatetags.medias import url_derive
from promotions import services as promos
from reviews import services as avis_services

TRIS = ("selection", "nouveautes", "meilleures-ventes", "prix-asc", "prix-desc")
PAR_PAGE_MAX = 40


def _diffusable(media):
    return bool(media and media.derives and media.est_publie and media.publiable)


def _image(request, media, largeur=640):
    return request.build_absolute_uri(url_derive(media, largeur)) if _diffusable(media) else None


def _entier(valeur, defaut=None, minimum=0, maximum=10**9):
    try:
        return max(minimum, min(int(valeur), maximum))
    except (TypeError, ValueError):
        return defaut


def _resumes(request, produits, marche):
    """Plusieurs cartes : promotions et avis lus une seule fois pour toute la liste."""
    produits = avis_services.noter(produits)
    promotions = promos.affichables()
    return [_resume(request, p, marche, promotions) for p in produits]


def _resume(request, p, marche, promotions=None):
    """Carte produit : identique partout (accueil, liste, collections, favoris, recommandations)."""
    promo = promos.promotion_de_produit(p, chargees=promotions)
    prix = p.prix_min
    prix_promo = promos.prix_remise(prix, promo) if promo and prix else None
    if not hasattr(p, "nb_avis"):
        avis_services.noter([p])
    return {
        "slug": p.slug,
        "name": p.nom,
        "category": p.categorie.nom,
        "brand": p.marque.nom if p.marque_id else None,
        "olfactiveFamily": p.famille_olfactive.nom if p.famille_olfactive_id else None,
        "tagline": p.accroche,
        "imageUrl": _image(request, vitrine.image_principale(p)),
        "priceFrom": prix,
        "promoPrice": prix_promo if prix_promo is not None and prix and prix_promo < prix else None,
        "currency": marche.devise,
        "available": bool(p.disponible_total),
        "rating": p.note_moyenne,
        "reviewCount": p.nb_avis,
        "nature": p.nature,
        "demo": p.est_demo,
    }


def _marche_ou_503():
    marche = marche_actif()
    return marche, (None if marche else _erreur(503, "market_unavailable"))


@require_GET
@cache_control(private=True, max_age=60)
def accueil(request):
    """Écran d'accueil : ouverture (campagne ou collection), nouveautés, meilleures ventes, collections, promotions."""
    marche, erreur = _marche_ou_503()
    if erreur:
        return erreur
    campagne = campagne_affichee()
    ouverture = None
    if campagne is not None:
        cible = (
            {"collectionSlug": campagne.collection.slug}
            if campagne.collection_id
            else {"productSlug": campagne.produit.slug}
        )
        ouverture = {
            "title": campagne.titre,
            "imageUrl": _image(request, campagne.visuel, 960),
            "demo": bool(campagne.visuel and campagne.visuel.est_demo),
            **cible,
        }
    nouveautes = list(vitrine.produits(marche, tri="nouveautes")[:8])
    ventes = list(vitrine.produits(marche, tri="meilleures-ventes")[:8])
    cartes = _resumes(request, nouveautes + ventes, marche)
    return JsonResponse(
        {
            "opening": ouverture,
            "newArrivals": cartes[: len(nouveautes)],
            "bestSellers": cartes[len(nouveautes) :],
            "collections": [_collection_json(request, c) for c in vitrine.collections_publiees()[:8]],
            "categories": [{"slug": c.slug, "name": c.nom} for c in vitrine.categories(marche)],
            "brands": [{"slug": m.slug, "name": m.nom} for m in vitrine.marques(marche)],
            "olfactiveFamilies": [{"slug": f.slug, "name": f.nom} for f in vitrine.familles_olfactives(marche)],
        }
    )


def _collection_json(request, c):
    return {"slug": c.slug, "name": c.nom, "tagline": c.accroche, "imageUrl": _image(request, c.visuel, 640)}


@require_GET
@cache_control(private=True, max_age=300)
def filtres(request):
    marche, erreur = _marche_ou_503()
    if erreur:
        return erreur
    return JsonResponse(
        {
            "sorts": [{"key": t, "label": libelle} for t, libelle in _libelles_tris().items()],
            "categories": [{"slug": c.slug, "name": c.nom} for c in vitrine.categories(marche)],
            "brands": [{"slug": m.slug, "name": m.nom} for m in vitrine.marques(marche)],
            "olfactiveFamilies": [{"slug": f.slug, "name": f.nom} for f in vitrine.familles_olfactives(marche)],
        }
    )


def _libelles_tris():
    from storefront.views import TRIS as libelles

    return {k: str(v) for k, v in libelles.items() if k in TRIS}


@require_GET
@cache_control(private=True, max_age=30)
def produits(request):
    marche, erreur = _marche_ou_503()
    if erreur:
        return erreur
    categories = vitrine.categories(marche)
    marques, familles = vitrine.marques(marche), vitrine.familles_olfactives(marche)
    categorie = categories.filter(slug=request.GET.get("category", "")).first() if request.GET.get("category") else None
    marque = marques.filter(slug=request.GET.get("brand", "")).first() if request.GET.get("brand") else None
    famille = familles.filter(slug=request.GET.get("family", "")).first() if request.GET.get("family") else None
    if (
        (request.GET.get("category") and categorie is None)
        or (request.GET.get("brand") and marque is None)
        or (request.GET.get("family") and famille is None)
    ):
        return JsonResponse({"items": [], "page": 1, "pages": 1, "total": 0})
    tri = request.GET.get("sort") if request.GET.get("sort") in TRIS else "selection"
    prix_min, prix_max = _entier(request.GET.get("minPrice")), _entier(request.GET.get("maxPrice"))
    if prix_min is not None and prix_max is not None and prix_min > prix_max:
        prix_min, prix_max = prix_max, prix_min
    liste = vitrine.produits(
        marche,
        categorie=categorie,
        recherche=request.GET.get("q", "").strip()[:80],
        disponibles=request.GET.get("inStock") == "1",
        tri=tri,
        marque=marque,
        famille_olfactive=famille,
        prix_min=prix_min,
        prix_max=prix_max,
    )
    par_page = _entier(request.GET.get("perPage"), 20, 1, PAR_PAGE_MAX)
    total = liste.count()
    pages = max(1, -(-total // par_page))
    page = _entier(request.GET.get("page"), 1, 1, pages)
    morceau = list(liste[(page - 1) * par_page : page * par_page])
    return JsonResponse(
        {
            "items": _resumes(request, morceau, marche),
            "page": page,
            "pages": pages,
            "total": total,
            "sort": tri,
        }
    )


def _variante_json(v):
    return {
        "sku": v.sku,
        "label": v.libelle,
        "amount": v.montant,
        "available": v.disponible > 0,
        "lowStock": 0 < v.disponible <= 3,
    }


@require_GET
@cache_control(private=True, max_age=30)
def produit(request, slug):
    marche, erreur = _marche_ou_503()
    if erreur:
        return erreur
    p = vitrine.produit(marche, slug)
    if p is None:
        return _erreur(404, "not_found")
    promo = promos.promotion_de_produit(p)
    moyenne, nb = avis_services.resume(p)
    variantes = []
    for v in p.variantes_vendues:
        entree = _variante_json(v)
        remise = promos.prix_remise(v.montant, promo) if promo and v.montant else None
        entree["promoAmount"] = remise if remise is not None and remise < v.montant else None
        variantes.append(entree)
    base = _resume(request, p, marche)
    proches = recommandations.recommander(marche, produit=p, limite=4)
    cartes = _resumes(request, [r for r, _raisons in proches], marche)
    return JsonResponse(
        {
            **base,
            "description": p.description,
            "usage": p.usage,
            "ingredients": p.inci,
            "precautions": p.precautions,
            "images": [url for url in (_image(request, i.media, 960) for i in p.images.all()) if url],
            "variants": variantes,
            "deliveryZones": [
                {"id": z.slug, "label": z.libelle, "fee": z.frais, "delay": z.delai} for z in vitrine.zones(marche, p)
            ],
            "reviews": {
                "average": moyenne,
                "count": nb,
                "minimumForAverage": settings.NEVARYS_AVIS_MINIMUM_MOYENNE,
                "items": [
                    {
                        "author": a.auteur,
                        "rating": a.note,
                        "title": a.titre,
                        "text": a.texte,
                        "date": a.cree_le.date().isoformat(),
                        "reply": a.reponse or None,
                    }
                    for a in avis_services.publies(p)
                ],
            },
            "related": [
                {**carte, "reasons": [str(x) for x in raisons]}
                for carte, (_r, raisons) in zip(cartes, proches, strict=True)
            ],
            "isBundle": p.nature in (Nature.COFFRET, Nature.BOX),
        }
    )


@require_GET
@cache_control(private=True, max_age=300)
def collections(request):
    return JsonResponse({"items": [_collection_json(request, c) for c in vitrine.collections_publiees()]})


@require_GET
@cache_control(private=True, max_age=60)
def collection(request, slug):
    marche, erreur = _marche_ou_503()
    if erreur:
        return erreur
    objet, liste = vitrine.collection(marche, slug)
    if objet is None:
        return _erreur(404, "not_found")
    return JsonResponse({**_collection_json(request, objet), "items": _resumes(request, liste, marche)})


@require_GET
@jeton_requis
def recommandations_client(request):
    marche, erreur = _marche_ou_503()
    if erreur:
        return erreur
    liste = recommandations.recommander(marche, client=request.client_api, limite=8)
    cartes = _resumes(request, [p for p, _raisons in liste], marche)
    return JsonResponse(
        {"items": [{**carte, "reasons": [str(x) for x in r]} for carte, (_p, r) in zip(cartes, liste, strict=True)]}
    )
