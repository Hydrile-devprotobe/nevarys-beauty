"""NÉVARYS BEAUTY : pages publiques du catalogue et API mobile."""

from django.conf import settings
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET

from campaigns.services import campagne_affichee
from catalog import recommandations, vitrine
from catalog.models import marche_actif
from catalog.templatetags.catalogue import fcfa
from media.templatetags.medias import url_derive
from orders.services import QUANTITE_MAX
from promotions import services as promos
from reservations import services as resa_services
from reviews import services as avis_services


def _diffusable(media):
    return bool(media and media.derives and media.est_publie and media.publiable)


TRIS = {
    "selection": "Sélection NÉVARYS",
    "nouveautes": "Nouveautés",
    "meilleures-ventes": "Meilleures ventes",
    "prix-asc": "Prix croissant",
    "prix-desc": "Prix décroissant",
}


def _entier(valeur):
    """Entier positif raisonnable ou None (les valeurs absurdes sont ignorées, jamais une erreur)."""
    try:
        n = int(valeur)
    except (TypeError, ValueError):
        return None
    return n if 0 <= n <= 100_000_000 else None


def _nb_panier(request):
    from orders.models import LignePanier

    cle = request.session.get("panier") if hasattr(request, "session") else None
    return sum(LignePanier.objects.filter(panier__cle=cle).values_list("quantite", flat=True)) if cle else 0


def _favoris_ids(request):
    from customers.services import ids_favoris  # import tardif : customers.views dépend de storefront.views

    return ids_favoris(getattr(request, "client", None))


def _contexte(request, **extra):
    marche = marche_actif()
    client = getattr(request, "client", None)
    return {
        "favoris_ids": _favoris_ids(request),
        "nb_notifications": client.notifications.filter(lue_le__isnull=True).count() if client else 0,
        "recherches_recentes": request.session.get("recherches", []) if hasattr(request, "session") else [],
        "marche": marche,
        "nb_panier": _nb_panier(request),
        "categories_nav": vitrine.categories(marche) if marche else [],
        "collection_nav": vitrine.collections_publiees().filter(mise_en_avant=True).first(),
        "assistant_actif": bool(getattr(settings, "NEVARYS_ASSISTANT_FOURNISSEUR", "")),
        **extra,
    }


@require_GET
def accueil(request):
    """Ouverture pilotée par la campagne en cours ; sinon contenu permanent
    (collection mise en avant, ou ouverture sobre)."""
    contexte = _contexte(request)
    marche = contexte["marche"]
    campagne = campagne_affichee()
    collection = contexte["collection_nav"]
    tous = list(vitrine.produits(marche))
    selection = []
    if campagne is not None and campagne.collection_id:
        _obj, selection = vitrine.collection(marche, campagne.collection.slug)
    elif campagne is None and collection is not None:
        _obj, selection = vitrine.collection(marche, collection.slug)
    else:
        selection = tous[:4]
    if len(selection) < 10:
        deja = {p.pk for p in selection}
        selection += [p for p in tous if p.pk not in deja][: 10 - len(selection)]
    return render(
        request,
        "storefront/accueil.html",
        {
            **contexte,
            "campagne": campagne,
            "collection": collection,
            "selection": selection[:10],
            "univers": univers_de(tous),
        },
    )


def univers_de(produits):
    """Tuiles « univers » de l'accueil : une par catégorie réellement en vente, illustrée par
    le premier visuel disponible de la catégorie (aucune donnée inventée)."""
    univers = {}
    for p in produits:
        u = univers.setdefault(p.categorie_id, {"categorie": p.categorie, "nb": 0, "media": None})
        u["nb"] += 1
        if u["media"] is None:
            images = list(p.images.all())
            if images:
                u["media"] = images[0].media
    return sorted(univers.values(), key=lambda u: (u["categorie"].ordre, u["categorie"].nom))


@require_GET
def collections(request):
    contexte = _contexte(request)
    liste = list(vitrine.collections_publiees()) if contexte["marche"] else []
    return render(
        request, "storefront/collections.html", {**contexte, "collections": liste, "titre_page": "Collections"}
    )


@require_GET
def collection(request, slug):
    contexte = _contexte(request)
    obj, produits = vitrine.collection(contexte["marche"], slug)
    if obj is None:
        raise Http404
    return render(request, "storefront/collection.html", {**contexte, "collection": obj, "produits": produits})


PAR_PAGE = 10  # maquette B02 : deux rangées de cinq


def filtres_catalogue(request, marche):
    """Lit et valide les filtres de la boutique. Toute valeur inconnue est ignorée, jamais une erreur."""
    lire = request.GET
    marques = list(vitrine.marques(marche)) if marche else []
    familles = list(vitrine.familles_olfactives(marche)) if marche else []
    concentrations = vitrine.concentrations(marche) if marche else []
    formats = vitrine.formats(marche) if marche else []
    prix_min, prix_max = _entier(lire.get("prix_min")), _entier(lire.get("prix_max"))
    if prix_min is not None and prix_max is not None and prix_min > prix_max:
        prix_min, prix_max = prix_max, prix_min
    return {
        "recherche": lire.get("q", "").strip()[:80],
        "disponibles": lire.get("dispo") == "1",
        "tri": lire.get("tri") if lire.get("tri") in TRIS else "selection",
        "marques": marques,
        "familles": familles,
        "concentrations": concentrations,
        "formats": formats,
        "marque": next((m for m in marques if m.slug == lire.get("marque")), None),
        "famille": next((f for f in familles if f.slug == lire.get("famille")), None),
        "concentrations_choisies": [c for c in concentrations if c in lire.getlist("concentration")],
        "formats_choisis": [f for f in formats if f in lire.getlist("format")],
        "prix_min": prix_min,
        "prix_max": prix_max,
        "notes_filtrables": bool(avis_services.produits_bien_notes(0)),
        "note_mini": 4 if lire.get("note") == "4" else 0,
    }


def _adresse(request, **remplace):
    """Requête courante avec quelques paramètres remplacés ; None ou vide retire le paramètre."""
    params = request.GET.copy()
    params.pop("compte", None)
    for cle, valeur in remplace.items():
        if valeur in (None, ""):
            params.pop(cle, None)
        else:
            params[cle] = str(valeur)
    return "?" + params.urlencode() if params else request.path


def _retraits(request, f):
    """Filtres actifs, chacun avec l'adresse qui le retire seul."""
    actifs = []
    if f["marque"]:
        actifs.append((f["marque"].nom, _adresse(request, marque=None, page=None)))
    if f["famille"]:
        actifs.append((f["famille"].nom, _adresse(request, famille=None, page=None)))
    for cle, choisis in (("concentration", f["concentrations_choisies"]), ("format", f["formats_choisis"])):
        for valeur in choisis:
            params = request.GET.copy()
            params.pop("page", None)
            params.setlist(cle, [v for v in params.getlist(cle) if v != valeur])
            actifs.append((valeur, "?" + params.urlencode()))
    if f["prix_min"] is not None or f["prix_max"] is not None:
        bas, haut = f["prix_min"] or 0, f["prix_max"]
        libelle = f"{fcfa(bas, ' ').strip()} – {fcfa(haut)}" if haut is not None else _("Dès %s") % fcfa(bas)
        actifs.append((libelle, _adresse(request, prix_min=None, prix_max=None, page=None)))
    if f["note_mini"]:
        actifs.append((_("4 sur 5 ou plus"), _adresse(request, note=None, page=None)))
    if f["disponibles"]:
        actifs.append((_("En stock"), _adresse(request, dispo=None, page=None)))
    if f["recherche"]:
        actifs.append((f"« {f['recherche']} »", _adresse(request, q=None, page=None)))
    return actifs


@require_GET
def boutique(request):
    contexte = _contexte(request)
    marche = contexte["marche"]
    categorie = None
    if slug := request.GET.get("cat"):
        categorie = contexte["categories_nav"].filter(slug=slug).first() if marche else None
        if categorie is None:
            raise Http404
    f = filtres_catalogue(request, marche)
    selection = vitrine.produits(
        marche,
        categorie=categorie,
        recherche=f["recherche"],
        disponibles=f["disponibles"],
        tri=f["tri"],
        marque=f["marque"],
        famille_olfactive=f["famille"],
        prix_min=f["prix_min"],
        prix_max=f["prix_max"],
        concentrations=f["concentrations_choisies"],
        formats=f["formats_choisis"],
    )
    if f["note_mini"]:
        selection = selection.filter(pk__in=avis_services.produits_bien_notes(f["note_mini"]))
    if request.GET.get("compte") == "1":  # nombre de résultats annoncé dans le panneau de filtres avant d'appliquer
        return JsonResponse({"nombre": selection.count()})
    page = Paginator(selection, PAR_PAGE).get_page(request.GET.get("page"))
    actifs = _retraits(request, f)
    bas, haut = vitrine.bornes_prix(marche) if marche else (0, 0)
    vue = "liste" if request.GET.get("vue") == "liste" else "grille"
    return render(
        request,
        "storefront/boutique.html",
        {
            **contexte,
            **f,
            "page": page,
            "pages": [
                (n, _adresse(request, page=n if n != 1 else None) if isinstance(n, int) else None)
                for n in page.paginator.get_elided_page_range(page.number, on_each_side=2, on_ends=1)
            ],
            "page_avant": _adresse(request, page=page.previous_page_number()) if page.has_previous() else None,
            "page_apres": _adresse(request, page=page.next_page_number()) if page.has_next() else None,
            "produits": avis_services.noter(page.object_list),
            "nb_total": page.paginator.count,
            "nb_catalogue": vitrine.produits(marche).count() if marche else 0,
            "parametres": [(c, v) for c, v in request.GET.lists() if c not in ("tri", "page", "compte")],
            "nb_collections": vitrine.collections_publiees().count(),
            "categorie": categorie,
            "tris": TRIS,
            "filtre": bool(actifs) or f["tri"] != "selection",
            "actifs": actifs,
            "vue": vue,
            "vue_grille": _adresse(request, vue=None),
            "vue_liste": _adresse(request, vue="liste"),
            "prix_bas": bas // 500 * 500,
            "prix_haut": -(-haut // 500) * 500,
            "jours_ventes": marche.meilleures_ventes_jours if marche else 30,
        },
    )


def _variante_choisie(variantes, sku):
    for v in variantes:
        if v.sku == (sku or "").upper():
            return v
    return next((v for v in variantes if v.disponible > 0), variantes[0] if variantes else None)


def notes_olfactives(texte):
    """Notes saisies « Tête : … », « Cœur : … », « Fond : … » séparées pour l'affichage ; liste vide sinon."""
    trouvees = {}
    for ligne in (texte or "").replace(";", "\n").splitlines():
        cle, separateur, valeur = ligne.partition(":")
        cle = cle.strip().casefold().removeprefix("notes de ").removeprefix("note de ")
        if separateur and valeur.strip() and cle in ("tête", "cœur", "coeur", "fond"):
            trouvees[cle.replace("coeur", "cœur")] = valeur.strip()
    libelles = (("tête", _("Notes de tête")), ("cœur", _("Notes de cœur")), ("fond", _("Notes de fond")))
    return [(libelle, trouvees[cle]) for cle, libelle in libelles if cle in trouvees]


def contexte_fiche(marche, obj, sku=None):
    """Données d'une fiche produit, communes à la page complète et à l'aperçu rapide."""
    variantes = obj.variantes_vendues
    choisie = _variante_choisie(variantes, sku)
    moyenne, nb_avis = avis_services.resume(obj)
    promo = promos.promotion_de_produit(obj)
    prix_promo = promos.prix_remise(choisie.montant, promo) if promo and choisie and choisie.montant else None
    return {
        "promo_produit": promo if prix_promo is not None and prix_promo < choisie.montant else None,
        "prix_promo": prix_promo,
        "produit": obj,
        "variantes": variantes,
        "choisie": choisie,
        "images": [i.media for i in obj.images.all()],
        "notes_olfactives": notes_olfactives(obj.notes),
        "collection_produit": obj.collections.filter(statut="publie").first(),
        "moyenne": moyenne,
        "moyenne_arrondie": round(moyenne) if moyenne else 0,
        "nb_avis": nb_avis,
        "minimum": settings.NEVARYS_AVIS_MINIMUM_MOYENNE,
        "quantite_max": min(QUANTITE_MAX, choisie.disponible) if choisie else 0,
        # LOT 02 : bouton « Réserver » seulement si le parcours est activé en base et l'article réservable.
        "resa_possible": resa_services.reservable(choisie),
    }


@require_GET
def produit(request, slug):
    contexte = _contexte(request)
    marche = contexte["marche"]
    obj = vitrine.produit(marche, slug)
    if obj is None:  # brouillon, archivé, hors marché ou inconnu
        raise Http404
    # « Complétez votre rituel » : recommandations déterministes (règle publique : catalog/recommandations.py).
    associes = recommandations.recommander(marche, produit=obj, limite=4)
    avis_services.noter([p for p, _raisons in associes])
    return render(
        request,
        "storefront/produit.html",
        {
            **contexte,
            **contexte_fiche(marche, obj, request.GET.get("variante")),
            "zones": vitrine.zones(marche, obj),
            "noindex": "variante" in request.GET,
            "avis": avis_services.publies(obj),
            "associes": associes,
        },
    )


@require_GET
@cache_control(public=True, max_age=3600)
def robots(request):
    lignes = [
        "User-agent: *",
        "Disallow: /panier",
        "Disallow: /commande",
        "Disallow: /suivi",
        "Disallow: /api/",
        "Disallow: /*?variante=",
        "",
    ]
    return HttpResponse("\n".join(lignes), content_type="text/plain; charset=utf-8")


def _mise_en_avant(request):
    """Même ouverture que l'accueil web : campagne en cours, sinon collection mise en avant."""
    campagne = campagne_affichee()
    if campagne is not None:
        visuel, titre = campagne.visuel, campagne.titre
        sur = campagne.collection.nom if campagne.collection_id else campagne.produit.nom
        cible = (
            {"collectionId": campagne.collection.slug}
            if campagne.collection_id
            else {"productId": campagne.produit.slug}
        )
    else:
        collection = vitrine.collections_publiees().filter(mise_en_avant=True).first()
        if collection is None:
            return {}
        visuel, titre, sur, cible = collection.visuel, "", collection.nom, {"collectionId": collection.slug}
    return {
        "featured": {
            "title": titre,
            "eyebrow": sur,
            "imageUrl": request.build_absolute_uri(url_derive(visuel, 640)) if _diffusable(visuel) else None,
            "demo": bool(visuel and visuel.est_demo),
            **cible,
        }
    }


@require_GET
@cache_control(public=True, max_age=60)
def api_catalogue(request):
    """Contrat mobile (mobile/README.md) : GET /catalog."""
    marche = marche_actif()
    if marche is None:
        return JsonResponse({"currency": None, "products": [], "zones": []}, status=503)
    zones = list(vitrine.zones(marche))
    produits = []
    for p in vitrine.lire_compositions(list(vitrine.produits(marche))):
        media = vitrine.image_principale(p)
        entree = {
            "id": p.slug,
            "name": p.nom,
            "category": p.categorie.nom,
            "description": p.accroche,
            "imageUrl": request.build_absolute_uri(url_derive(media, 640)) if _diffusable(media) else None,
            "variants": [
                {"sku": v.sku, "label": v.libelle, "amount": v.montant, "available": v.disponible > 0}
                for v in p.variantes_vendues
            ],
            "demo": p.est_demo,
        }
        autorisees = [z.slug for z in p.zones_autorisees.all()]
        if autorisees:
            entree["zoneIds"] = [z.slug for z in zones if z.slug in autorisees]
        produits.append(entree)
    reponse = JsonResponse(
        {
            **_mise_en_avant(request),
            "country": marche.code,
            "currency": marche.devise,
            "products": produits,
            "zones": [
                {"id": z.slug, "label": z.libelle, "fee": z.frais, "delay": z.delai, "areas": z.quartiers}
                for z in zones
            ],
        },
        json_dumps_params={"ensure_ascii": False},
    )
    reponse["X-Robots-Tag"] = "noindex"
    return reponse
