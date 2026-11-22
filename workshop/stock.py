"""WORKSHOP — stock : lecture (voir_stock) et mouvements motivés (ajuster_stock)."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_http_methods

from catalog.models import Variante
from inventory import services
from inventory.models import TypeMouvement
from operations.models import AuditEvent, journaliser

from .catalogue import permission
from .formulaires import AjustementForm, ReceptionForm

FILTRES = {
    "rupture": Q(stock_physique__lte=F("stock_reserve")),
    "bas": Q(stock_physique__gt=F("stock_reserve"), stock_physique__lte=F("stock_reserve") + F("seuil_alerte")),
}


@require_GET
@permission("accounts.voir_stock")
def stock(request):
    filtre = request.GET.get("filtre", "")
    recherche = request.GET.get("q", "").strip()[:60]
    qs = Variante.objects.select_related("produit", "produit__categorie").order_by("produit__nom", "ordre", "sku")
    if filtre in FILTRES:
        qs = qs.filter(FILTRES[filtre], actif=True)
    if recherche:
        qs = qs.filter(Q(sku__icontains=recherche) | Q(produit__nom__icontains=recherche))
    return render(
        request,
        "workshop/stock/liste.html",
        {
            "actif": "stock",
            "variantes": qs,
            "filtre": filtre,
            "recherche": recherche,
            "peut_ajuster": request.user.has_perm("accounts.ajuster_stock"),
        },
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.voir_stock")
def variante(request, sku):
    variante = get_object_or_404(Variante.objects.select_related("produit"), sku=sku.upper())
    peut_ajuster = request.user.has_perm("accounts.ajuster_stock")
    ajustement = AjustementForm(prefix="ajuster")
    reception = ReceptionForm(prefix="recevoir")
    if request.method == "POST":
        if not peut_ajuster:
            raise PermissionDenied
        try:
            if "ajuster" in request.POST:
                ajustement = AjustementForm(request.POST, prefix="ajuster")
                if ajustement.is_valid():
                    d = ajustement.cleaned_data
                    mouvement = services.ajuster(variante.pk, d["quantite"], d["type"], d["motif"], auteur=request.user)
                    journaliser(
                        AuditEvent.Action.STOCK_AJUSTE,
                        acteur=request.user,
                        cible=variante,
                        quantite=d["quantite"],
                        type=d["type"],
                        motif=d["motif"],
                    )
                    messages.success(
                        request, _("Mouvement enregistré : stock physique %(n)d.") % {"n": mouvement.stock_apres}
                    )
                    return redirect("workshop:stock_variante", sku=variante.sku)
            elif "recevoir" in request.POST:
                reception = ReceptionForm(request.POST, prefix="recevoir")
                if reception.is_valid():
                    d = reception.cleaned_data
                    lot = services.recevoir_lot(
                        variante.pk,
                        d["numero"],
                        d["quantite"],
                        d["fournisseur"],
                        peremption=d["peremption"],
                        auteur=request.user,
                    )
                    journaliser(
                        AuditEvent.Action.STOCK_AJUSTE,
                        acteur=request.user,
                        cible=variante,
                        quantite=d["quantite"],
                        type=TypeMouvement.RECEPTION,
                        lot=lot.numero,
                    )
                    messages.success(request, _("Lot %(l)s reçu.") % {"l": lot.numero})
                    return redirect("workshop:stock_variante", sku=variante.sku)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        variante.refresh_from_db()
    return render(
        request,
        "workshop/stock/variante.html",
        {
            "actif": "stock",
            "variante": variante,
            "peut_ajuster": peut_ajuster,
            "ajustement": ajustement,
            "reception": reception,
            "mouvements": variante.mouvements.select_related("lot")[:50],
            "lots": variante.lots.all(),
        },
    )
