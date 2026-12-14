"""WORKSHOP — commissions d'affiliation SIMULÉES (rubriques Finance et Affiliés existantes, aucun nouveau menu).

Chaque action est vérifiée côté service (permission, quatre yeux, conflit d'intérêts) ; une adresse ne donne aucun
accès par elle-même. Aucune donnée client n'est affichée (références de commande seulement). Montants en FCFA.
Les décisions lourdes exigent une case de confirmation (contrôlée côté serveur) ; une saisie refusée est réaffichée
avec l'erreur à côté du champ concerné (statut 400), sans perte de la saisie.
"""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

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
    ActivationSensible,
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


def _confirmer(request):
    """Décision lourde : case « Je confirme » obligatoire, vérifiée côté serveur."""
    if request.POST.get("confirme") != "oui":
        raise services.CommissionRefusee("confirmation", _("Cochez « Je confirme cette décision » pour continuer."))


def _taux_pour_dix_mille(valeur):
    """« 5 », « 5,25 » ou « 5.25 » (pour cent) → 500, 525 ; None si illisible."""
    try:
        pourcent = Decimal(str(valeur or "").strip().replace(",", ".").replace("%", ""))
    except InvalidOperation:
        return None
    if not pourcent.is_finite() or abs(pourcent) > 1000:
        return None
    return int((pourcent * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


@never_cache
@require_http_methods(["GET", "POST"])
@permission(services.PERM_VOIR)
def liste(request):
    if request.method == "POST":
        if not request.user.has_perm(services.PERM_TRAITER):
            raise PermissionDenied
        try:
            _confirmer(request)
        except services.CommissionRefusee as refus:
            _refus(request, refus)
            return redirect("workshop:commissions")
        resultat = services.traiter_tout(par=request.user)
        messages.success(
            request,
            _("Traitement terminé : %(t)s vente(s) examinée(s), %(e)s erreur(s) isolée(s), %(i)s incohérence(s).")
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
        bloquees=Count("id", filter=~Q(validation_bloquee="") | Q(gelee_le__isnull=False)),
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
@require_http_methods(["GET", "POST"])
@permission(services.PERM_VOIR)
def detail(request, pk):
    commission = get_object_or_404(
        Commission.objects.select_related("affilie", "commande", "regle", "attribution", "gelee_par"), pk=pk
    )
    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            _confirmer(request)
            if action == "geler":
                services.geler_commission(commission.pk, acteur=request.user, motif=request.POST.get("motif", ""))
                messages.success(request, _("Validation gelée : une autre personne habilitée pourra la lever."))
            elif action == "degeler":
                services.degeler_commission(commission.pk, acteur=request.user, motif=request.POST.get("motif", ""))
                messages.success(request, _("Gel levé."))
            else:
                raise services.CommissionRefusee("action", _("Action inconnue."))
        except services.CommissionRefusee as refus:
            _refus(request, refus)
        return redirect("workshop:commission", pk=commission.pk)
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
            "peut_traiter": request.user.has_perm(services.PERM_TRAITER),
            "reglages": ParametresCommission.courants(),
        },
    )


def _contexte_regles(request, p, saisie=None, erreurs=None):
    return {
        "actif": "commissions_regles",
        "regles": RegleCommission.objects.select_related("proposee_par", "approuvee_par")[:50],
        "reglages": p,
        "peut_proposer": request.user.has_perm(services.PERM_PROPOSER),
        "peut_approuver": request.user.has_perm(services.PERM_APPROUVER),
        "activation": services.activation_en_attente("programme"),
        "saisie": saisie or {},
        "erreurs": erreurs or {},
    }


# code de refus du service → champ du formulaire de proposition
CHAMP_DU_REFUS = {
    "taux": "taux_pourcent",
    "delai": "delai_validation_jours",
    "retroactif": "effet_le",
    "date": "effet_le",
    "plafond": "plafond_par_vente",
    "arrondi": "arrondi",
    "motif": "motif",
    "version": "version",
}


@never_cache
@require_http_methods(["GET", "POST"])
@permission(services.PERM_VOIR)
def regles(request):
    p = ParametresCommission.courants()
    if request.method == "POST":
        action = request.POST.get("action", "")
        if action == "proposer":
            try:
                texte = request.POST.get("effet_le", "")
                effet = parse_datetime(texte + ":00") if texte else None
                if effet is None:
                    raise services.CommissionRefusee("date", _("Date d'effet obligatoire (jour et heure de Douala)."))
                if timezone.is_naive(effet):
                    effet = timezone.make_aware(effet)
                plafond = _entier(request.POST.get("plafond_par_vente"))
                services.proposer_regle(
                    request.user,
                    version=request.POST.get("version", ""),
                    taux_pour_dix_mille=_taux_pour_dix_mille(request.POST.get("taux_pourcent")),
                    delai_validation_jours=_entier(request.POST.get("delai_validation_jours")),
                    effet_le=effet,
                    motif=request.POST.get("motif", ""),
                    inclure_livraison=request.POST.get("inclure_livraison") == "on",
                    base_hors_taxes=request.POST.get("base_hors_taxes") == "on",
                    exclure_carte_cadeau=request.POST.get("exclure_carte_cadeau") == "on",
                    plafond_par_vente=plafond if plafond else None,
                    arrondi=request.POST.get("arrondi", "inferieur"),
                )
            except services.CommissionRefusee as refus:
                if refus.code == "permission":
                    raise PermissionDenied from refus
                erreurs = {CHAMP_DU_REFUS.get(refus.code, "general"): refus.message}
                return render(
                    request,
                    "workshop/commissions/regles.html",
                    _contexte_regles(request, p, request.POST, erreurs),
                    status=400,
                )
            messages.success(request, _("Version proposée : une autre personne habilitée doit l'approuver."))
            return redirect("workshop:commissions_regles")
        try:
            _confirmer(request)
            if action == "approuver":
                services.approuver_regle(_entier(request.POST.get("regle")), acteur=request.user)
                messages.success(request, _("Version approuvée (hypothèse de simulation, non décision commerciale)."))
            elif action == "retirer":
                services.retirer_regle(
                    _entier(request.POST.get("regle")), acteur=request.user, motif=request.POST.get("motif", "")
                )
                messages.success(request, _("Version retirée : les commissions déjà calculées gardent leur règle."))
            elif action == "programme":
                motif = request.POST.get("motif", "")
                if request.POST.get("actif") == "oui":
                    if not RegleCommission.objects.filter(statut=StatutRegle.APPROUVEE).exists():
                        raise services.CommissionRefusee(
                            "regle", _("Aucune règle approuvée : le calcul reste désactivé.")
                        )
                    services.demander_activation("programme", acteur=request.user, motif=motif)
                    messages.success(request, _("Activation demandée : une autre personne habilitée doit l'approuver."))
                else:
                    services.desactiver("programme", acteur=request.user, motif=motif)
                    messages.success(request, _("Calcul simulé désactivé."))
            elif action == "activation":
                services.decider_activation(
                    _entier(request.POST.get("activation")),
                    acteur=request.user,
                    approuver=request.POST.get("decision") == "approuver",
                    motif=request.POST.get("motif", ""),
                )
                messages.success(request, _("Décision enregistrée."))
            else:
                raise services.CommissionRefusee("action", _("Action inconnue."))
        except services.CommissionRefusee as refus:
            _refus(request, refus)
        except (RegleCommission.DoesNotExist, ActivationSensible.DoesNotExist):
            messages.error(request, _("Élément introuvable."))
        return redirect("workshop:commissions_regles")
    return render(request, "workshop/commissions/regles.html", _contexte_regles(request, p))


@never_cache
@require_http_methods(["GET", "POST"])
@permission(services.PERM_VOIR)
def rapprochement_vue(request):
    resultat = None
    if request.method == "POST":
        if not request.user.has_perm(services.PERM_RAPPROCHER):  # revue sécurité M-9 : contrôle coûteux, réservé
            raise PermissionDenied
        action = request.POST.get("action", "")
        try:
            if action in ("lancer", "consigner"):
                resultat = rapprochement.rapprocher_par_lots()  # complet, lot par lot (R-64)
                if action == "consigner":
                    controle = rapprochement.consigner(
                        resultat, acteur=request.user, arret_sur=request.POST.get("arret_sur") == "oui"
                    )
                    messages.info(request, _("Contrôle consigné (n° %(n)s).") % {"n": controle.pk})
            elif action == "lever":
                _confirmer(request)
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
            "explications": EXPLICATIONS,
        },
    )


# Codes du rapprochement → explication en français courant (revue UX n° 16).
EXPLICATIONS = {
    "desequilibre_global": _("Le total des débits ne correspond plus au total des crédits."),
    "ecriture_invalide": _("Une écriture est incomplète ou déséquilibrée."),
    "identite_commission": _("Les montants d'une commission ne se recoupent pas."),
    "projection": _("Le montant affiché ne correspond pas au journal."),
    "net_hors_bornes": _("Le montant net sort des bornes permises."),
    "annulee_non_nulle": _("Une commission annulée garde un montant."),
    "validee_avec_attente": _("Une commission validée garde une part en attente."),
    "attente_avec_disponible": _("Une commission en attente a déjà une part validée."),
    "part_negative": _("Une part de commission est négative."),
    "montant_initial_incoherent": _("Le montant initial ne correspond pas à la règle appliquée."),
    "compte_etranger": _("Une écriture touche le compte d'un autre affilié."),
    "double_commission_active": _("Une vente a plusieurs commissions actives."),
    "double_beneficiaire": _("Une vente rémunère plusieurs affiliés."),
    "solde_negatif": _("Un solde dû est négatif."),
    "identite_globale": _("Les totaux du journal ne se recoupent pas."),
    "ecriture_orpheline": _("Une écriture n'est rattachée à aucune commission."),
    "a_compenser": _("Vente devenue inéligible : la commission sera compensée au prochain traitement."),
    "a_ajuster": _("Montant à ajuster au prochain traitement (remboursement)."),
    "a_calculer": _("Vente éligible sans commission : à calculer au prochain traitement."),
    "creance_a_arbitrer": _("Montant à régulariser par l'affilié : décision humaine requise."),
    # LOT 06 : retraits
    "reserve_discordante": _("Les fonds réservés du journal ne correspondent pas aux retraits en cours."),
    "verse_discordant": _("Le total versé du journal ne correspond pas aux retraits réussis."),
    "frais_discordants": _("Les frais retenus du journal ne correspondent pas aux retraits réussis."),
    "ecriture_retrait_orpheline": _("Une écriture de retrait n'est rattachée à aucune demande."),
    "reserve_absente": _("Une demande de retrait n'a pas d'écriture de réservation unique."),
    "liberation_discordante": _("Les libérations de fonds ne correspondent pas à l'état du retrait."),
    "reglement_discordant": _("Le règlement du journal ne correspond pas à l'état du retrait."),
    "reference_prestataire_dupliquee": _("Une même référence prestataire est portée par plusieurs retraits."),
    "emission_multiple": _("Une même opération a été émise plusieurs fois chez le prestataire."),
    "operation_inconnue": _("Un retrait annoncé n'existe pas chez le prestataire."),
    "succes_non_confirme": _("Un retrait réussi n'est pas confirmé par le relevé du prestataire."),
    "ecart_montant_prestataire": _("Le montant du relevé du prestataire diffère de celui du retrait."),
    "ecriture_retrait_incoherente": _("Une écriture de retrait ne touche pas les bons comptes ou les bons montants."),
    "succes_sur_retrait_libere": _(
        "Le prestataire a payé un retrait dont les fonds ont été libérés : double sortie possible."
    ),
    "succes_a_traiter": _("Le prestataire annonce un succès : le retrait sera mis à jour à la prochaine lecture."),
    "echec_a_traiter": _("Le prestataire annonce un échec : à instruire."),
    "reserve_ancienne": _("Des fonds restent réservés depuis longtemps."),
    "issue_incertaine": _("Issue incertaine : fonds conservés, investigation requise."),
    "emission_orpheline": _("Une émission n'a jamais reçu de réponse enregistrée."),
    "incident_ouvert": _("Un incident de retrait est ouvert."),
}


def _peut_voir_corrections(user):
    return user.has_perm(services.PERM_VOIR) or user.has_perm(services.PERM_DEMANDER_CORRECTION)


@never_cache
@require_http_methods(["GET", "POST"])
def corrections(request):
    """Rubrique Affiliés : demandes de correction d'attribution (quatre yeux, motif et preuve). Accessible à qui peut
    voir les commissions ou demander une correction ; la page n'affiche aucun montant."""
    from affiliation.models import Affilie, AttributionVente

    from .catalogue import permission as _permission

    if not _peut_voir_corrections(request.user):
        return _permission(services.PERM_VOIR)(lambda r: None)(request)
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
                type_ = request.POST.get("type", "")
                code = request.POST.get("nouvel_affilie", "").strip().upper()
                if type_ not in ("transfert", "retrait"):
                    raise services.CommissionRefusee(
                        "type", _("Choisissez « Transférer » ou « Retirer l'attribution ».")
                    )
                if type_ == "transfert" and not code:
                    raise services.CommissionRefusee("affilie", _("Indiquez le code du nouvel affilié."))
                nouvel = Affilie.objects.filter(code_public=code).first() if type_ == "transfert" else None
                if type_ == "transfert" and nouvel is None:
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
                _confirmer(request)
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
    from livraisons.models import ResolutionEcart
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
                _confirmer(request)
                apres_vente.decider_dossier(
                    _entier(request.POST.get("dossier")), acteur=request.user, approuver=action == "approuver"
                )
                messages.success(request, _("Décision enregistrée (simulation : rien n'est remboursé ici)."))
            else:
                raise services.CommissionRefusee("action", _("Action inconnue."))
        except services.CommissionRefusee as refus:
            _refus(request, refus)
        except (DossierRemboursementSimule.DoesNotExist, ResolutionEcart.DoesNotExist):
            messages.error(request, _("Élément introuvable."))
        return redirect("workshop:commissions_apres_vente")
    dossiers = DossierRemboursementSimule.objects.select_related("commande").order_by("-id")
    return render(
        request,
        "workshop/commissions/apres_vente.html",
        {
            "actif": "commissions_apres_vente",
            "ecarts": apres_vente.ecarts_a_suivre()[:50],
            "retours": apres_vente.retours_payes()[:50],
            "page": Paginator(dossiers, 20).get_page(request.GET.get("page")),
        },
    )
