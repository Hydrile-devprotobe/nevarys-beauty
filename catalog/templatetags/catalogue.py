from django import template

register = template.Library()

ESPACE_FINE = " "


@register.filter
def fcfa(montant, libelle="FCFA"):
    """14500 → « 14 500 FCFA » (montant entier, espace fine insécable)."""
    if montant is None or montant == "":
        return ""
    return f"{int(montant):,}".replace(",", ESPACE_FINE) + " " + (libelle or "FCFA")


@register.filter
def milliers(nombre):
    """12480 → « 12 480 » (espace fine insécable)."""
    return f"{int(nombre):,}".replace(",", ESPACE_FINE)


@register.filter
def get_item(dictionnaire, cle):
    """Valeur d'un dictionnaire par clé dynamique (gabarits) ; faux si absente."""
    return (dictionnaire or {}).get(cle, False)


@register.simple_tag
def url_fiche(produit):
    """Adresse de la fiche publique : coffrets et Box ont leurs propres pages."""
    from django.urls import reverse

    nom = {"coffret": "coffret", "box": "box_detail"}.get(produit.nature, "produit")
    return reverse(nom, args=[produit.slug])
