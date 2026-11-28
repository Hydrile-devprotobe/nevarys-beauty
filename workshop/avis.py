"""WORKSHOP : file de modération des avis et réponse officielle (D03). Rôle Catalogue et Communication."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from reviews import services
from reviews.forms import DecisionForm
from reviews.models import Avis, StatutAvis

from .catalogue import permission

PAR_PAGE = 30


@require_http_methods(["GET"])
@permission("accounts.gerer_catalogue")
def liste(request):
    statut = request.GET.get("statut", StatutAvis.EN_ATTENTE)
    if statut not in StatutAvis.values and statut != "tous":
        statut = StatutAvis.EN_ATTENTE
    avis = Avis.objects.select_related("produit", "ligne__commande")
    if statut != "tous":
        avis = avis.filter(statut=statut)
    compteurs = {s: Avis.objects.filter(statut=s).count() for s in StatutAvis.values}
    try:
        numero = max(1, int(request.GET.get("page", 1)))
    except ValueError:
        numero = 1
    debut = (numero - 1) * PAR_PAGE
    return render(
        request,
        "workshop/avis/liste.html",
        {
            "actif": "avis",
            "avis": list(avis[debut : debut + PAR_PAGE]),
            "statut": statut,
            "statuts": StatutAvis.choices,
            "compteurs": compteurs,
            "precedente": numero - 1 if numero > 1 else None,
            "suivante": numero + 1 if avis.count() > debut + PAR_PAGE else None,
        },
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_catalogue")
def detail(request, pk):
    avis = get_object_or_404(Avis.objects.select_related("produit", "ligne__commande"), pk=pk)
    if request.method == "POST":
        form = DecisionForm(request.POST)
        if form.is_valid():
            action = form.cleaned_data["action"]
            try:
                if action == "publier" and avis.statut in (StatutAvis.EN_ATTENTE, StatutAvis.REFUSE, StatutAvis.RETIRE):
                    services.publier(avis, request.user)
                    messages.success(request, _("Avis publié."))
                elif action == "refuser" and avis.statut == StatutAvis.EN_ATTENTE:
                    services.refuser(avis, request.user, form.cleaned_data["motif"])
                    messages.success(request, _("Avis refusé."))
                elif action == "retirer" and avis.statut == StatutAvis.PUBLIE:
                    services.refuser(avis, request.user, form.cleaned_data["motif"], retrait=True)
                    messages.success(request, _("Avis retiré de la boutique."))
                elif action == "repondre":
                    services.repondre(avis, request.user, form.cleaned_data["reponse"])
                    messages.success(request, _("Réponse enregistrée."))
                else:
                    messages.error(request, _("Cette action n'est pas possible pour l'état actuel de l'avis."))
            except services.AvisRefuse as exc:
                messages.error(request, str(exc))
        return redirect("workshop:avis_detail", pk=avis.pk)
    return render(
        request, "workshop/avis/detail.html", {"actif": "avis", "avis": avis, "commande": avis.ligne.commande}
    )
