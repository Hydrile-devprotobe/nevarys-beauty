"""WORKSHOP — retraits d'affiliés SIMULÉS (rubrique Finance). Aucun argent réel, aucune donnée client.

Le bénéficiaire n'apparaît que masqué ; l'affilié que par son code public. Chaque décision lourde exige la case
« Je confirme » (vérifiée côté serveur) et les droits serveur de la fonction (revue, approbation, soumission,
incidents) ; les trois fonctions sont tenues par des personnes distinctes (voir retraits.services)."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from commissions import services as ledger
from commissions.models import ActivationSensible, Ecriture
from retraits import services
from retraits.models import (
    ETATS_FONDS_RESERVES,
    DemandeRetrait,
    IncidentRetrait,
    ParametresRetrait,
    PropositionParametres,
    StatutRetrait,
)

from .catalogue import permission

PAR_PAGE = 50
CommissionRefusee = ledger.CommissionRefusee


def _entier(valeur):
    try:
        return int(str(valeur).strip())
    except (TypeError, ValueError):
        return None


def _confirmer(request):
    if request.POST.get("confirme") != "oui":
        raise CommissionRefusee("confirmation", _("Cochez « Je confirme cette décision » pour continuer."))


def _refus(request, refus):
    if refus.code == "permission":
        raise PermissionDenied from refus
    messages.error(request, refus.message)


def _contexte_commun(request):
    return {
        "parametres": ParametresRetrait.courants(),
        "peut_soumettre": request.user.has_perm(services.PERM_SOUMETTRE),
        "peut_revoir": request.user.has_perm(services.PERM_REVOIR),
        "peut_approuver": request.user.has_perm(services.PERM_APPROUVER),
        "peut_incidents": request.user.has_perm(services.PERM_INCIDENTS),
    }


@never_cache
@require_http_methods(["GET", "POST"])
@permission(services.PERM_VOIR)
def liste(request):
    if request.method == "POST":
        if not request.user.has_perm(services.PERM_SOUMETTRE):
            raise PermissionDenied
        try:
            _confirmer(request)
            if not ParametresRetrait.courants().actif:
                raise CommissionRefusee("inactif", _("Les retraits simulés ne sont pas activés."))
            n = services.reprendre_orphelines()
            m = services.interroger_en_cours()
            messages.success(
                request,
                _(
                    "Mise à jour : %(n)s émission(s) sans réponse marquée(s) incertaine(s), "
                    "%(m)s retrait(s) interrogé(s)."
                )
                % {"n": n, "m": m},
            )
        except CommissionRefusee as refus:
            _refus(request, refus)
        return redirect("workshop:retraits")
    filtre = request.GET.get("statut", "")
    qs = DemandeRetrait.objects.select_related("affilie").order_by("-cree_le", "-id")
    if filtre in StatutRetrait.values:
        qs = qs.filter(statut=filtre)
    totaux = DemandeRetrait.objects.aggregate(
        reserve=Sum("montant_brut", filter=Q(statut__in=ETATS_FONDS_RESERVES)),
        verse=Sum("montant_net", filter=Q(statut="reussi")),
        incertains=Count("id", filter=Q(statut="incertain")),
        a_decider=Count("id", filter=Q(statut__in=["reserve", "en_revue", "approuve"])),
    )
    contexte = {
        "actif": "retraits",
        "page": Paginator(qs, PAR_PAGE).get_page(request.GET.get("page")),
        "filtre": filtre,
        "parametres_url": f"statut={filtre}" if filtre in StatutRetrait.values else "",
        "statuts": StatutRetrait.choices,
        "totaux": totaux,
        "incidents_ouverts": IncidentRetrait.objects.filter(clos_le__isnull=True).count(),
        **_contexte_commun(request),
    }
    return render(request, "workshop/retraits/liste.html", contexte)


ACTIONS = {
    "revue_ok": ("revoir", {"accepter": True}),
    "revue_rejet": ("revoir", {"accepter": False}),
    "approbation_ok": ("approuver", {"accepter": True}),
    "approbation_rejet": ("approuver", {"accepter": False}),
}


@never_cache
@require_http_methods(["GET", "POST"])
@permission(services.PERM_VOIR)
def detail(request, pk):
    demande = get_object_or_404(DemandeRetrait.objects.select_related("affilie", "revue_par", "approuve_par"), pk=pk)
    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            _confirmer(request)
            motif = request.POST.get("motif", "")
            if action in ACTIONS:
                nom, kwargs = ACTIONS[action]
                getattr(services, nom)(demande.pk, acteur=request.user, motif=motif, **kwargs)
                messages.success(request, _("Décision enregistrée."))
            elif action == "rejeter":
                services.rejeter(demande.pk, acteur=request.user, motif=motif)
                messages.success(request, _("Demande rejetée : fonds libérés."))
            elif action == "soumettre":
                resultat = services.soumettre(demande.pk, acteur=request.user)
                messages.info(request, _("Soumission simulée terminée : %(e)s.") % {"e": resultat.get_statut_display()})
            elif action == "interroger":
                if not request.user.has_perm(services.PERM_SOUMETTRE):
                    raise CommissionRefusee("permission", "")
                services.rafraichir(demande.pk)
                messages.info(request, _("Statut relu auprès du prestataire simulé."))
            else:
                raise CommissionRefusee("action", _("Action inconnue."))
        except CommissionRefusee as refus:
            _refus(request, refus)
        return redirect("workshop:retrait", pk=demande.pk)
    ecritures = Ecriture.objects.filter(retrait_ref=demande.reference).prefetch_related("lignes__compte").order_by("id")
    return render(
        request,
        "workshop/retraits/detail.html",
        {
            "actif": "retraits",
            "d": demande,
            "journal": [
                {
                    "cree_le": j.cree_le,
                    "de": dict(StatutRetrait.choices).get(j.de, "") if j.de else "",
                    "vers": dict(StatutRetrait.choices).get(j.vers, j.vers),
                    "par": j.par_id,
                    "par_libelle": j.par_libelle,
                    "motif": j.motif,
                }
                for j in demande.journal.order_by("cree_le", "id")
            ],
            "tentatives": demande.tentatives.order_by("rang"),
            "incidents": demande.incidents.order_by("-ouvert_le"),
            "ecritures": ecritures,
            **_contexte_commun(request),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@permission(services.PERM_VOIR)
def incidents(request):
    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            _confirmer(request)
            if action == "proposer":
                services.proposer_resolution(
                    _entier(request.POST.get("incident")),
                    acteur=request.user,
                    issue=request.POST.get("issue", ""),
                    preuve=request.POST.get("preuve", ""),
                )
                messages.success(request, _("Résolution proposée : une autre personne doit la valider."))
            elif action == "refuser_resolution":
                services.refuser_resolution(
                    _entier(request.POST.get("incident")), acteur=request.user, motif=request.POST.get("motif", "")
                )
                messages.success(request, _("Proposition retirée : l'incident reste ouvert."))
            elif action == "valider":
                services.valider_resolution(
                    _entier(request.POST.get("incident")), acteur=request.user, version=request.POST.get("version", "")
                )
                messages.success(request, _("Résolution validée."))
            else:
                raise CommissionRefusee("action", _("Action inconnue."))
        except CommissionRefusee as refus:
            _refus(request, refus)
        except IncidentRetrait.DoesNotExist:
            messages.error(request, _("Incident introuvable."))
        return redirect("workshop:retraits_incidents")
    qs = IncidentRetrait.objects.select_related("demande", "proposee_par", "clos_par").order_by("clos_le", "-ouvert_le")
    page = Paginator(qs, PAR_PAGE).get_page(request.GET.get("page"))
    for i in page:
        i.version = services.version_proposition(i)  # la validation porte la proposition réellement affichée
    return render(
        request,
        "workshop/retraits/incidents.html",
        {
            "actif": "retraits_incidents",
            "page": page,
            **_contexte_commun(request),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@permission(services.PERM_VOIR)
def parametres(request):
    erreurs = {}
    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            _confirmer(request)
            motif = request.POST.get("motif", "")
            if action == "modifier":
                valeurs = {
                    nom: _entier(request.POST.get(nom))
                    for nom in services.CHAMPS_PARAMETRES
                    if request.POST.get(nom, "") != ""
                }
                if any(v is None for v in valeurs.values()):
                    raise CommissionRefusee("valeur", _("Valeurs entières attendues."))
                services.proposer_parametres(acteur=request.user, motif=motif, **valeurs)
                messages.success(
                    request,
                    _("Proposition enregistrée : une autre personne habilitée doit l'approuver (non rétroactive)."),
                )
            elif action == "decider_parametres":
                services.decider_parametres(
                    _entier(request.POST.get("proposition")),
                    acteur=request.user,
                    approuver=request.POST.get("decision") == "approuver",
                    motif=motif,
                )
                messages.success(request, _("Décision enregistrée."))
            elif action == "activer":
                ledger.demander_activation("retraits", acteur=request.user, motif=motif)
                messages.success(request, _("Activation demandée : une autre personne habilitée doit l'approuver."))
            elif action == "decider":
                ledger.decider_activation(
                    _entier(request.POST.get("activation")),
                    acteur=request.user,
                    approuver=request.POST.get("decision") == "approuver",
                    motif=motif,
                )
                messages.success(request, _("Décision enregistrée."))
            elif action == "desactiver":
                ledger.desactiver("retraits", acteur=request.user, motif=motif)
                messages.success(request, _("Retraits simulés désactivés."))
            else:
                raise CommissionRefusee("action", _("Action inconnue."))
        except CommissionRefusee as refus:
            if refus.code == "permission":
                raise PermissionDenied from refus
            messages.error(request, refus.message)
            erreurs[refus.code] = refus.message
        except (ActivationSensible.DoesNotExist, PropositionParametres.DoesNotExist):
            messages.error(request, _("Demande introuvable."))
        if not erreurs:
            return redirect("workshop:retraits_parametres")
    return render(
        request,
        "workshop/retraits/parametres.html",
        {
            "actif": "retraits_parametres",
            "activation": ledger.activation_en_attente("retraits"),
            "proposition": services.proposition_en_attente(),
            "erreurs": erreurs,
            "champs": services.CHAMPS_PARAMETRES,
            **_contexte_commun(request),
        },
        status=400 if erreurs else 200,
    )
