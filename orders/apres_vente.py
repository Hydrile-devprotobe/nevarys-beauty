"""Après-vente (D17) : annulation selon l'état réel, retour guidé, échange par retour, demande de remboursement.

Règles issues de la décision D17 : annulation avant préparation seulement ; au-delà, retour guidé puis inspection
logistique ; échange = retour puis nouvelle commande (aucun crédit automatique) ; remboursements manuels tracés tant
que l'API Notch Pay n'est pas validée contractuellement. Aucun délai légal n'est inventé : NEVARYS_RETOUR_JOURS = 0
signifie « non défini », donc aucune limite appliquée (le texte de la politique reste provisoire).
"""

import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _l

from inventory import services as stock
from inventory.models import TypeMouvement
from operations.models import AuditEvent, journaliser
from operations.outbox import mettre_en_file

from .models import (
    Canal,
    Commande,
    DemandeSAV,
    StatutLogistique,
    StatutPaiement,
    StatutReservation,
    StatutSAV,
    TypeSAV,
)
from .services import ALPHABET, evenement, liberer_reservations

# Commande issue d'une réservation (DEC-274) : stock affecté jusqu'à l'expédition, annulable par l'équipe avant.
LOGISTIQUE_RESA_ANNULABLE = (StatutLogistique.A_PREPARER, StatutLogistique.EN_PREPARATION)


def _resa_non_payee(commande):
    return commande.canal == Canal.RESA and commande.statut_paiement == StatutPaiement.EN_ATTENTE


MOTIFS_RETOUR = [
    ("defaut", _l("Produit endommagé ou défectueux")),
    ("non_conforme", _l("Différent de la fiche produit")),
    ("ne_convient_pas", _l("Ne me convient pas (taille, goût, usage)")),
    ("erreur_commande", _l("Erreur dans ma commande")),
    ("autre", _l("Autre motif")),
]
CODES_MOTIFS = {code for code, _libelle in MOTIFS_RETOUR}
TYPES_RETOUR = (TypeSAV.RETOUR, TypeSAV.ECHANGE)


class ApresVenteRefuse(Exception):
    """Refus métier sans effet de bord (message affichable)."""


# --- Annulation -----------------------------------------------------------------------------------------


def peut_annuler(commande, par="client"):
    """(autorisé, raison). Avant préparation uniquement ; jamais sur une commande en cours de vérification.
    Une commande issue d'une réservation non payée ne s'annule que par l'équipe (motif tracé)."""
    if commande.annulee_le:
        return False, _l("Cette commande est déjà annulée.")
    if commande.statut_paiement == StatutPaiement.A_VERIFIER:
        return False, _l("Le paiement est en cours de vérification : contactez le service client.")
    if _resa_non_payee(commande):
        if par != "equipe":
            return False, _l("Contactez notre équipe pour annuler cette commande.")
        if commande.statut_logistique in LOGISTIQUE_RESA_ANNULABLE:
            return True, ""
        return False, _l("La commande est expédiée sans paiement enregistré : décision de la Direction requise.")
    if commande.statut_paiement == StatutPaiement.EN_ATTENTE and commande.statut_logistique == StatutLogistique.AUCUNE:
        return True, ""
    if commande.statut_paiement == StatutPaiement.PAYE and commande.statut_logistique == StatutLogistique.A_PREPARER:
        return True, ""
    if commande.statut_paiement in (StatutPaiement.ECHOUE, StatutPaiement.EXPIRE):
        return False, _l("Cette commande n'a pas été payée : il n'y a rien à annuler.")
    if commande.statut_logistique == StatutLogistique.LIVREE:
        return False, _l("La commande est livrée : utilisez le retour, l'échange ou une demande de remboursement.")
    return False, _l("La préparation a commencé : l'annulation n'est plus possible. Contactez le service client.")


def annuler(commande, *, par, motif="", acteur=None):
    """Annule la commande (`par` : « client » ou « equipe »). Remise en stock si payée ; remboursement par l'équipe."""
    from payments import services as paiements

    libelle = acteur.get_username() if getattr(acteur, "pk", None) else par
    motif = " ".join((motif or "").split())[:200]
    if par == "equipe" and not motif:
        raise ApresVenteRefuse(_l("Le motif est obligatoire."))
    commande.refresh_from_db()  # jamais d'annulation sur une vue périmée de la commande
    ok, raison = peut_annuler(commande, par=par)
    if not ok:
        raise ApresVenteRefuse(raison)
    resa = _resa_non_payee(commande)
    if resa:
        if par != "equipe":
            raise ApresVenteRefuse(_l("Contactez notre équipe pour annuler cette commande."))
        payee = False
    elif commande.statut_paiement == StatutPaiement.EN_ATTENTE:
        try:
            paiements.annuler_impaye(commande, libelle)
        except Exception as exc:  # noqa: BLE001 — refus du prestataire ou incertitude : rien n'est annulé
            raise ApresVenteRefuse(getattr(exc, "message", None) or str(exc)) from exc
        payee = False
    else:
        payee = True
    with transaction.atomic():
        c = Commande.objects.select_for_update().get(pk=commande.pk)
        if c.annulee_le:
            raise ApresVenteRefuse(_l("Cette commande est déjà annulée."))
        if resa:
            if c.statut_logistique not in LOGISTIQUE_RESA_ANNULABLE or c.statut_paiement != StatutPaiement.EN_ATTENTE:
                raise ApresVenteRefuse(_l("La commande vient de changer d'état : rechargez la page."))
            # Stock affecté non expédié : libéré une seule fois (réservations actives uniquement).
            liberer_reservations(c)
            c.statut_logistique = StatutLogistique.AUCUNE
        elif payee:
            if c.statut_logistique != StatutLogistique.A_PREPARER:
                raise ApresVenteRefuse(_l("La préparation a commencé : l'annulation n'est plus possible."))
            # Remise en stock de ce qui a été réellement consommé (articles simples ou composants des coffrets).
            for reservation in (
                c.reservations.select_for_update().filter(statut=StatutReservation.CONVERTIE).order_by("variante_id")
            ):
                stock.ajuster(
                    reservation.variante_id,
                    reservation.quantite,
                    TypeMouvement.ANNULATION,
                    f"Annulation de la commande {c.reference}",
                    auteur_libelle=libelle,
                )
            c.statut_logistique = StatutLogistique.AUCUNE
        c.annulee_le, c.annulation_par, c.motif_annulation = timezone.now(), par, motif
        c.save()
        if c.carte_cadeau:
            from giftcards import services as cartes

            cartes.restituer(c)  # annulation d'une commande payée : la part réglée par carte revient sur la carte
        evenement(
            c,
            "annulee",
            _l("Commande annulée par le client") if par == "client" else _l("Commande annulée par l'équipe"),
            libelle,
        )
        journaliser(
            AuditEvent.Action.COMMANDE_ANNULEE,
            acteur=acteur,
            acteur_libelle=libelle,
            cible=c,
            par=par,
            payee=payee,
        )
        mettre_en_file("annulation", f"annulation:{c.pk}", c.email, commande=str(c.pk))
    commande.refresh_from_db()
    return commande


def remboursement_du(commande):
    """Montant restant à rembourser sur une commande payée puis annulée (0 sinon)."""
    from payments import services as paiements

    if not commande.annulee_le or commande.statut_paiement != StatutPaiement.PAYE:
        return 0
    tentative = paiements.tentative_payee(commande)
    return max(0, (tentative.montant if tentative else commande.total) - paiements.montant_rembourse(commande))


# --- Retours et échanges ----------------------------------------------------------------------------------


def retour_possible(commande):
    """(autorisé, raison) : commande payée, livrée, non annulée, dans le délai éventuellement configuré."""
    if commande.annulee_le:
        return False, _l("Cette commande est annulée.")
    if commande.statut_paiement != StatutPaiement.PAYE or commande.statut_logistique != StatutLogistique.LIVREE:
        return False, _l("Un retour ou un échange est possible une fois la commande livrée.")
    jours = settings.NEVARYS_RETOUR_JOURS
    if jours > 0 and commande.livree_le and timezone.now() - commande.livree_le > timedelta(days=jours):
        return False, _l("Le délai de retour de %(j)d jours est dépassé.") % {"j": jours}
    return True, ""


def deja_retournes(commande):
    """Quantités déjà couvertes par une demande de retour ou d'échange non refusée, par SKU."""
    total = {}
    for demande in commande.demandes_sav.filter(type__in=TYPES_RETOUR).exclude(statut=StatutSAV.REFUSEE):
        for article in demande.articles or []:
            total[article.get("sku")] = total.get(article.get("sku"), 0) + int(article.get("quantite", 0))
    return total


def lignes_retournables(commande):
    """[(ligne, quantité restante)] pour les lignes qui peuvent encore faire l'objet d'un retour ou d'un échange."""
    pris = deja_retournes(commande)
    return [(ligne, ligne.quantite - pris.get(ligne.sku, 0)) for ligne in commande.lignes.select_related("variante")]


def variantes_de_remplacement(ligne):
    from catalog.models import Variante

    return list(
        Variante.objects.filter(produit_id=ligne.variante.produit_id, actif=True)
        .exclude(pk=ligne.variante_id)
        .order_by("ordre", "sku")
    )


def _numero():
    return "SAV-" + "".join(secrets.choice(ALPHABET) for _ in range(6))


def _verrouiller(commande):
    """Les demandes d'une même commande passent l'une après l'autre : ni double dossier, ni article compté deux fois."""
    return Commande.objects.select_for_update(no_key=True).get(pk=commande.pk)


@transaction.atomic
def deposer_retour(commande, type_demande, choix, message="", client=None):
    """Crée une demande guidée. `choix` : {sku: {"quantite": int, "motif": code, "souhait": sku|""}}."""
    commande = _verrouiller(commande)
    if type_demande not in TYPES_RETOUR:
        raise ApresVenteRefuse(_l("Type de demande inconnu."))
    ok, raison = retour_possible(commande)
    if not ok:
        raise ApresVenteRefuse(raison)
    restant = {ligne.sku: reste for ligne, reste in lignes_retournables(commande)}
    lignes = {ligne.sku: ligne for ligne in commande.lignes.select_related("variante")}
    articles = []
    for sku, info in choix.items():
        quantite = int(info.get("quantite") or 0)
        if quantite <= 0:
            continue
        if sku not in restant or quantite > restant[sku]:
            raise ApresVenteRefuse(_l("Quantité invalide pour %(s)s.") % {"s": sku})
        if info.get("motif") not in CODES_MOTIFS:
            raise ApresVenteRefuse(_l("Indiquez le motif pour %(s)s.") % {"s": sku})
        article = {"sku": sku, "quantite": quantite, "motif": info["motif"]}
        if type_demande == TypeSAV.ECHANGE:
            souhait = (info.get("souhait") or "").strip()
            autorises = {v.sku for v in variantes_de_remplacement(lignes[sku])}
            if souhait and souhait not in autorises:
                raise ApresVenteRefuse(_l("Remplacement indisponible pour %(s)s.") % {"s": sku})
            article["souhait"] = souhait
        articles.append(article)
    if not articles:
        raise ApresVenteRefuse(_l("Choisissez au moins un article."))
    return _creer(commande, type_demande, articles, (message or "").strip()[:1000], client)


@transaction.atomic
def deposer_remboursement(commande, message, client=None):
    from payments import services as paiements

    commande = _verrouiller(commande)
    if commande.statut_paiement != StatutPaiement.PAYE:
        raise ApresVenteRefuse(_l("Aucun paiement confirmé : il n'y a rien à rembourser."))
    tentative = paiements.tentative_payee(commande)
    if tentative is not None and paiements.montant_rembourse(commande) >= tentative.montant:
        raise ApresVenteRefuse(_l("Cette commande est déjà intégralement remboursée."))
    if (
        commande.demandes_sav.filter(type=TypeSAV.REMBOURSEMENT)
        .exclude(statut__in=(StatutSAV.CLOTUREE, StatutSAV.REFUSEE))
        .exists()
    ):
        raise ApresVenteRefuse(_l("Une demande de remboursement est déjà en cours pour cette commande."))
    message = (message or "").strip()
    if len(message) < 5:
        raise ApresVenteRefuse(_l("Expliquez brièvement votre demande."))
    return _creer(commande, TypeSAV.REMBOURSEMENT, [], message[:1000], client)


TYPES_GENERAUX = (TypeSAV.LIVRAISON, TypeSAV.PRODUIT, TypeSAV.AUTRE)


def deposer_demande_generale(commande, type_demande, message, client=None):
    """Question ou problème sur une commande (livraison, produit non conforme, autre) : ticket SAV sans article."""
    if type_demande not in TYPES_GENERAUX:
        raise ApresVenteRefuse(_l("Type de demande inconnu."))
    message = (message or "").strip()
    if len(message) < 5:
        raise ApresVenteRefuse(_l("Expliquez brièvement votre demande."))
    return _creer(commande, type_demande, [], message[:1000], client)


@transaction.atomic
def _creer(commande, type_demande, articles, message, client):
    demande = DemandeSAV.objects.create(
        numero=_numero(),
        commande=commande,
        type=type_demande,
        message=message or "(sans commentaire)",
        articles=articles,
    )
    evenement(commande, "sav_ouvert", _l("Demande %(n)s reçue") % {"n": demande.numero}, "client")
    journaliser(AuditEvent.Action.SAV_DEPOSE, acteur_libelle="client", cible=demande, type=type_demande)
    mettre_en_file("accuse_sav", f"accuse_sav:{demande.pk}", commande.email, commande=str(commande.pk), sav=demande.pk)
    return demande
