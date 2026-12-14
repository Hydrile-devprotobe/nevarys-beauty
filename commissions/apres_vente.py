"""LOT 05 (R-57, R-58, R-49) : suivi des écarts clos et dossiers de remboursement SIMULÉS.

Aucune action réelle : marquer un écart « soldé hors plateforme » ou approuver un dossier ne déplace aucun argent,
ne rembourse personne et ne modifie ni le paiement, ni le stock, ni la livraison. Retour, paiement, remboursement
et commission restent quatre axes distincts : la commission suit les remboursements RÉELLEMENT enregistrés.
"""

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser

from .models import DossierRemboursementSimule, StatutDecision, SuiviEcartClos
from .services import PERM_APRES_VENTE, CommissionRefusee, _exiger, _libre, _meme_agent

NATURES_A_SUIVRE = ("a_recouvrer", "excedent_a_rendre")


def ecarts_a_suivre():
    from livraisons.models import ResolutionEcart

    return (
        ResolutionEcart.objects.filter(statut="approuvee", nature__in=NATURES_A_SUIVRE)
        .select_related("encaissement__commande", "suivi")
        .order_by("-decidee_le", "-id")
    )


def solder_ecart(resolution_id, *, acteur, note):
    from livraisons.models import ResolutionEcart

    _exiger(acteur, PERM_APRES_VENTE)
    note = _libre(note, 200)
    if len(note) < 10:
        raise CommissionRefusee("note", _("Indiquez comment l'écart a été soldé (10 caractères minimum)."))
    with transaction.atomic():
        resolution = ResolutionEcart.objects.select_for_update().get(pk=resolution_id)
        if resolution.statut != "approuvee" or resolution.nature not in NATURES_A_SUIVRE:
            raise CommissionRefusee("etat", _("Cet écart n'appelle pas de suivi."))
        if _meme_agent(acteur, resolution.demandee_par_id) or _meme_agent(acteur, resolution.decidee_par_id):
            raise CommissionRefusee("separation", _("Séparation des tâches : une autre personne constate le solde."))
        suivi, _c = SuiviEcartClos.objects.select_for_update().get_or_create(resolution=resolution)
        if suivi.statut == "solde":
            raise CommissionRefusee("etat", _("Écart déjà soldé."))
        suivi.statut, suivi.note, suivi.solde_par, suivi.solde_le = "solde", note, acteur, timezone.now()
        suivi.save()
        journaliser(
            AuditEvent.Action.COMMISSION, acteur=acteur, cible=resolution, operation="ecart_solde_hors_plateforme"
        )
    return suivi


def retours_payes():
    """Commandes retournées au dépôt alors qu'un paiement a été vérifié (en ligne ou rapproché à la livraison)."""
    from orders.models import Commande, StatutLogistique, StatutPaiement

    return (
        Commande.objects.filter(statut_logistique=StatutLogistique.RETOURNEE)
        .filter(Q(statut_paiement=StatutPaiement.PAYE) | Q(encaissement__statut="rapproche"))
        .order_by("-maj_le")
    )


def proposer_dossier(commande_id, *, acteur, action, montant, motif):
    from orders.models import Commande
    from payments.services import montant_rembourse

    _exiger(acteur, PERM_APRES_VENTE)
    motif = _libre(motif, 300)
    if action not in ("remboursement", "nouvel_envoi", "avoir"):
        raise CommissionRefusee("action", _("Action inconnue."))
    if len(motif) < 15:
        raise CommissionRefusee("motif", _("Motif détaillé obligatoire (15 caractères minimum)."))
    with transaction.atomic():
        commande = Commande.objects.select_for_update(of=("self",)).get(pk=commande_id)
        if not retours_payes().filter(pk=commande.pk).exists():
            raise CommissionRefusee("etat", _("Dossier réservé aux commandes payées puis retournées."))
        reste = commande.total - montant_rembourse(commande)
        if not isinstance(montant, int) or montant < 0 or montant > reste:
            raise CommissionRefusee(
                "montant", _("Montant entier en FCFA, au plus le reste payé (%(r)s).") % {"r": reste}
            )
        try:
            with transaction.atomic():
                dossier = DossierRemboursementSimule.objects.create(
                    commande=commande, action=action, montant_propose=montant, motif=motif, demande_par=acteur
                )
        except IntegrityError:
            raise CommissionRefusee("attente", _("Un dossier attend déjà une décision.")) from None
        journaliser(
            AuditEvent.Action.COMMISSION, acteur=acteur, cible=dossier, operation="dossier_propose", type_action=action
        )
    return dossier


def decider_dossier(dossier_id, *, acteur, approuver):
    _exiger(acteur, PERM_APRES_VENTE)
    with transaction.atomic():
        dossier = DossierRemboursementSimule.objects.select_for_update().get(pk=dossier_id)
        if dossier.statut != StatutDecision.DEMANDEE:
            raise CommissionRefusee("etat", _("Dossier déjà décidé."))
        if _meme_agent(acteur, dossier.demande_par_id):
            raise CommissionRefusee("separation", _("Quatre yeux : l'auteur du dossier ne le décide pas."))
        dossier.statut = StatutDecision.APPROUVEE if approuver else StatutDecision.REFUSEE
        dossier.decide_par, dossier.decide_le = acteur, timezone.now()
        dossier.save(update_fields=["statut", "decide_par", "decide_le"])
        journaliser(
            AuditEvent.Action.COMMISSION,
            acteur=acteur,
            cible=dossier,
            operation="dossier_approuve" if approuver else "dossier_refuse",
        )
    return dossier
