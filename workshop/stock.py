"""WORKSHOP — stock : lecture (voir_stock) et mouvements motivés (ajuster_stock)."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_http_methods

from catalog.models import Variante
from inventory import services
from inventory.models import LotFournisseur, MouvementStock, TypeMouvement
from operations.models import AuditEvent, journaliser
from orders.models import Reservation, StatutReservation

from .catalogue import permission
from .commandes import PAR_PAGE, _parametres_sans_page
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
        # Coffrets et Box n'ont pas de stock propre (calculé d'après leurs composants) : jamais en alerte.
        qs = qs.filter(FILTRES[filtre], actif=True, produit__nature="simple")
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


# --- Vues d'ensemble (lecture seule) : mouvements, réservations, lots -------------------------


def _page(request, qs):
    return Paginator(qs, PAR_PAGE).get_page(request.GET.get("page"))


@require_GET
@permission("accounts.voir_stock")
def mouvements(request):
    """Journal global append-only des mouvements de stock."""
    type_ = request.GET.get("type", "")
    recherche = request.GET.get("q", "").strip()[:60]
    qs = MouvementStock.objects.select_related("variante", "variante__produit", "lot")
    if type_ in TypeMouvement.values:
        qs = qs.filter(type=type_)
    if recherche:
        qs = qs.filter(Q(variante__sku__icontains=recherche) | Q(variante__produit__nom__icontains=recherche))
    return render(
        request,
        "workshop/stock/mouvements.html",
        {
            "actif": "stock",
            "vue": "mouvements",
            "page": _page(request, qs),
            "parametres": _parametres_sans_page(request),
            "type": type_,
            "types": TypeMouvement.choices,
            "recherche": recherche,
        },
    )


@require_GET
@permission("accounts.voir_stock")
def reservations(request):
    """Stock réservé par les commandes (aucune donnée personnelle)."""
    statut = request.GET.get("statut", StatutReservation.ACTIVE)
    if statut not in (*StatutReservation.values, "toutes"):
        statut = StatutReservation.ACTIVE
    qs = Reservation.objects.select_related("commande", "variante", "variante__produit").order_by("-maj_le", "-id")
    if statut != "toutes":
        qs = qs.filter(statut=statut)
    return render(
        request,
        "workshop/stock/reservations.html",
        {
            "actif": "stock",
            "vue": "reservations",
            "page": _page(request, qs),
            "parametres": _parametres_sans_page(request),
            "statut": statut,
            "statuts": StatutReservation.choices,
            "voir_commandes": request.user.has_perm("accounts.voir_commandes"),
        },
    )


@require_GET
@permission("accounts.voir_stock")
def lots(request):
    """Lots fournisseurs de toutes les variantes ; « expiré » = date de péremption dépassée."""
    filtre = request.GET.get("filtre", "restants")
    qs = LotFournisseur.objects.select_related("variante", "variante__produit").order_by("-recu_le", "-id")
    if filtre == "restants":
        qs = qs.filter(quantite_restante__gt=0)
    elif filtre == "expires":
        qs = qs.filter(peremption__lt=timezone.localdate(), quantite_restante__gt=0)
    else:
        filtre = "tous"
    return render(
        request,
        "workshop/stock/lots.html",
        {
            "actif": "stock",
            "vue": "lots",
            "page": _page(request, qs),
            "parametres": _parametres_sans_page(request),
            "filtre": filtre,
            "aujourdhui": timezone.localdate(),
        },
    )
