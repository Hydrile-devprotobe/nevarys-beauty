from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from core.pages import contexte_page

from .fournisseurs import AssistantIndisponible, actif, fournisseur_actif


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
    return render(
        request,
        "assistant/page.html",
        {**contexte_page(request), "indisponible": indisponible, "noindex": True},
        status=200,
    )
