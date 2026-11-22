"""WORKSHOP — médiathèque : dépôt, documentation, publication et retrait.

Droits : ``gerer_medias`` (Direction, Catalogue et Communication). Le retrait
exceptionnel d'un visuel encore en ligne est réservé à la Direction
(``gerer_equipe``). Originaux et aperçus ne sont servis que sur WORKSHOP.
"""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from media import services
from media.models import Media, StatutMedia
from media.traitement import importer
from operations.models import AuditEvent, journaliser

from .catalogue import permission
from .formulaires import MediaDepotForm, MediaDocumentationForm

PAR_PAGE = 24
FILTRES = {
    "": _("Tous les visuels"),
    "incomplet": _("À documenter"),
    "publie": _("Publiés"),
    "prive": _("Privés"),
    "demo": _("Démonstration"),
}


def _liste(filtre):
    qs = Media.objects.annotate(
        nb_produits=Count("images_produit", distinct=True),
        nb_collections=Count("collections", distinct=True),
        nb_campagnes=Count("campagnes", distinct=True),
    ).order_by("-cree_le", "-id")
    if filtre == "publie":
        qs = qs.filter(statut=StatutMedia.PUBLIE)
    elif filtre == "prive":
        qs = qs.filter(statut=StatutMedia.PRIVE)
    elif filtre == "demo":
        qs = qs.filter(est_demo=True)
    elif filtre == "incomplet":
        return [m for m in qs if not m.publiable]
    return qs


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_medias")
def medias(request):
    filtre = request.GET.get("filtre", "") if request.GET.get("filtre", "") in FILTRES else ""
    form = MediaDepotForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if form.is_valid():
            fichier = form.cleaned_data["fichier"]
            try:
                media = importer(
                    fichier.read(),
                    fichier.name,
                    alt=form.cleaned_data["alt"],
                    source=form.cleaned_data["source"],
                    droits=form.cleaned_data["droits"],
                    usage_site=form.cleaned_data["usage_site"],
                    usage_campagnes=form.cleaned_data["usage_campagnes"],
                    est_demo=form.cleaned_data["est_demo"],
                    auteur=request.user,
                )
            except ValidationError as exc:
                form.add_error("fichier", exc)
            else:
                if form.cleaned_data["droits_fin"]:
                    media.droits_fin = form.cleaned_data["droits_fin"]
                    media.save(update_fields=["droits_fin"])
                journaliser(AuditEvent.Action.MEDIA_AJOUTE, acteur=request.user, cible=media)
                messages.success(request, _("Visuel importé et réencodé. Il reste privé jusqu’à sa publication."))
                return redirect("workshop:media", cle=media.cle)
        messages.error(request, _("Le visuel n’a pas été importé. Corrigez les champs signalés."))
    page = Paginator(_liste(filtre), PAR_PAGE).get_page(request.GET.get("page"))
    return render(
        request,
        "workshop/medias/liste.html",
        {
            "actif": "medias",
            "page": page,
            "total": Media.objects.count(),
            "filtre": filtre,
            "filtres": FILTRES,
            "form": form,
        },
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_medias")
def media(request, cle):
    obj = get_object_or_404(Media, cle=cle)
    form = MediaDocumentationForm(request.POST or None, instance=obj)
    if request.method == "POST" and request.POST.get("action") == "documenter":
        if form.is_valid():
            modifie = form.save(commit=False)
            if obj.est_publie and not modifie.publiable:
                form.add_error(None, _("Un visuel publié reste documenté. Retirez-le d’abord pour le modifier ainsi."))
            else:
                modifie.save()
                journaliser(AuditEvent.Action.MEDIA_MODIFIE, acteur=request.user, cible=obj, champs=form.changed_data)
                messages.success(request, _("Documentation enregistrée."))
                return redirect("workshop:media", cle=obj.cle)
        obj.refresh_from_db()
    return render(
        request,
        "workshop/medias/detail.html",
        {
            "actif": "medias",
            "media": obj,
            "form": form,
            "usages": services.usages(obj),
            "manques": obj.manques_publication(),
            "peut_forcer": request.user.has_perm("accounts.gerer_equipe"),
        },
    )


@require_POST
@permission("accounts.gerer_medias")
def publier(request, cle):
    obj = get_object_or_404(Media, cle=cle)
    try:
        services.publier(obj, request.user)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(request, _("Dérivés publiés. Action tracée dans le journal."))
    return redirect("workshop:media", cle=obj.cle)


@require_POST
@permission("accounts.gerer_medias")
def retirer(request, cle):
    obj = get_object_or_404(Media, cle=cle)
    force = request.POST.get("exceptionnel") == "1"
    if force and not request.user.has_perm("accounts.gerer_equipe"):
        raise PermissionDenied
    try:
        services.retirer(obj, request.user, motif=request.POST.get("motif", ""), force=force)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(
            request, _("Visuel retiré : objets publics supprimés, ancienne adresse invalidée. Action tracée.")
        )
    return redirect("workshop:media", cle=obj.cle)
