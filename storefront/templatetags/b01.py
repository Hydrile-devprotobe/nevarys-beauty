"""Présentation de l'accueil B01 : choix de l'icône d'une puce de catégorie (aucune logique métier)."""

from django import template

register = template.Library()

# Mots-clés de nom/slug de catégorie -> symbole du sprite (n-flacon, n-pot, n-pinceau, n-cheveux, n-diamant).
ICONES = (
    (("parfum", "brume", "cologne", "deodorant", "déodorant", "eau"), "n-flacon"),
    (("soin", "creme", "crème", "visage", "corps"), "n-pot"),
    (("maquill", "levre", "lèvre", "teint"), "n-pinceau"),
    (("cheveu", "capill"), "n-cheveux"),
)


@register.filter
def icone_categorie(categorie):
    cle = f"{getattr(categorie, 'slug', '')} {getattr(categorie, 'nom', '')}".lower()
    for mots, symbole in ICONES:
        if any(m in cle for m in mots):
            return symbole
    return "n-diamant"
