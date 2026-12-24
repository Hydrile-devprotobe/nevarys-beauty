"""WORKSHOP — bloc financier (W104, W106, W107, W113, W114, W116) et tableau SAV (W117).
Direction (`rapprocher_paiements`).
Montants issus des mêmes services que l'analyse (définitions identiques, réconciliation affichée) ; aucune donnée
personnelle de client n'est affichée (références de commande seulement)."""

import csv
import io
from datetime import timedelta

from django.core.paginator import Paginator
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views.decorators.http import require_GET

from analytics import services
from orders.models import Commande, DemandeSAV, Operateur, StatutPaiement, StatutSAV
from payments.models import Remboursement, StatutRemboursement, StatutTentative, TentativePaiement, Versement

from . import pilotage_finance as ecran
from .catalogue import permission
from .indicateurs import Periode
from .pilotage import adresse, filtre
from .views import actions_autorisees

PERM = "accounts.rapprocher_paiements"


CONSERVES = ("periode", "mesure", "operateur", "statut", "q")
TRANSACTIONS_PAR_PAGE = 5
ACTIONS_FINANCE = (
    ("accounts.voir_finance", "workshop:encaissements", "w-carte", _l("Suivre les encaissements")),
    (PERM, "workshop:finance_remboursements", "w-boucle", _l("Suivre les remboursements")),
    (PERM, "workshop:finance_historique", "w-telecharger", _l("Exporter l’historique")),
    (PERM, "workshop:rapprochement", "w-banque", _l("Rapprocher les paiements")),
)


@require_GET
@permission(PERM)
def tableau(request):
    """W07 Financial Intelligence : consultation seule, mêmes définitions que les analyses."""
    periode = Periode(request.GET.get("periode"), defaut="30j")
    p = periode.bornes
    f, r = services.finances(p), services.reconciliation(p)
    mesure = "encaisse" if request.GET.get("mesure") == "encaisse" else "ca"
    qs = TentativePaiement.objects.select_related("commande").filter(cree_le__date__range=p).order_by("-cree_le", "-pk")
    if (operateur := request.GET.get("operateur")) in Operateur.values:
        qs = qs.filter(operateur=operateur)
    if (statut := request.GET.get("statut")) in StatutTentative.values:
        qs = qs.filter(statut=statut)
    if q := request.GET.get("q", "").strip()[:40]:
        qs = qs.filter(Q(reference_marchande__icontains=q) | Q(commande__reference__icontains=q))
    page = Paginator(qs, TRANSACTIONS_PAR_PAGE).get_page(request.GET.get("page"))
    return render(
        request,
        "workshop/finance/tableau.html",
        {
            "actif": "finance",
            "p": p,
            "periode": periode,
            "periode_suite": adresse(request, [c for c in CONSERVES if c != "periode"])[1:],
            "f": f,
            "r": r,
            "kpis": ecran.finances_kpis(
                f, services.finances(periode.avant), periode, ecran.commandes_en_anomalie().count()
            ),
            "mesures": [
                {"titre": titre, "url": adresse(request, CONSERVES, mesure=cle), "actif": cle == mesure}
                for cle, titre in (("ca", _("Chiffre d’affaires")), ("encaisse", _("Paiements reçus")))
            ],
            "courbe": ecran.courbe_revenus(periode, mesure),
            "repartition": ecran.repartition_paiements(periode),
            "page": page,
            "lignes": [{"t": t, "statut": ecran.STATUTS[t.statut]} for t in page.object_list],
            "filtres": [
                filtre(
                    request,
                    CONSERVES,
                    "operateur",
                    _("Moyen"),
                    "e-calque",
                    Operateur.choices,
                    _("Tous"),
                ),
                filtre(
                    request,
                    CONSERVES,
                    "statut",
                    _("Statut"),
                    "e-valide",
                    [(cle, titre) for cle, (_e, _s, titre) in ecran.STATUTS.items()],
                    _("Tous"),
                ),
            ],
            "conserves": [(c, request.GET[c]) for c in CONSERVES if c != "q" and request.GET.get(c)],
            "parametres": adresse(request, CONSERVES)[1:],
            "recherche": q,
            "a_rapprocher": ecran.a_rapprocher(),
            "a_verifier": Commande.objects.filter(statut_paiement=StatutPaiement.A_VERIFIER).count(),
            "remboursements_en_cours": Remboursement.objects.filter(statut=StatutRemboursement.DEMANDE).count(),
            "remboursements": ecran.derniers_remboursements(),
            "alertes": ecran.anomalies_et_alertes(),
            "actions": actions_autorisees(request.user, ACTIONS_FINANCE),
            "dernier_versement": Versement.objects.first(),
            "definitions": services.DEFINITIONS,
        },
    )


@require_GET
@permission(PERM)
def transactions(request):
    qs = TentativePaiement.objects.select_related("commande").order_by("-cree_le")
    statut = request.GET.get("statut", "")
    if statut in StatutTentative.values:
        qs = qs.filter(statut=statut)
    operateur = request.GET.get("operateur", "")
    if operateur in ("mtn", "orange"):
        qs = qs.filter(operateur=operateur)
    q = (request.GET.get("q") or "").strip()[:40]
    if q:
        qs = qs.filter(reference_marchande__icontains=q) | qs.filter(commande__reference__icontains=q)
    page = Paginator(qs, 40).get_page(request.GET.get("page"))
    return render(
        request,
        "workshop/finance/transactions.html",
        {
            "actif": "finance_transactions",
            "page": page,
            "statut": statut,
            "operateur": operateur,
            "q": q,
            "statuts": StatutTentative.choices,
        },
    )


@require_GET
@permission(PERM)
def transaction(request, pk):
    t = get_object_or_404(TentativePaiement.objects.select_related("commande"), pk=pk)
    return render(
        request,
        "workshop/finance/transaction.html",
        {
            "actif": "finance_transactions",
            "t": t,
            "remboursements": t.remboursements.all(),
            "ecart": t.montant_constate is not None and t.montant_constate != t.montant,
        },
    )


@require_GET
@permission(PERM)
def remboursements(request):
    qs = Remboursement.objects.select_related("commande", "cree_par").order_by("-cree_le")
    statut = request.GET.get("statut", "")
    if statut in StatutRemboursement.values:
        qs = qs.filter(statut=statut)
    page = Paginator(qs, 40).get_page(request.GET.get("page"))
    total = qs.exclude(statut=StatutRemboursement.ECHOUE).aggregate(t=Sum("montant"))["t"] or 0
    return render(
        request,
        "workshop/finance/remboursements.html",
        {
            "actif": "finance_remboursements",
            "page": page,
            "statut": statut,
            "statuts": StatutRemboursement.choices,
            "total": total,
        },
    )


@require_GET
@permission(PERM)
def versements(request):
    page = Paginator(Versement.objects.all(), 30).get_page(request.GET.get("page"))
    return render(request, "workshop/finance/versements.html", {"actif": "finance_versements", "page": page})


@require_GET
@permission(PERM)
def versement(request, pk):
    v = get_object_or_404(Versement, pk=pk)
    taux = round(v.commissions * 100 / v.montant_brut, 2) if v.montant_brut else 0
    return render(
        request,
        "workshop/finance/versement.html",
        {
            "actif": "finance_versements",
            "v": v,
            "taux": taux,
            "coherent": v.montant_brut - v.commissions == v.montant_net,
        },
    )


def _mensuel():
    """Totaux mensuels sur TOUTE la période (aucune limite arbitraire), avec les mêmes définitions que l'analyse."""
    base = Commande.objects.filter(statut_paiement=StatutPaiement.PAYE, annulee_le__isnull=True, numerique=False)
    lignes = {
        r["m"]: r
        for r in base.annotate(m=TruncMonth("paye_le"))
        .values("m")
        .annotate(
            n=Count("id"),
            brut=Sum(F("sous_total") + F("frais_livraison")),
            remises=Sum("remise"),
            carte=Sum("carte_cadeau"),
            encaisse=Sum("total"),
        )
    }
    rembourse = {
        r["m"]: r["t"]
        for r in Remboursement.objects.exclude(statut=StatutRemboursement.ECHOUE)
        .annotate(m=TruncMonth("cree_le"))
        .values("m")
        .annotate(t=Sum("montant"))
    }
    mois = sorted(set(lignes) | set(rembourse), reverse=True)
    sortie = []
    for m in mois:
        r = lignes.get(m, {})
        sortie.append(
            {
                "mois": m,
                "commandes": r.get("n", 0),
                "brut": r.get("brut", 0),
                "remises": r.get("remises", 0),
                "carte": r.get("carte", 0),
                "encaisse": r.get("encaisse", 0),
                "rembourse": rembourse.get(m, 0),
            }
        )
    return sortie


@require_GET
@permission(PERM)
def historique(request):
    if request.GET.get("format") == "csv":
        flux = io.StringIO()
        flux.write("﻿")
        w = csv.writer(flux, delimiter=";")
        w.writerow(
            [
                "Mois",
                "Commandes payées",
                "CA brut",
                "Remises",
                "Réglé par carte cadeau",
                "Encaissé Mobile Money",
                "Remboursements",
            ]
        )
        for m in _mensuel():
            w.writerow(
                [
                    m["mois"].strftime("%Y-%m"),
                    m["commandes"],
                    m["brut"],
                    m["remises"],
                    m["carte"],
                    m["encaisse"],
                    m["rembourse"],
                ]
            )
        reponse = HttpResponse(flux.getvalue().encode(), content_type="text/csv; charset=utf-8")
        reponse["Content-Disposition"] = 'attachment; filename="historique-financier-nevarys.csv"'
        reponse["Cache-Control"] = "private, no-store"
        return reponse
    lignes = _mensuel()
    return render(
        request,
        "workshop/finance/historique.html",
        {"actif": "finance_historique", "lignes": lignes, "definitions": services.DEFINITIONS},
    )


@require_GET
@permission("accounts.voir_commandes")
def tableau_sav(request):
    maintenant = timezone.now()
    ouvertes = DemandeSAV.objects.exclude(statut__in=[StatutSAV.CLOTUREE, StatutSAV.REFUSEE])
    par_type = list(DemandeSAV.objects.values("type").annotate(n=Count("id")))
    anciennes = (
        ouvertes.filter(cree_le__lt=maintenant - timedelta(days=3)).select_related("commande").order_by("cree_le")[:20]
    )
    return render(
        request,
        "workshop/finance/tableau_sav.html",
        {
            "actif": "sav_tableau",
            "total": DemandeSAV.objects.count(),
            "ouvertes": ouvertes.count(),
            "par_statut": list(DemandeSAV.objects.values_list("statut").annotate(n=Count("id"))),
            "par_type": [(DemandeSAV(type=x["type"]).get_type_display(), x["n"]) for x in par_type],
            "anciennes": anciennes,
            "libelles": dict(StatutSAV.choices),
        },
    )
