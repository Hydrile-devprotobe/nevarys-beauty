"""Marques et familles olfactives (D16) : administrées par Catalogue et Communication, jamais inventées."""

from django.contrib import messages
from django.db.models import Count
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from catalog.models import FamilleOlfactive, Marque
from operations.models import AuditEvent, journaliser

from .catalogue import permission
from .formulaires import ReferentielForm

GENRES = {
    "marque": (Marque, "Marque", "Marques"),
    "famille": (FamilleOlfactive, "Famille olfactive", "Familles olfactives"),
}


def _genre(genre):
    if genre not in GENRES:
        raise Http404
    return GENRES[genre]


@require_http_methods(["GET"])
@permission("accounts.gerer_catalogue")
def liste(request):
    blocs = []
    for cle, (modele, _singulier, pluriel) in GENRES.items():
        blocs.append({"cle": cle, "titre": pluriel, "elements": modele.objects.annotate(nb=Count("produits"))})
    return render(request, "workshop/catalogue/referentiels.html", {"actif": "referentiels", "blocs": blocs})


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_catalogue")
def edition(request, genre, pk=None):
    modele, singulier, _pluriel = _genre(genre)
    instance = modele.objects.filter(pk=pk).first() if pk else None
    if pk and instance is None:
        raise Http404
    form = ReferentielForm(request.POST or None, modele=modele, instance=instance)
    if request.method == "POST" and form.is_valid():
        creation = instance is None
        objet = form.enregistrer()
        journaliser(
            AuditEvent.Action.REFERENTIEL_MODIFIE,
            acteur=request.user,
            cible=objet,
            operation="creation" if creation else "modification",
            visible=objet.actif,
        )
        messages.success(request, _("%(t)s enregistrée.") % {"t": singulier})
        return redirect("workshop:referentiels")
    return render(
        request,
        "workshop/catalogue/referentiel.html",
        {"actif": "referentiels", "form": form, "genre": genre, "singulier": singulier, "instance": instance},
    )
