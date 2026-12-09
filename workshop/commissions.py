"""WORKSHOP — commissions d'affiliation SIMULÉES (rubriques Finance et Affiliés existantes, aucun nouveau menu).

Chaque action est vérifiée côté service (permission, quatre yeux, conflit d'intérêts) ; une adresse ne donne aucun
accès par elle-même. Aucune donnée client n'est affichée (références de commande seulement). Montants en FCFA.
"""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from commissions import apres_vente, rapprochement, services
from commissions.models import (
    Commission,
    ControleRapprochement,
    CorrectionAttribution,
    DossierRemboursementSimule,
    ParametresCommission,
    RegleCommission,
    StatutCommission,
    StatutRegle,
)

from .catalogue import permission

PAR_PAGE = 50


def _page(request, qs):
    return Paginator(qs, PAR_PAGE).get_page(request.GET.get("page"))


def _entier(valeur):
    try:
        return int(str(valeur).strip())
    except (TypeError, ValueError):
        return None


def _refus(request, refus):
    if refus.code == "permission":
        raise PermissionDenied from refus
    messages.error(request, refus.message)


@never_cache
@require_http_methods(["GET", "POST"])
@permission(services.PERM_VOIR)
def liste(request):
    if request.method == "POST":
        if not request.user.has_perm(services.PERM_TRAITER):
            raise PermissionDenied
        resultat = services.traiter_tout(par=request.user)
        messages.success(
            request,
            _("Traitement idempotent terminé : %(t)s vente(s), %(e)s erreur(s) isolée(s), %(i)s incohérence(s).")
            % {"t": resultat["traitees"], "e": resultat["erreurs"], "i": resultat["incoherences"]},
        )
        return redirect("workshop:commissions")
    filtre = request.GET.get("statut", "")
    qs = Commission.objects.select_related("affilie", "commande", "regle").order_by("-cree_le", "-id")
    if filtre in StatutCommission.values:
        qs = qs.filter(statut=filtre)
    totaux = Commission.objects.aggregate(
        attente=Sum("montant_net", filter=Q(statut=StatutCommission.EN_ATTENTE)),
        disponible=Sum("montant_net", filter=Q(statut=StatutCommission.DISPONIBLE)),
        bloquees=Count("id", filter=~Q(validation_bloquee="")),
    )
    return render(
        request,
        "workshop/commissions/liste.html",
        {
            "actif": "commissions",
            "page": _page(request, qs),
            "filtre": filtre,
            "parametres": f"statut={filtre}" if filtre in StatutCommission.values else "",
            "statuts": StatutCommission.choices,
            "totaux": totaux,
            "reglages": ParametresCommission.courants(),
            "peut_traiter": request.user.has_perm(services.PERM_TRAITER),
        },
    )


@never_cache
@require_http_methods(["GET"])
@permission(services.PERM_VOIR)
def detail(request, pk):
    commission = get_object_or_404(
        Commission.objects.select_related("affilie", "commande", "regle", "attribution"), pk=pk
    )
    ecritures = commission.ecritures.prefetch_related("lignes__compte").order_by("cree_le", "id")
    return render(
        request,
        "workshop/commissions/detail.html",
        {
            "actif": "commissions",
            "c": commission,
            "ecritures": ecritures,
            "historique": commission.historique.order_by("cree_le", "id"),
            "parts": services.parts_commission(commission),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@permission(services.PERM_VOIR)
def regles(request):
    p = ParametresCommission.courants()
    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action == "proposer":
                effet = (
                    parse_datetime(request.POST.get("effet_le", "") + ":00") if request.POST.get("effet_le") else None
                )
                if effet is None:
                    raise services.CommissionRefusee("date", _("Date d'effet obligatoire (AAAA-MM-JJTHH:MM)."))
                if timezone.is_naive(effet):
                    effet = timezone.make_aware(effet)
                plafond = _entier(request.POST.get("plafond_par_vente"))
                services.proposer_regle(
                    request.user,
                    version=request.POST.get("version", ""),
                    taux_pour_dix_mille=_entier(request.POST.get("taux_pour_dix_mille")),
                    delai_validation_jours=_entier(request.POST.get("delai_validation_jours")),
                    effet_le=effet,
                    motif=request.POST.get("motif", ""),
                    inclure_livraison=request.POST.get("inclure_livraison") == "on",
                    base_hors_taxes=request.POST.get("base_hors_taxes") == "on",
                    exclure_carte_cadeau=request.POST.get("exclure_carte_cadeau") == "on",
                    plafond_par_vente=plafond if plafond else None,
                    arrondi=request.POST.get("arrondi", "inferieur"),
                )
                messages.success(request, _("Version proposée : une autre personne habilitée doit l'approuver."))
            elif action == "approuver":
                services.approuver_regle(_entier(request.POST.get("regle")), acteur=request.user)
                messages.success(request, _("Version approuvée (hypothèse de simulation, non décision commerciale)."))
            elif action == "retirer":
                services.retirer_regle(
                    _entier(request.POST.get("regle")), acteur=request.user, motif=request.POST.get("motif", "")
                )
                messages.success(request, _("Version retirée : les commissions déjà calculées gardent leur règle."))
            elif action == "programme":
                if not request.user.has_perm(services.PERM_APPROUVER):
                    raise PermissionDenied
                actif = request.POST.get("actif") == "oui"
                if actif and not RegleCommission.objects.filter(statut=StatutRegle.APPROUVEE).exists():
                    raise services.CommissionRefusee("regle", _("Aucune règle approuvée : le calcul reste désactivé."))
                p.programme_actif = actif
                p.save(update_fields=["programme_actif", "maj_le"])
                from operations.models import AuditEvent, journaliser

                journaliser(AuditEvent.Action.COMMISSION, acteur=request.user, operation="programme", actif=actif)
                messages.success(request, _("Calcul simulé activé.") if actif else _("Calcul simulé désactivé."))
            else:
                raise services.CommissionRefusee("action", _("Action inconnue."))
        except services.CommissionRefusee as refus:
            _refus(request, refus)
        except RegleCommission.DoesNotExist:
            messages.error(request, _("Version introuvable."))
        return redirect("workshop:commissions_regles")
    return render(
        request,
        "workshop/commissions/regles.html",
        {
            "actif": "commissions_regles",
            "regles": RegleCommission.objects.select_related("proposee_par", "approuvee_par")[:50],
            "reglages": p,
            "peut_proposer": request.user.has_perm(services.PERM_PROPOSER),
            "peut_approuver": request.user.has_perm(services.PERM_APPROUVER),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@permission(services.PERM_VOIR)
def rapprochement_vue(request):
    resultat = None
    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action in ("lancer", "consigner"):
                resultat = rapprochement.rapprocher()
                if action == "consigner":
                    if not request.user.has_perm(services.PERM_RAPPROCHER):
                        raise PermissionDenied
                    controle = rapprochement.consigner(
                        resultat, acteur=request.user, arret_sur=request.POST.get("arret_sur") == "oui"
                    )
                    messages.info(request, _("Rapprochement consigné (n° %(n)s).") % {"n": controle.pk})
            elif action == "lever":
                rapprochement.lever_arret(acteur=request.user, motif=request.POST.get("motif", ""))
                messages.success(request, _("Arrêt sûr levé : aucune anomalie critique ne subsiste."))
                return redirect("workshop:commissions_rapprochement")
        except services.CommissionRefusee as refus:
            _refus(request, refus)
    return render(
        request,
        "workshop/commissions/rapprochement.html",
        {
            "actif": "commissions_rapprochement",
            "resultat": resultat,
            "controles": ControleRapprochement.objects.select_related("lance_par")[:20],
            "reglages": ParametresCommission.courants(),
            "peut_rapprocher": request.user.has_perm(services.PERM_RAPPROCHER),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@permission(services.PERM_VOIR)
def corrections(request):
    """Rubrique Affiliés : demandes de correction d'attribution (quatre yeux, motif et preuve)."""
    from affiliation.models import Affilie, AttributionVente

    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action == "demander":
                if not request.user.has_perm(services.PERM_DEMANDER_CORRECTION):
                    raise PermissionDenied
                reference = request.POST.get("commande", "").strip().upper()
                attribution = (
                    AttributionVente.objects.filter(
                        Q(commande__reference=reference) | Q(demande__reference=reference)
                    ).first()
                    if reference
                    else None
                )
                if attribution is None:
                    raise services.CommissionRefusee("introuvable", _("Aucune attribution pour cette référence."))
                code = request.POST.get("nouvel_affilie", "").strip().upper()
                nouvel = Affilie.objects.filter(code_public=code).first() if code else None
                if code and nouvel is None:
                    raise services.CommissionRefusee("affilie", _("Affilié introuvable."))
                services.demander_correction(
                    attribution.pk,
                    getattr(nouvel, "pk", None),
                    acteur=request.user,
                    motif=request.POST.get("motif", ""),
                    preuve=request.POST.get("preuve", ""),
                )
                messages.success(request, _("Demande enregistrée : une autre personne habilitée décidera."))
            elif action in ("approuver", "refuser"):
                services.decider_correction(
                    _entier(request.POST.get("correction")),
                    acteur=request.user,
                    approuver=action == "approuver",
                    motif=request.POST.get("motif", ""),
                )
                messages.success(request, _("Décision enregistrée ; écritures compensatoires appliquées si besoin."))
            else:
                raise services.CommissionRefusee("action", _("Action inconnue."))
        except services.CommissionRefusee as refus:
            _refus(request, refus)
        except CorrectionAttribution.DoesNotExist:
            messages.error(request, _("Demande introuvable."))
        return redirect("workshop:commissions_corrections")
    qs = CorrectionAttribution.objects.select_related(
        "attribution__commande", "attribution__demande", "ancien_affilie", "nouvel_affilie"
    ).order_by("-demandee_le", "-id")
    return render(
        request,
        "workshop/commissions/corrections.html",
        {
            "actif": "commissions_corrections",
            "page": _page(request, qs),
            "peut_demander": request.user.has_perm(services.PERM_DEMANDER_CORRECTION),
            "peut_decider": request.user.has_perm(services.PERM_DECIDER_CORRECTION),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@permission(services.PERM_APRES_VENTE)
def apres_vente_vue(request):
    """R-57 / R-58 : écarts clos à suivre et retours payés (dossiers simulés)."""
    from orders.models import Commande

    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action == "solder":
                apres_vente.solder_ecart(
                    _entier(request.POST.get("resolution")), acteur=request.user, note=request.POST.get("note", "")
                )
                messages.success(request, _("Écart marqué soldé hors plateforme (aucune opération réelle)."))
            elif action == "proposer":
                commande = Commande.objects.filter(reference=request.POST.get("commande", "")).first()
                if commande is None:
                    raise services.CommissionRefusee("introuvable", _("Commande introuvable."))
                apres_vente.proposer_dossier(
                    commande.pk,
                    acteur=request.user,
                    action=request.POST.get("type", ""),
                    montant=_entier(request.POST.get("montant")),
                    motif=request.POST.get("motif", ""),
                )
                messages.success(request, _("Dossier simulé proposé : une autre personne décidera."))
            elif action in ("approuver", "refuser"):
                apres_vente.decider_dossier(
                    _entier(request.POST.get("dossier")), acteur=request.user, approuver=action == "approuver"
                )
                messages.success(request, _("Décision enregistrée (simulation : rien n'est remboursé ici)."))
            else:
                raise services.CommissionRefusee("action", _("Action inconnue."))
        except services.CommissionRefusee as refus:
            _refus(request, refus)
        except DossierRemboursementSimule.DoesNotExist:
            messages.error(request, _("Dossier introuvable."))
        return redirect("workshop:commissions_apres_vente")
    from livraisons.models import ResolutionEcart

    return render(
        request,
        "workshop/commissions/apres_vente.html",
        {
            "actif": "commissions_apres_vente",
            "ecarts": apres_vente.ecarts_a_suivre()[:50],
            "retours": apres_vente.retours_payes()[:50],
            "dossiers": DossierRemboursementSimule.objects.select_related("commande")[:50],
            "_r": ResolutionEcart,
        },
    )
