"""WORKSHOP — préparation, livraison et encaissement à la livraison simulé (LOT 03, phase E).

Les vues ne font qu'appeler livraisons.services, qui revérifie permission, état, idempotence et séparation des
personnes sous verrou. L'encaissement simulé n'apparaît que si NEVARYS_COD_SIMULATION est activé (démonstration)."""

import secrets

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from livraisons import services as ls
from livraisons.models import (
    CorrectionEncaissement,
    Coursier,
    Encaissement,
    ModeDeclare,
    NatureEcart,
    Preuve,
    ResolutionEcart,
    Resultat,
    StatutCorrection,
    StatutEncaissement,
    StatutLivraison,
)
from operations.models import AuditEvent, journaliser
from orders.models import Commande, StatutLogistique

from .catalogue import permission

PAR_PAGE = 50
FILTRES = {
    "preparation": (
        _("À préparer"),
        Q(statut_logistique__in=[StatutLogistique.A_PREPARER, StatutLogistique.EN_PREPARATION]),
    ),
    "en_cours": (
        _("En livraison"),
        Q(statut_logistique=StatutLogistique.EXPEDIEE) & ~Q(livraison__statut__in=["retour", "retournee"]),
    ),
    "echecs": (_("Échecs et retours"), Q(livraison__statut__in=["echec", "retour", "retournee"])),
    "livrees": (_("Livrées"), Q(statut_logistique=StatutLogistique.LIVREE)),
}


def _peut_voir(user):
    return user.has_perm("accounts.voir_commandes") and (
        user.has_perm("accounts.livrer_commandes") or user.has_perm("accounts.traiter_expeditions")
    )


@never_cache
@require_http_methods(["GET"])
@permission("accounts.voir_commandes")
def liste(request):
    if not _peut_voir(request.user):
        raise PermissionDenied
    filtre = request.GET.get("filtre", "preparation")
    if filtre not in FILTRES:
        filtre = "preparation"
    qs = (
        Commande.objects.filter(annulee_le__isnull=True)
        .filter(FILTRES[filtre][1])
        .select_related("livraison__coursier", "encaissement")
        # À préparer : la plus ancienne d'abord (file) ; autres vues : la plus récente d'abord, pour qu'un nouvel
        # échec ou une nouvelle remise ne disparaisse jamais derrière la limite d'affichage.
        .order_by("cree_le" if filtre == "preparation" else "-maj_le")
    )
    return render(
        request,
        "workshop/livraisons/liste.html",
        {
            "actif": "livraisons",
            "commandes": qs[:PAR_PAGE],
            "tronquee": qs.count() > PAR_PAGE,
            "filtre": filtre,
            "filtres": [(c, libelle) for c, (libelle, _q) in FILTRES.items()],
            "coursiers": Coursier.objects.all(),
            "peut_gerer_coursiers": request.user.has_perm("accounts.livrer_commandes"),
            "simulation": ls.simulation_active(),
        },
    )


@require_POST
@permission("accounts.livrer_commandes")
def coursier(request):
    libelle = " ".join(request.POST.get("libelle", "").split())[:60]
    action = request.POST.get("action", "ajouter")
    if action == "basculer":
        c = get_object_or_404(Coursier, pk=request.POST.get("coursier"))
        c.actif = not c.actif
        c.save(update_fields=["actif"])
        journaliser(
            AuditEvent.Action.LIVRAISON, acteur=request.user, cible=c, operation="coursier_actif", actif=c.actif
        )
        messages.success(request, _("Livreur mis à jour."))
    elif len(libelle) < 2:
        messages.error(request, _("Indiquez un libellé interne (initiales, code ou partenaire), sans donnée sensible."))
    elif Coursier.objects.filter(libelle__iexact=libelle).exists():
        messages.error(request, _("Ce libellé existe déjà."))
    else:
        c = Coursier.objects.create(libelle=libelle)
        journaliser(AuditEvent.Action.LIVRAISON, acteur=request.user, cible=c, operation="coursier_ajoute")
        messages.success(request, _("Livreur ajouté."))
    return redirect("workshop:livraisons")


def _entier(valeur):
    try:
        return int(str(valeur).strip())
    except (TypeError, ValueError):
        return None


@never_cache
@require_http_methods(["GET", "POST"])
@permission("accounts.voir_commandes")
def detail(request, reference):
    if not _peut_voir(request.user):
        raise PermissionDenied
    commande = get_object_or_404(Commande.objects.select_related("livraison__coursier"), reference=reference)
    if request.method == "POST":
        action = request.POST.get("action", "")
        u = request.user
        try:
            if action == "verifier_articles":
                ls.verifier_articles(commande.pk, acteur=u)
            elif action == "emballer":
                ls.emballer(commande.pk, acteur=u)
            elif action == "affecter":
                ls.affecter_coursier(commande.pk, acteur=u, coursier_id=_entier(request.POST.get("coursier")))
            elif action == "tentative":
                ls.enregistrer_tentative(
                    commande.pk,
                    acteur=u,
                    resultat=request.POST.get("resultat", ""),
                    preuve=request.POST.get("preuve", ""),
                    commentaire=request.POST.get("commentaire", ""),
                    cle=request.POST.get("cle", ""),
                )
            elif action == "retour":
                ls.organiser_retour(commande.pk, acteur=u, motif=request.POST.get("motif", ""))
            elif action == "recevoir_retour":
                ls.recevoir_retour(
                    commande.pk,
                    acteur=u,
                    conforme=request.POST.get("conforme") == "1",
                    motif=request.POST.get("motif", ""),
                )
            elif action == "declarer":
                ls.declarer(
                    commande.pk,
                    acteur=u,
                    montant=_entier(request.POST.get("montant")),
                    mode=request.POST.get("mode", ""),
                    reference=request.POST.get("reference", ""),
                    cle=request.POST.get("cle", ""),
                )
            else:
                raise ls.LivraisonRefusee("action", _("Action inconnue."))
        except ls.LivraisonRefusee as refus:
            if refus.code == "permission":
                raise PermissionDenied from refus
            messages.error(request, refus.message)
        else:
            messages.success(request, _("Action enregistrée."))
            return redirect("workshop:livraison", reference=commande.reference)
        commande.refresh_from_db()
    livraison = getattr(commande, "livraison", None)
    encaissement = Encaissement.objects.filter(commande=commande).first()
    return render(
        request,
        "workshop/livraisons/detail.html",
        {
            "actif": "livraisons",
            "commande": commande,
            "livraison": livraison,
            "tentatives": livraison.tentatives.select_related("par") if livraison else [],
            "encaissement": encaissement,
            "coursiers": Coursier.objects.filter(actif=True),
            "resultats": Resultat.choices,
            "preuves": Preuve.choices,
            "modes": ModeDeclare.choices,
            "cle": secrets.token_hex(16),  # idempotence : une clé par affichage du formulaire
            "simulation": ls.simulation_active(),
            "voir_coordonnees": request.user.has_perm("accounts.voir_coordonnees_clients"),
            "peut_preparer": request.user.has_perm("accounts.traiter_expeditions"),
            "peut_livrer": request.user.has_perm("accounts.livrer_commandes"),
            "peut_declarer": request.user.has_perm("accounts.declarer_encaissements"),
            "statuts": StatutLivraison,
        },
    )


# --- Encaissements (Finance) --------------------------------------------------------------------------------


@never_cache
@require_http_methods(["GET", "POST"])
@permission("accounts.voir_finance")
def encaissements(request):
    u = request.user
    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action == "decider_resolution":
                ls.decider_resolution_ecart(
                    _entier(request.POST.get("resolution")),
                    acteur=u,
                    approuver=request.POST.get("decision") == "approuver",
                )
            elif action == "decider":
                ls.decider_correction(
                    _entier(request.POST.get("correction")),
                    acteur=u,
                    approuver=request.POST.get("decision") == "approuver",
                )
            else:
                commande = get_object_or_404(Commande, reference=request.POST.get("commande", ""))
                if action == "verifier":
                    ls.verifier(commande.pk, acteur=u, montant_recu=_entier(request.POST.get("montant_recu")))
                elif action == "rapprocher":
                    ls.rapprocher(commande.pk, acteur=u, reference=request.POST.get("reference", ""))
                elif action == "resoudre":
                    ls.demander_resolution_ecart(
                        commande.pk,
                        acteur=u,
                        nature=request.POST.get("nature", ""),
                        motif=request.POST.get("motif", ""),
                    )
                elif action == "corriger":
                    ls.demander_correction(
                        commande.pk,
                        acteur=u,
                        apres=_entier(request.POST.get("apres")),
                        motif=request.POST.get("motif", ""),
                    )
                else:
                    raise ls.LivraisonRefusee("action", _("Action inconnue."))
        except (CorrectionEncaissement.DoesNotExist, ResolutionEcart.DoesNotExist):
            messages.error(request, _("Correction ou résolution introuvable."))
        except ls.LivraisonRefusee as refus:
            if refus.code == "permission":
                raise PermissionDenied from refus
            messages.error(request, refus.message)
        else:
            messages.success(request, _("Action enregistrée."))
            return redirect("workshop:encaissements")
    filtre = request.GET.get("statut", "")
    qs = Encaissement.objects.select_related("commande", "declare_par", "verifie_par", "rapproche_par")
    if filtre in StatutEncaissement.values:
        qs = qs.filter(statut=filtre)
    page = list(qs[:PAR_PAGE])
    suspendus = {e.pk: ls.diagnostic_separation(e) for e in page if e.statut in ("declare", "verifie", "ecart")}
    return render(
        request,
        "workshop/livraisons/encaissements.html",
        {
            "actif": "encaissements",
            "encaissements": page,
            "suspendus": {k: v for k, v in suspendus.items() if v},
            "natures": NatureEcart.choices,
            "resolutions": ResolutionEcart.objects.filter(statut=StatutCorrection.DEMANDEE).select_related(
                "encaissement__commande", "demandee_par"
            ),
            "filtre": filtre,
            "statuts": StatutEncaissement.choices,
            "corrections": CorrectionEncaissement.objects.filter(statut=StatutCorrection.DEMANDEE).select_related(
                "encaissement__commande", "demandee_par"
            ),
            "simulation": ls.simulation_active(),
            "peut_agir": u.has_perm("accounts.gerer_encaissements") and ls.simulation_active(),
            "peut_approuver": u.has_perm("accounts.approuver_corrections") and ls.simulation_active(),
        },
    )
