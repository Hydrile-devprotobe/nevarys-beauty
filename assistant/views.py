from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from catalog import vitrine
from catalog.templatetags.catalogue import fcfa
from core.pages import contexte_page

from .fournisseurs import AssistantIndisponible, actif, fournisseur_actif


def budgets(marche):
    """Trois paliers arrondis à 5 000 FCFA, tirés des prix réellement en vente ; vide si l'écart est trop faible."""
    bas, haut = vitrine.bornes_prix(marche)
    un, deux = (round((bas + (haut - bas) * part / 3) / 5000) * 5000 for part in (1, 2))
    if not bas < un < deux < haut:
        return []
    return [
        (_("Moins de %s") % fcfa(un), f"prix_max={un}"),
        (f"{fcfa(un)} – {fcfa(deux)}", f"prix_min={un}&prix_max={deux}"),
        (_("Plus de %s") % fcfa(deux), f"prix_min={deux}"),
    ]


@never_cache
@require_http_methods(["GET", "POST"])
def page(request):
    """Interface préparée : tant qu'aucun fournisseur n'est actif, aucune question n'est traitée ni conservée."""
    indisponible = not actif()
    if request.method == "POST":
        try:
            fournisseur_actif().repondre("", [])
        except AssistantIndisponible:
            indisponible = True
    contexte = contexte_page(request)
    marche = contexte["marche"]
    if marche:
        contexte |= {"concentrations": vitrine.concentrations(marche), "budgets": budgets(marche)}
    return render(
        request,
        "assistant/page.html",
        {**contexte, "indisponible": indisponible, "noindex": True},
        status=200,
    )
