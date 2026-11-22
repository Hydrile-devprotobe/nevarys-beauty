from django import template

register = template.Library()

ESPACE_FINE = " "


@register.filter
def fcfa(montant, libelle="FCFA"):
    """14500 → « 14 500 FCFA » (montant entier, espace fine insécable)."""
    if montant is None or montant == "":
        return ""
    return f"{int(montant):,}".replace(",", ESPACE_FINE) + " " + (libelle or "FCFA")
