"""Contexte transmis à un futur fournisseur : données de catalogue publiques uniquement, bornées en taille."""

from catalog import vitrine

LIMITE = 40


def contexte_catalogue(marche):
    return [
        {
            "nom": p.nom,
            "categorie": p.categorie.nom,
            "marque": p.marque.nom if p.marque_id else "",
            "famille_olfactive": p.famille_olfactive.nom if p.famille_olfactive_id else "",
            "prix_min": p.prix_min,
            "devise": marche.devise,
        }
        for p in list(vitrine.produits(marche))[:LIMITE]
    ]
