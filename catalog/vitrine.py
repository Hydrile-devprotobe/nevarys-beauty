"""Lecture publique du catalogue : une seule source pour BEAUTY et GET /catalog.

Seuls les produits publiés dont au moins une variante active a un prix sur
le marché actif sont exposés. Brouillons, archives, variantes inactives et
prix d'autres marchés n'apparaissent jamais.
"""

import re
from datetime import timedelta

from django.db.models import (
    Count,
    F,
    IntegerField,
    Max,
    Min,
    OuterRef,
    Prefetch,
    Q,
    Subquery,
    Sum,
    Value,
    prefetch_related_objects,
)
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import (
    Categorie,
    Collection,
    ComposantVariante,
    FamilleOlfactive,
    ImageProduit,
    Marque,
    Nature,
    Prix,
    Produit,
    Statut,
    Variante,
    ZoneLivraison,
)


def _filtre_vendable(marche, prefixe="variantes__"):
    return Q(**{f"{prefixe}actif": True, f"{prefixe}prix__marche": marche})


def _ventes_recentes(marche):
    """Quantités vendues par produit : commandes payées sur la période configurée du marché (D16)."""
    from orders.models import LigneCommande  # import tardif : orders dépend de catalog

    debut = timezone.now() - timedelta(days=marche.meilleures_ventes_jours)
    lignes = (
        LigneCommande.objects.filter(
            variante__produit=OuterRef("pk"), commande__statut_paiement="paye", commande__paye_le__gte=debut
        )
        .values("variante__produit")
        .annotate(total=Sum("quantite"))
        .values("total")
    )
    return Coalesce(Subquery(lignes, output_field=IntegerField()), Value(0))


def produits(
    marche,
    *,
    categorie=None,
    recherche="",
    disponibles=False,
    tri="selection",
    marque=None,
    famille_olfactive=None,
    prix_min=None,
    prix_max=None,
    concentrations=(),
    formats=(),
    natures=(Nature.SIMPLE,),
):
    """Produits vendus. Par défaut seuls les produits simples : coffrets et Box ont leurs propres pages."""
    if marche is None:
        return Produit.objects.none()
    qs = (
        Produit.objects.vendus(marche)
        .filter(nature__in=natures)
        .select_related("categorie")
        .annotate(
            prix_min=Min("variantes__prix__montant", filter=_filtre_vendable(marche)),
            disponible_total=Sum(
                F("variantes__stock_physique") - F("variantes__stock_reserve"), filter=_filtre_vendable(marche)
            ),
        )
        .prefetch_related(
            Prefetch("images", queryset=ImageProduit.objects.select_related("media").order_by("ordre", "id")),
            Prefetch("variantes", queryset=variantes_vendues_qs(marche), to_attr="variantes_vendues"),
            "zones_autorisees",
        )
    )
    if categorie is not None:
        qs = qs.filter(categorie=categorie)
    if marque is not None:
        qs = qs.filter(marque=marque)
    if famille_olfactive is not None:
        qs = qs.filter(famille_olfactive=famille_olfactive)
    if concentrations:
        qs = qs.filter(concentration__in=concentrations)
    if formats:  # sous-requête : filtrer la jointure changerait le prix minimum et le stock annotés
        qs = qs.filter(pk__in=variantes_vendues_qs(marche).filter(contenance__in=formats).values("produit_id"))
    if prix_min is not None:
        qs = qs.filter(prix_min__gte=prix_min)
    if prix_max is not None:
        qs = qs.filter(prix_min__lte=prix_max)
    if recherche:
        qs = qs.filter(Q(nom__icontains=recherche) | Q(categorie__nom__icontains=recherche))
    if disponibles:
        qs = qs.filter(disponible_total__gt=0)
    if tri == "nouveautes":  # dernière mise en ligne d'abord (date de publication, à défaut de création)
        return qs.order_by(F("publie_le").desc(nulls_last=True), "-cree_le", "nom")
    if tri == "meilleures-ventes":
        return qs.annotate(ventes=_ventes_recentes(marche)).order_by("-ventes", "categorie__ordre", "nom")
    ordre = {"prix-asc": ["prix_min", "nom"], "prix-desc": ["-prix_min", "nom"]}.get(tri, ["categorie__ordre", "nom"])
    return qs.order_by(*ordre)


def variantes_vendues_qs(marche):
    return (
        Variante.objects.filter(actif=True, prix__marche=marche)
        .annotate(montant=Min("prix__montant", filter=Q(prix__marche=marche)))
        .order_by("ordre", "sku")
    )


def compositions_a_lire():
    """Lecture groupée d'une composition (composants et leurs composants), pour les pages d'affichage seulement."""
    elementaires = Prefetch(
        "composant__composants",
        queryset=ComposantVariante.objects.select_related("composant"),
        to_attr="composants_lus",
    )
    return Prefetch(
        "composants",
        queryset=ComposantVariante.objects.select_related("composant__produit").prefetch_related(elementaires),
        to_attr="composants_lus",
    )


def lire_compositions(produits):
    """Compositions des variantes vendues, lues en bloc pour l'affichage (la vente les relit toujours en base)."""
    prefetch_related_objects([v for p in produits for v in p.variantes_vendues], compositions_a_lire())
    return produits


def produit(marche, slug):
    return produits(marche).filter(slug=slug).first()


def categories(marche):
    """Catégories qui comptent au moins un produit vendu."""
    vendus = Produit.objects.vendus(marche).filter(nature=Nature.SIMPLE)
    return Categorie.objects.filter(produits__in=vendus).distinct().order_by("ordre", "nom")


def marques(marche):
    """Marques actives qui comptent au moins un produit vendu."""
    return Marque.objects.filter(actif=True, produits__in=Produit.objects.vendus(marche)).distinct()


def familles_olfactives(marche):
    return FamilleOlfactive.objects.filter(actif=True, produits__in=Produit.objects.vendus(marche)).distinct()


def concentrations(marche):
    """Concentrations renseignées sur au moins un produit vendu."""
    vendus = Produit.objects.vendus(marche).filter(nature=Nature.SIMPLE).exclude(concentration="")
    return list(vendus.order_by("concentration").values_list("concentration", flat=True).distinct())


def formats(marche, limite=6):
    """Contenances les plus courantes parmi les variantes en vente (telles que saisies au catalogue)."""
    vendus = Produit.objects.vendus(marche).filter(nature=Nature.SIMPLE)
    lignes = (
        Variante.objects.filter(actif=True, prix__marche=marche, produit__in=vendus)
        .exclude(contenance="")
        .values("contenance")
        .annotate(nb=Count("pk", distinct=True))
        .order_by("-nb", "contenance")[:limite]
    )
    volume = re.compile(r"\d+")
    return sorted(
        (ligne["contenance"] for ligne in lignes), key=lambda c: (int(m[0]) if (m := volume.match(c)) else 0, c)
    )


def bornes_prix(marche):
    """Prix le plus bas et le plus haut des produits simples en vente ; (0, 0) si la vitrine est vide."""
    bornes = produits(marche).aggregate(bas=Min("prix_min"), haut=Max("prix_min"))
    return bornes["bas"] or 0, bornes["haut"] or 0


def collections_publiees():
    return Collection.objects.filter(statut=Statut.PUBLIE).select_related("visuel")


def collection(marche, slug):
    obj = collections_publiees().filter(slug=slug).first()
    if obj is None:
        return None, []
    ordre = {cp.produit_id: cp.ordre for cp in obj.collectionproduit_set.all()}
    liste = sorted(produits(marche).filter(collections=obj), key=lambda p: (ordre.get(p.pk, 0), p.nom))
    return obj, liste


def zones(marche, produit=None):
    qs = ZoneLivraison.objects.livrables(marche) if marche else ZoneLivraison.objects.none()
    if produit is not None and produit.zones_autorisees.exists():
        qs = qs.filter(produits_autorises=produit)
    return qs


def image_principale(produit):
    images = list(produit.images.all())
    return images[0].media if images else None


def prix_variante(variante, marche):
    return Prix.objects.filter(variante=variante, marche=marche).values_list("montant", flat=True).first()
