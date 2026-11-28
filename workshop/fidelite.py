"""WORKSHOP — NÉVARYS PRIVILÈGE (D07) : règles, points, niveaux, récompenses, historique. Direction uniquement
(`gerer_fidelite`) ; les offres VIP relèvent du rôle Catalogue et Communication (`gerer_promotions`)."""

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from customers.models import Client
from loyalty import parrainage as parrainages
from loyalty import services
from loyalty.models import (
    Niveau,
    ParametresFidelite,
    Parrainage,
    Recompense,
    StatutParrainage,
    TransactionPoints,
    TypeTransaction,
)
from operations.models import AuditEvent, journaliser
from promotions.models import Promotion

from .catalogue import permission
from .formulaires import ParametresFideliteForm, RecompenseForm

PERM = "accounts.gerer_fidelite"


@require_http_methods(["GET"])
@permission(PERM)
def tableau(request):
    return render(
        request,
        "workshop/fidelite/tableau.html",
        {"actif": "fidelite", "indic": services.indicateurs(), "parametres": ParametresFidelite.charger()},
    )


@require_http_methods(["GET", "POST"])
@permission(PERM)
def regles(request):
    parametres = ParametresFidelite.charger()
    form = ParametresFideliteForm(request.POST or None, instance=parametres)
    if request.method == "POST":
        if form.is_valid():
            avant = {k: getattr(ParametresFidelite.charger(), k) for k in form.fields}
            with transaction.atomic():
                form.save()
                apres = {k: getattr(parametres, k) for k in form.fields}
                modifies = {k: [avant[k], apres[k]] for k in form.fields if avant[k] != apres[k]}
                journaliser(
                    AuditEvent.Action.FIDELITE,
                    acteur=request.user,
                    evenement="regles_modifiees",
                    modifications=modifies,
                )
            messages.success(
                request,
                _("Règles enregistrées : elles s'appliquent aux prochains gains, pas aux points déjà crédités."),
            )
            return redirect("workshop:fidelite_regles")
    return render(
        request, "workshop/fidelite/regles.html", {"actif": "fidelite_regles", "form": form, "parametres": parametres}
    )


@require_POST
@permission(PERM)
def activation(request):
    """Ouverture commerciale (points, parrainage) : décision de la Direction, tracée, réversible."""
    action = request.POST.get("action", "")
    if action not in ("ouvrir", "fermer", "parrainage_ouvrir", "parrainage_fermer"):
        messages.error(request, _("Action inconnue."))
        return redirect("workshop:fidelite_regles")
    with transaction.atomic():
        parametres = ParametresFidelite.objects.select_for_update().get_or_create(pk=1)[0]
        if action.startswith("parrainage"):
            parametres.parrainage_actif = action == "parrainage_ouvrir"
            parametres.save(update_fields=["parrainage_actif", "maj_le"])
            journaliser(
                AuditEvent.Action.FIDELITE,
                acteur=request.user,
                evenement="parrainage_ouvert" if parametres.parrainage_actif else "parrainage_ferme",
            )
            messages.success(
                request,
                _("Parrainage ouvert : les nouveaux comptes peuvent être rattachés à un parrain.")
                if parametres.parrainage_actif
                else _("Parrainage fermé : plus de nouveau rattachement ; les parrainages en cours restent suivis."),
            )
        else:
            parametres.actif = action == "ouvrir"
            parametres.save(update_fields=["actif", "maj_le"])
            journaliser(
                AuditEvent.Action.FIDELITE, acteur=request.user, evenement="ouvert" if parametres.actif else "ferme"
            )
            messages.success(
                request,
                _("Programme ouvert : les prochaines livraisons créditent des points.")
                if parametres.actif
                else _("Programme fermé : plus aucun gain ni échange ; les points acquis sont conservés."),
            )
    return redirect("workshop:fidelite_regles")


@require_http_methods(["GET", "POST"])
@permission(PERM)
def points(request):
    email = (request.GET.get("q") or request.POST.get("email") or "").strip().lower()
    client = Client.objects.filter(email__iexact=email, supprime_le__isnull=True).first() if email else None
    erreur = ""
    if client is not None and request.method == "POST":
        try:
            services.ajuster(client, int(request.POST.get("points", "0")), request.POST.get("motif", ""), request.user)
            messages.success(request, _("Ajustement enregistré."))
            return redirect(f"{request.path}?q={client.email}")
        except ValueError:
            erreur = _("Saisissez un nombre entier de points (négatif pour retirer).")
        except services.FideliteRefusee as refus:
            erreur = str(refus)
    contexte = {"actif": "fidelite_points", "q": email, "client": client, "erreur": erreur}
    if client is not None:
        journaliser(AuditEvent.Action.FIDELITE, acteur=request.user, cible=client, evenement="consultation")
        contexte.update(
            solde=services.solde(client),
            progression=services.progression(client),
            lots=client.transactions_points.filter(restant__gt=0).order_by("expire_le"),
            mouvements=client.transactions_points.all()[:20],
        )
    return render(request, "workshop/fidelite/points.html", contexte)


@require_http_methods(["GET"])
@permission(PERM)
def niveaux(request):
    parametres = ParametresFidelite.charger()
    liste = services.membres()
    comptes = {n: 0 for n in Niveau.values}
    for _email, _montant, niveau in liste:
        comptes[niveau] += 1
    return render(
        request,
        "workshop/fidelite/niveaux.html",
        {
            "actif": "fidelite_niveaux",
            "parametres": parametres,
            "paliers": [(Niveau(n).label, parametres.seuil(n), comptes[n]) for n in Niveau.values],
            "membres": liste[:50],
            "total": len(liste),
        },
    )


@require_http_methods(["GET"])
@permission(PERM)
def recompenses(request):
    return render(
        request,
        "workshop/fidelite/recompenses.html",
        {
            "actif": "fidelite_recompenses",
            "recompenses": Recompense.objects.all(),
            "parametres": ParametresFidelite.charger(),
        },
    )


@require_http_methods(["GET", "POST"])
@permission(PERM)
def recompense(request, pk=None):
    objet = get_object_or_404(Recompense, pk=pk) if pk else None
    form = RecompenseForm(request.POST or None, instance=objet)
    if request.method == "POST" and form.is_valid():
        enregistree = form.save()
        journaliser(
            AuditEvent.Action.FIDELITE,
            acteur=request.user,
            cible=enregistree,
            evenement="recompense_creee" if objet is None else "recompense_modifiee",
        )
        messages.success(request, _("Récompense enregistrée."))
        return redirect("workshop:fidelite_recompenses")
    return render(
        request,
        "workshop/fidelite/recompense.html",
        {"actif": "fidelite_recompenses", "form": form, "objet": objet, "parametres": ParametresFidelite.charger()},
    )


@require_http_methods(["GET"])
@permission(PERM)
def historique(request):
    qs = TransactionPoints.objects.select_related("client", "commande")
    type_ = request.GET.get("type", "")
    if type_ in TypeTransaction.values:
        qs = qs.filter(type=type_)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(client__email__icontains=q)
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    return render(
        request,
        "workshop/fidelite/historique.html",
        {"actif": "fidelite_historique", "page": page, "type": type_, "q": q, "types": TypeTransaction.choices},
    )


@require_http_methods(["GET"])
@permission("accounts.gerer_promotions")
def offres_vip(request):
    offres = Promotion.objects.exclude(niveau_minimum="").order_by("-cree_le")
    return render(
        request,
        "workshop/fidelite/offres.html",
        {
            "actif": "offres_vip",
            "offres": offres,
            "parametres": ParametresFidelite.charger(),
            "niveaux": Niveau.choices[1:],
        },
    )


@require_http_methods(["GET"])
@permission(PERM)
def parrainage(request):
    qs = Parrainage.objects.select_related("parrain", "filleul")
    statut = request.GET.get("statut", "")
    if statut in StatutParrainage.values:
        qs = qs.filter(statut=statut)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(parrain__email__icontains=q) | qs.filter(filleul__email__icontains=q)
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    total = Parrainage.objects.count()
    convertis = Parrainage.objects.filter(statut=StatutParrainage.CONVERTI)
    return render(
        request,
        "workshop/fidelite/parrainage.html",
        {
            "actif": "fidelite_parrainage",
            "page": page,
            "statut": statut,
            "q": q,
            "statuts": StatutParrainage.choices,
            "parametres": ParametresFidelite.charger(),
            "total": total,
            "nb_convertis": convertis.count(),
            "taux": round(convertis.count() * 100 / total) if total else 0,
            "points": sum(p.points_parrain + p.points_filleul for p in convertis),
        },
    )


@require_http_methods(["GET", "POST"])
@permission(PERM)
def conversions(request):
    if request.method == "POST":
        parrainage_obj = get_object_or_404(Parrainage, pk=request.POST.get("pk"))
        decision = request.POST.get("decision")
        if decision not in ("accepter", "refuser") or parrainage_obj.statut != StatutParrainage.SUSPECT:
            messages.error(request, _("Décision impossible pour l'état actuel du parrainage."))
        else:
            parrainages.decider(parrainage_obj, decision == "accepter", request.user, request.POST.get("motif", ""))
            messages.success(request, _("Décision enregistrée."))
        return redirect("workshop:fidelite_conversions")
    return render(
        request,
        "workshop/fidelite/conversions.html",
        {
            "actif": "fidelite_conversions",
            "suspects": Parrainage.objects.filter(statut=StatutParrainage.SUSPECT).select_related(
                "parrain", "filleul", "commande"
            ),
            "recents": Parrainage.objects.exclude(
                statut__in=[StatutParrainage.EN_ATTENTE, StatutParrainage.SUSPECT]
            ).select_related("parrain", "filleul")[:30],
            "parametres": ParametresFidelite.charger(),
        },
    )
