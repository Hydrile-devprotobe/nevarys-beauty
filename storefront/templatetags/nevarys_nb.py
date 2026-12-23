"""Présentation BEAUTY (E02-G) : rubrique active des cinq entrées et icône d'une catégorie. Aucune logique métier."""

from django import template

register = template.Library()

RUBRIQUES = (
    ("accueil", ("accueil",)),
    ("boutique", ("boutique", "produit", "collection", "recherche", "panier", "commande", "resa_")),
    ("concierge", ("assistant", "contact", "faq", "aide", "retrouver", "suivi")),
    ("compte", ("compte", "fidelite", "parrainage", "abonnement")),
    ("univers", ("univers", "coffret", "box", "cartes_cadeaux", "carte_", "promotion", "conseil", "a_propos")),
)
ICONES = (
    (("parfum",), "n-flacon-rond"),
    (("brume", "cologne", "deodorant", "déodorant", "eau"), "n-flacon"),
    (("soin", "creme", "crème", "visage", "corps"), "n-lotus"),
    (("cosmet", "cosmét"), "n-pot"),
    (("maquill", "levre", "lèvre", "teint"), "n-pinceau"),
    (("cheveu", "capill"), "n-cheveux"),
    (("textile", "vestiaire", "foulard"), "n-cintre"),
)


@register.filter
def rubrique(vue):
    """Rubrique de navigation (Accueil, Boutique, Univers, Concierge, Mon espace) d'un nom de route, ou « »."""
    vue = vue or ""
    if vue == "collections":
        return "univers"
    return next((r for r, prefixes in RUBRIQUES if vue.startswith(prefixes)), "")


@register.filter
def icone_univers(categorie):
    cle = f"{getattr(categorie, 'slug', '')} {getattr(categorie, 'nom', '')}".lower()
    return next((symbole for mots, symbole in ICONES if any(m in cle for m in mots)), "n-diamant")
