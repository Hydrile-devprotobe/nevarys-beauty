"""WORKSHOP — rubrique Affiliés (LOT 04) : candidatures, affiliés, liens, attributions, anomalies, journal, réglages.

Permissions serveur : voir_affiliation (lecture, SANS coordonnées), gerer_affiliation (décisions, réglages, coordonnées
nécessaires à la validation), attribuer_affiliation (attribution manuelle motivée). Aucun nom, téléphone ni adresse de
CLIENT n'est affiché (références opaques de demande et de commande seulement). Aucun classement, aucune commission."""

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from affiliation import attribution, cycle, liens, second_facteur
from affiliation.models import (
    Affilie,
    AnomalieAffiliation,
    AttributionVente,
    LienAffilie,
    ParametresAffiliation,
    StatutAffilie,
    TypeAnomalie,
)
from commissions import services as commissions
from operations.models import AuditEvent, journaliser
from retraits import services as retraits

from .catalogue import permission
from .gouvernance import DOSSIERS, gouvernance
from .indicateurs import Periode
from .views import a_traiter_de

PAR_PAGE = 50

# Six premières actions autorisées, dans l'ordre de la maquette A06 ; chaque adresse reste protégée par sa propre vue.
ACTIONS_ADMINISTRATION = (
    (cycle.PERM_GERER, "workshop:affilies", "i-utilisateur", _l("Candidatures"), "#candidatures"),
    (cycle.PERM_VOIR, "workshop:affilies_liens", "i-lien", _l("Liens de partage"), ""),
    (retraits.PERM_VOIR, "workshop:retraits", "w-carte", _l("Retraits"), ""),
    (commissions.PERM_VOIR, "workshop:commissions", "e-pieces", _l("Commissions"), ""),
    (cycle.PERM_VOIR, "workshop:affilies_anomalies", "i-bouclier", _l("Contrôle des fraudes"), ""),
    (cycle.PERM_VOIR, "workshop:affilies_journal", "e-document", _l("Journal"), ""),
    (cycle.PERM_VOIR, "workshop:affilies_attributions", "e-sac", _l("Attributions"), ""),
    (cycle.PERM_VOIR, "workshop:affilies_liste", "e-groupe", _l("Tous les affiliés"), ""),
)


def _page(request, qs):
    return Paginator(qs, PAR_PAGE).get_page(request.GET.get("page"))


def _entier(valeur):
    try:
        return int(str(valeur).strip())
    except (TypeError, ValueError):
        return None


def _exiger_confirmation(request):
    """Refuser, suspendre et révoquer sont lourds de conséquences : case de confirmation obligatoire (côté serveur)."""
    if not request.user.has_perm(cycle.PERM_GERER):
        raise cycle.DecisionRefusee("permission", _("Action non autorisée pour votre rôle."))
    if (
        request.POST.get("action") in ("refuser", "suspendre", "revoquer", "demander_reinit_2f", "approuver_reinit_2f")
        and request.POST.get("confirme") != "oui"
    ):
        raise cycle.DecisionRefusee("confirmation", _("Cochez la case « Je confirme cette décision »."))


@never_cache
@require_http_methods(["GET", "POST"])
@permission(cycle.PERM_VOIR)
def candidatures(request):
    if request.method == "POST":
        try:
            _exiger_confirmation(request)
            cycle.decider(
                _entier(request.POST.get("affilie")),
                acteur=request.user,
                action=request.POST.get("action", ""),
                motif=request.POST.get("motif", ""),
            )
        except cycle.DecisionRefusee as refus:
            if refus.code == "permission":
                from django.core.exceptions import PermissionDenied

                raise PermissionDenied from refus
            messages.error(request, refus.message)
        except Affilie.DoesNotExist:
            messages.error(request, _("Affilié introuvable."))
        else:
            messages.success(request, _("Décision enregistrée."))
            return redirect("workshop:affilies")
    dossiers = Paginator(Affilie.objects.filter(statut__in=DOSSIERS).order_by("soumise_le", "cree_le"), PAR_PAGE)
    gerer = request.user.has_perm(cycle.PERM_GERER)
    if gerer:  # les coordonnées ne servent qu'à la validation : lecture journalisée (sans donnée personnelle)
        journaliser(AuditEvent.Action.AFFILIATION, acteur=request.user, operation="consultation_candidatures")
    periode = Periode(request.GET.get("periode"), defaut="30j")
    ecran = gouvernance(request.user, periode, reverse, a_traiter_de(request))
    dossiers.count = ecran["dossiers"]  # déjà compté par la synthèse : une requête de moins
    actions = [
        {"url": ancre or reverse(vue), "symbole": symbole, "libelle": libelle}
        for perm, vue, symbole, libelle, ancre in ACTIONS_ADMINISTRATION
        if request.user.has_perm(perm)
    ]
    return render(
        request,
        "workshop/affiliation/candidatures.html",
        {
            "actif": "affilies",
            "page": dossiers.get_page(request.GET.get("page")),
            "gerer": gerer,
            "periode": periode,
            "ecran": ecran,
            "actions": actions[:6],
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@permission(cycle.PERM_VOIR)
def liste(request):
    filtre = request.GET.get("statut", "")
    qs = Affilie.objects.annotate(
        nb_liens=Count("liens", filter=Q(liens__actif=True, liens__revoque_le__isnull=True), distinct=True),
        nb_attributions=Count("attributions", distinct=True),
    ).order_by("-cree_le")
    if filtre in StatutAffilie.values:
        qs = qs.filter(statut=filtre)
    return render(
        request,
        "workshop/affiliation/liste.html",
        {
            "actif": "affilies_liste",
            "page": _page(request, qs),
            "filtre": filtre,
            "parametres": f"statut={filtre}" if filtre in StatutAffilie.values else "",
            "statuts": StatutAffilie.choices,
            "gerer": request.user.has_perm(cycle.PERM_GERER),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@permission(cycle.PERM_VOIR)
def detail(request, code):
    affilie = get_object_or_404(Affilie, code_public=code)
    if request.method == "POST":
        try:
            _exiger_confirmation(request)
            action = request.POST.get("action", "")
            if action == "demander_reinit_2f":
                second_facteur.demander_reinitialisation(
                    affilie.pk, acteur=request.user, motif=request.POST.get("motif", "")
                )
            elif action in ("approuver_reinit_2f", "refuser_reinit_2f"):
                second_facteur.decider_reinitialisation(
                    affilie.pk,
                    request.POST.get("demande", ""),
                    acteur=request.user,
                    accepter=action == "approuver_reinit_2f",
                )
            else:
                cycle.decider(
                    affilie.pk,
                    acteur=request.user,
                    action=request.POST.get("action", ""),
                    motif=request.POST.get("motif", ""),
                )
        except (cycle.DecisionRefusee, second_facteur.SecondFacteurRefuse) as refus:
            if refus.code == "permission":
                from django.core.exceptions import PermissionDenied

                raise PermissionDenied from refus
            messages.error(request, refus.message)
        else:
            messages.success(request, _("Décision enregistrée."))
            return redirect("workshop:affilie", code=code)
    if request.user.has_perm(cycle.PERM_GERER):  # coordonnées visibles : consultation journalisée (sans donnée perso)
        journaliser(AuditEvent.Action.AFFILIATION, acteur=request.user, cible=affilie, operation="consultation_fiche")
    return render(
        request,
        "workshop/affiliation/detail.html",
        {
            "actif": "affilies_liste",
            "affilie": affilie,
            "historique": affilie.historique.select_related("par")[:50],
            "liens": affilie.liens.select_related("produit")[:50],
            "gerer": request.user.has_perm(cycle.PERM_GERER),
            "second_facteur": second_facteur.facteur(affilie.pk),
            "demande_2f": second_facteur.demande_en_attente(affilie),
            "peut_coordonnees": request.user.has_perm(cycle.PERM_GERER),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@permission(cycle.PERM_VOIR)
def liens_liste(request):
    if request.method == "POST":
        try:
            liens.revoquer_lien(_entier(request.POST.get("lien")), acteur=request.user)
        except liens.LienRefuse as refus:
            if refus.code == "permission":
                from django.core.exceptions import PermissionDenied

                raise PermissionDenied from refus
            messages.error(request, refus.message)
        except LienAffilie.DoesNotExist:
            messages.error(request, _("Lien introuvable."))
        else:
            messages.success(request, _("Lien révoqué."))
        return redirect("workshop:affilies_liens")
    qs = LienAffilie.objects.select_related("affilie", "produit").order_by("-cree_le")
    code = (request.GET.get("affilie") or "").strip().upper()[:12]
    if code:
        qs = qs.filter(affilie__code_public=code)
    return render(
        request,
        "workshop/affiliation/liens.html",
        {
            "actif": "affilies_liens",
            "page": _page(request, qs),
            "code": code,
            "gerer": request.user.has_perm(cycle.PERM_GERER),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@permission(cycle.PERM_VOIR)
def attributions(request):
    if request.method == "POST":
        if not request.user.has_perm(cycle.PERM_ATTRIBUER):
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        try:
            from reservations.models import DemandeReservation

            demande = DemandeReservation.objects.filter(
                reference=request.POST.get("demande", "").strip().upper()
            ).first()
            affilie = Affilie.objects.filter(code_public=request.POST.get("affilie", "").strip().upper()).first()
            if demande is None or affilie is None:
                raise attribution.AttributionRefusee("introuvable", _("Demande ou affilié introuvable."))
            attribution.attribuer_manuellement(
                demande.pk, affilie.pk, acteur=request.user, justification=request.POST.get("justification", "")
            )
        except attribution.AttributionRefusee as refus:
            if refus.code == "permission":
                from django.core.exceptions import PermissionDenied

                raise PermissionDenied from refus
            messages.error(request, refus.message)
        else:
            messages.success(request, _("Attribution enregistrée et journalisée."))
            return redirect("workshop:affilies_attributions")
    qs = AttributionVente.objects.select_related("affilie", "demande", "commande").order_by("-cree_le")
    return render(
        request,
        "workshop/affiliation/attributions.html",
        {
            "actif": "affilies_attributions",
            "page": _page(request, qs),
            "peut_attribuer": request.user.has_perm(cycle.PERM_ATTRIBUER),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@permission(cycle.PERM_VOIR)
def anomalies(request):
    if request.method == "POST":
        if not request.user.has_perm(cycle.PERM_GERER):
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        a = AnomalieAffiliation.objects.filter(
            pk=_entier(request.POST.get("anomalie")), traitee_le__isnull=True
        ).first()
        if a is not None:
            a.traitee_le, a.traitee_par = timezone.now(), request.user
            a.save(update_fields=["traitee_le", "traitee_par"])
            journaliser(AuditEvent.Action.AFFILIATION, acteur=request.user, operation="anomalie_traitee", type=a.type)
            messages.success(request, _("Anomalie marquée comme revue. Aucune sanction automatique n'est appliquée."))
        return redirect("workshop:affilies_anomalies")
    qs = AnomalieAffiliation.objects.select_related("affilie").order_by("traitee_le", "-cree_le")
    type_ = request.GET.get("type", "")
    if type_ in TypeAnomalie.values:
        qs = qs.filter(type=type_)
    return render(
        request,
        "workshop/affiliation/anomalies.html",
        {
            "actif": "affilies_anomalies",
            "page": _page(request, qs),
            "gerer": request.user.has_perm(cycle.PERM_GERER),
            "types": TypeAnomalie.choices,
            "filtre": type_ if type_ in TypeAnomalie.values else "",
            "parametres": f"type={type_}" if type_ in TypeAnomalie.values else "",
        },
    )


@never_cache
@require_http_methods(["GET"])
@permission(cycle.PERM_VOIR)
def journal(request):
    qs = AuditEvent.objects.filter(action=AuditEvent.Action.AFFILIATION).select_related("acteur").order_by("-cree_le")
    return render(
        request, "workshop/affiliation/journal.html", {"actif": "affilies_journal", "page": _page(request, qs)}
    )


@never_cache
@require_http_methods(["GET", "POST"])
@permission(cycle.PERM_GERER)
def reglages(request):
    p = ParametresAffiliation.courants()
    if request.method == "POST":
        avant = (p.candidatures_ouvertes, p.capture_publique, p.fenetre_jours, p.liens_max)
        fenetre, maximum = _entier(request.POST.get("fenetre_jours")), _entier(request.POST.get("liens_max"))
        if not (fenetre and 1 <= fenetre <= 90) or not (maximum and 1 <= maximum <= 50):
            messages.error(request, _("Fenêtre de 1 à 90 jours, liens de 1 à 50."))
        else:
            p.candidatures_ouvertes = request.POST.get("candidatures_ouvertes") == "1"
            p.capture_publique = request.POST.get("capture_publique") == "1"
            p.fenetre_jours, p.liens_max = fenetre, maximum
            p.save()
            journaliser(
                AuditEvent.Action.AFFILIATION,
                acteur=request.user,
                operation="reglages",
                avant=list(avant),
                apres=[p.candidatures_ouvertes, p.capture_publique, p.fenetre_jours, p.liens_max],
            )
            messages.success(request, _("Réglages pilotes enregistrés."))
            return redirect("workshop:affilies_reglages")
    return render(
        request,
        "workshop/affiliation/reglages.html",
        {"actif": "affilies_reglages", "p": p, "fenetre_effective": attribution.fenetre_effective_libelle()},
    )
