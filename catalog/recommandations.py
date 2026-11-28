"""Recommandations déterministes (D04) : aucune IA, aucun apprentissage, aucun aléa.

Règle publique, la même pour tous : un produit est proposé s'il partage avec les « ancres » (le produit consulté,
ou les favoris et achats payés du client) au moins un critère. Score : souvent acheté avec une ancre (+4 par
commande, plafonné à 5) ; même famille olfactive (+3) ; même marque (+2) ; même catégorie (+1). Égalités
départagées par nom puis identifiant. Seuls les produits réellement en vente et en stock sont proposés.
"""

from collections import Counter

from django.utils.translation import gettext as _

from . import vitrine
from .models import Produit

CO_ACHAT_MAX = 5


def ancres_du_client(client):
    """Favoris et produits des commandes payées du client."""
    from orders.models import LigneCommande

    favoris = set(client.favoris.values_list("produit_id", flat=True))
    achetes = set(
        LigneCommande.objects.filter(commande__client=client, commande__statut_paiement="paye").values_list(
            "variante__produit_id", flat=True
        )
    )
    return favoris | achetes


def _co_achats(ancres):
    from orders.models import LigneCommande

    commandes = LigneCommande.objects.filter(
        commande__statut_paiement="paye", variante__produit_id__in=ancres
    ).values_list("commande_id", flat=True)
    autres = (
        LigneCommande.objects.filter(commande_id__in=set(commandes))
        .exclude(variante__produit_id__in=ancres)
        .values_list("commande_id", "variante__produit_id")
        .distinct()
    )
    return Counter(produit for _commande, produit in autres)


def recommander(marche, *, produit=None, client=None, limite=4):
    """Liste de (produit, [raisons]) triée de façon stable. Vide si aucune ancre."""
    ancres = set()
    if produit is not None:
        ancres.add(produit.pk)
    if client is not None:
        ancres |= ancres_du_client(client)
    if not ancres or marche is None:
        return []
    reference = list(Produit.objects.filter(pk__in=ancres).only("categorie_id", "marque_id", "famille_olfactive_id"))
    familles = {p.famille_olfactive_id for p in reference if p.famille_olfactive_id}
    marques = {p.marque_id for p in reference if p.marque_id}
    categories = {p.categorie_id for p in reference}
    co = _co_achats(ancres)
    notes = []
    for candidat in vitrine.produits(marche):
        if candidat.pk in ancres or not candidat.disponible_total:
            continue
        score, raisons = 0, []
        if co.get(candidat.pk):
            score += 4 * min(co[candidat.pk], CO_ACHAT_MAX)
            raisons.append(_("Souvent achetés ensemble"))
        if candidat.famille_olfactive_id in familles:
            score += 3
            raisons.append(_("Même famille olfactive"))
        if candidat.marque_id in marques:
            score += 2
            raisons.append(_("Même marque"))
        if candidat.categorie_id in categories:
            score += 1
            raisons.append(_("Même catégorie"))
        if score:
            notes.append((-score, candidat.nom.lower(), candidat.pk, candidat, raisons))
    notes.sort(key=lambda n: n[:3])
    return [(n[3], n[4]) for n in notes[:limite]]
