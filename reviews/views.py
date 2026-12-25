"""BEAUTY : dépôt d'un avis depuis le suivi de commande (lien privé ou compte), sans nouvelle surface publique."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from core.pages import contexte_page
from orders.services import commande_par_jeton

from . import services
from .forms import AvisForm


@never_cache
@require_http_methods(["GET", "POST"])
def deposer(request, jeton, ligne_id):
    commande = commande_par_jeton(jeton)
    if commande is None:
        from django.http import Http404

        raise Http404
    ligne = get_object_or_404(commande.lignes.select_related("variante__produit", "avis"), pk=ligne_id)
    if getattr(ligne, "avis", None) is not None:
        messages.info(request, _("Vous avez déjà donné votre avis sur cet article."))
        return redirect("suivi", jeton=jeton)
    if not services.commande_evaluable(commande):
        messages.info(request, _("Vous pourrez donner votre avis une fois la commande livrée."))
        return redirect("suivi", jeton=jeton)
    form = AvisForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            services.deposer(
                ligne,
                form.cleaned_data["note"],
                form.cleaned_data["titre"],
                form.cleaned_data["texte"],
                getattr(request, "client", None),
            )
        except services.AvisRefuse as exc:
            form.add_error(None, str(exc))
        else:
            messages.success(request, _("Merci ! Votre avis sera publié après relecture par notre équipe."))
            return redirect("suivi", jeton=jeton)
    return render(
        request,
        "reviews/deposer.html",
        {**contexte_page(request), "form": form, "ligne": ligne, "jeton": jeton, "noindex": True, "actif": "suivi"},
    )
