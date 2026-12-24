"""WORKSHOP — stock : lecture (voir_stock) et mouvements motivés (ajuster_stock)."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_http_methods

from catalog.models import Categorie, Collection, ComposantVariante, Variante, marche_actif
from inventory import services
from inventory.models import LotFournisseur, MouvementStock, TypeMouvement
from operations.models import AuditEvent, journaliser
from orders.models import Reservation, StatutReservation

from . import indicateurs
from .catalogue import permission
from .commandes import PAR_PAGE, _parametres_sans_page
from .formulaires import AjustementForm, ReceptionForm
from .indicateurs import Periode, voit_montants
from .pilotage import ETATS_STOCK, STOCK, alertes_stock, inventaire_kpis, repartition_stock
from .pilotage import filtre as filtre_de_liens

FILTRES = {**STOCK, "alerte": STOCK["rupture"] | STOCK["bas"]}
FILTRES_STOCK = ("filtre", "categorie", "collection", "q")
ARTICLES_PAR_PAGE = 20


@require_GET
@permission("accounts.voir_stock")
def stock(request):
    """W04 Inventory Control : niveaux, valeur, alertes et liste filtrée ; aucune écriture sur cet écran."""
    peut_ajuster = request.user.has_perm("accounts.ajuster_stock")
    reference = request.GET.get("reference", "").strip()[:64]
    if reference and peut_ajuster:  # « Enregistrer un mouvement » : la saisie motivée reste sur la page de la référence
        return redirect("workshop:stock_variante", sku=get_object_or_404(Variante, sku=reference.upper()).sku)
    filtre = request.GET.get("filtre", "")
    categorie = request.GET.get("categorie", "")
    collection = request.GET.get("collection", "")
    recherche = request.GET.get("q", "").strip()[:60]
    qs = Variante.objects.select_related("produit", "produit__categorie").order_by("produit__nom", "ordre", "sku")
    if filtre in FILTRES:
        # Coffrets et Box n'ont pas de stock propre (calculé d'après leurs composants) : jamais en alerte.
        qs = qs.filter(FILTRES[filtre], actif=True, produit__nature="simple")
    if categorie:
        qs = qs.filter(produit__categorie__slug=categorie)
    if collection:
        qs = qs.filter(produit__collections__slug=collection)
    if recherche:
        qs = qs.filter(Q(sku__icontains=recherche) | Q(produit__nom__icontains=recherche))
    compositions = Prefetch(
        "composants", ComposantVariante.objects.select_related("composant"), to_attr="composants_lus"
    )
    page = Paginator(qs.prefetch_related("produit__images__media", compositions), ARTICLES_PAR_PAGE).get_page(
        request.GET.get("page")
    )
    periode = Periode("7j")
    niveaux = indicateurs.stock(periode)
    alertes = niveaux["ruptures"] + niveaux["bas"]
    vue = reverse("workshop:stock")
    return render(
        request,
        "workshop/stock/liste.html",
        {
            "actif": "stock",
            "kpis": inventaire_kpis(niveaux, periode, marche_actif(), voit_montants(request.user)),
            "page": page,
            "lignes": [{"v": v, "etat": ETATS_STOCK[v.etat_stock]} for v in page.object_list],
            "onglets": [
                {"titre": _("Inventaire"), "url": vue, "actif": filtre != "alerte"},
                {"titre": _("Mouvements"), "url": reverse("workshop:stock_mouvements")},
                {"titre": _("Réservations"), "url": reverse("workshop:stock_reservations")},
                {"titre": _("Lots"), "url": reverse("workshop:stock_lots")},
                {
                    "titre": _("Alertes"),
                    "url": f"{vue}?filtre=alerte",
                    "actif": filtre == "alerte",
                    "nombre": alertes,
                },
            ],
            "filtres": [
                filtre_de_liens(
                    request,
                    FILTRES_STOCK,
                    "collection",
                    _("Collection"),
                    "e-calque",
                    Collection.objects.exclude(statut="archive").order_by("nom").values_list("slug", "nom"),
                    _("Toutes"),
                ),
                filtre_de_liens(
                    request,
                    FILTRES_STOCK,
                    "filtre",
                    _("Statut"),
                    "i-etiquette",
                    [("rupture", _("Rupture")), ("bas", _("Stock faible")), ("alerte", _("Toutes les alertes"))],
                    _("Tous"),
                ),
                filtre_de_liens(
                    request,
                    FILTRES_STOCK,
                    "categorie",
                    _("Catégorie"),
                    "w-cube",
                    Categorie.objects.order_by("ordre", "nom").values_list("slug", "nom"),
                    _("Toutes"),
                ),
            ],
            "conserves": [(c, request.GET[c]) for c in FILTRES_STOCK if c != "q" and request.GET.get(c)],
            "parametres": _parametres_sans_page(request),
            "recherche": recherche,
            "repartition": repartition_stock(),
            "alertes": alertes_stock(niveaux),
            "peut_ajuster": peut_ajuster,
            # Suggestions de saisie : les références que les filtres montrent, jamais d'autres.
            "references": qs.values_list("sku", "produit__nom") if peut_ajuster else [],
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
