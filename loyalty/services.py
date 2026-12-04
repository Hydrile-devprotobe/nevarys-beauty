"""Moteur NÉVARYS PRIVILÈGE : points en lots (FIFO par expiration), niveaux glissants, bons personnels.

Invariants : un seul gain par commande (contrainte base) ; les points ne se créditent qu'après livraison d'une commande
payée ; un remboursement retire les points au prorata (dette si déjà dépensés) ; toute écriture se fait sous verrou du
client ; rien n'est crédité tant que le programme n'est pas ouvert commercialement par la Direction.
"""

import calendar
from datetime import timedelta

from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from customers.models import Client
from operations.models import AuditEvent, journaliser
from orders.models import Commande, StatutPaiement
from promotions.models import Promotion, StatutPromotion, TypePromotion, TypeRemise

from .models import RANG, Niveau, ParametresFidelite, TransactionPoints, TypeTransaction

LOTS = [TypeTransaction.GAIN, TypeTransaction.AJUSTEMENT, TypeTransaction.PARRAINAGE]


def ajouter_mois(date, mois):
    """Date + `mois` mois calendaires (fin de mois ramenée au dernier jour : 31 janv. + 1 mois = 28/29 févr.)."""
    total = date.month - 1 + mois
    annee, mois_cible = date.year + total // 12, total % 12 + 1
    jour = min(date.day, calendar.monthrange(annee, mois_cible)[1])
    return date.replace(year=annee, month=mois_cible, day=jour)


class FideliteRefusee(Exception):
    pass


# --- Lecture ----------------------------------------------------------------------------------------------------------


def client_de(commande):
    """Compte rattaché à la commande : le compte connecté, sinon le compte à l'e-mail vérifié identique."""
    if commande.client_id:
        return commande.client
    if not commande.email:  # commande issue d'une réservation sans e-mail (DEC-274) : aucun rapprochement
        return None
    return Client.objects.filter(
        email__iexact=commande.email, email_verifie_le__isnull=False, supprime_le__isnull=True
    ).first()


def base_eligible(commande):
    """FCFA éligibles : produits après remise, hors livraison."""
    if commande.numerique:  # l'achat d'une carte cadeau ne donne pas de points : ils viennent à son utilisation
        return 0
    return max(0, commande.sous_total - commande.remise)


def points_de(commande, parametres=None):
    parametres = parametres or ParametresFidelite.charger()
    return base_eligible(commande) // parametres.fcfa_par_point


def solde(client, maintenant=None):
    maintenant = maintenant or timezone.now()
    lots = TransactionPoints.objects.filter(client=client, type__in=LOTS, restant__gt=0).filter(
        expire_le__gt=maintenant
    )
    credits = lots.aggregate(t=Sum("restant"))["t"] or 0
    dettes = TransactionPoints.objects.filter(client=client, dette__gt=0).aggregate(t=Sum("dette"))["t"] or 0
    return max(0, credits - dettes)


def expire_bientot(client, jours=30, maintenant=None):
    maintenant = maintenant or timezone.now()
    lots = TransactionPoints.objects.filter(
        client=client,
        type__in=LOTS,
        restant__gt=0,
        expire_le__gt=maintenant,
        expire_le__lte=maintenant + timedelta(days=jours),
    ).order_by("expire_le")
    premier = lots.first()
    return (lots.aggregate(t=Sum("restant"))["t"] or 0, premier.expire_le if premier else None)


def depenses_eligibles(email, maintenant=None):
    """FCFA éligibles sur 12 mois glissants : commandes payées et livrées, nettes des remboursements (au prorata)."""
    maintenant = maintenant or timezone.now()
    total = 0
    commandes = Commande.objects.filter(
        email__iexact=email,
        statut_paiement=StatutPaiement.PAYE,
        livree_le__isnull=False,
        livree_le__gte=ajouter_mois(maintenant, -12),
        annulee_le__isnull=True,
    ).prefetch_related("remboursements")
    for commande in commandes:
        base = base_eligible(commande)
        rembourse = sum(r.montant for r in commande.remboursements.all() if r.statut != "echoue")
        if commande.total:
            base = base - round(base * min(1, rembourse / commande.total))
        total += max(0, base)
    return total


def niveau_pour(montant, parametres=None):
    parametres = parametres or ParametresFidelite.charger()
    for niveau in (Niveau.PLATINUM, Niveau.GOLD, Niveau.SILVER):
        if montant >= parametres.seuil(niveau):
            return niveau
    return Niveau.ESSENTIEL


def niveau_de(email, maintenant=None):
    return niveau_pour(depenses_eligibles(email, maintenant)) if email else Niveau.ESSENTIEL


def niveau_suffisant(email, minimum):
    """Offres par niveau : réservées aux membres, et seulement quand le programme est ouvert."""
    if not email or not ParametresFidelite.charger().actif:
        return False
    return RANG[niveau_de(email)] >= RANG[minimum]


def progression(client, maintenant=None):
    """Niveau courant, montant sur 12 mois, niveau suivant et reste à acheter."""
    parametres = ParametresFidelite.charger()
    montant = depenses_eligibles(client.email, maintenant)
    niveau = niveau_pour(montant, parametres)
    ordre = [Niveau.ESSENTIEL, Niveau.SILVER, Niveau.GOLD, Niveau.PLATINUM]
    suivant = ordre[ordre.index(niveau) + 1] if niveau != Niveau.PLATINUM else None
    reste = parametres.seuil(suivant) - montant if suivant else 0
    palier_bas = parametres.seuil(niveau)
    palier_haut = parametres.seuil(suivant) if suivant else None
    pourcentage = 100 if suivant is None else int((montant - palier_bas) * 100 / (palier_haut - palier_bas))
    return {
        "niveau": niveau,
        "libelle": Niveau(niveau).label,
        "montant": montant,
        "suivant": suivant,
        "libelle_suivant": Niveau(suivant).label if suivant else "",
        "reste": max(0, reste),
        "pourcentage": max(0, min(100, pourcentage)),
    }


# --- Écriture (toutes sous verrou du client) --------------------------------------------------------------------------


def _verrouiller(client):
    return Client.objects.select_for_update().get(pk=client.pk)


def _absorber_dettes(client, lot):
    """Les dettes de retrait ouvertes (plus anciennes d'abord) sont réglées par le nouveau lot."""
    for ouverte in TransactionPoints.objects.filter(client=client, dette__gt=0).order_by("cree_le", "id"):
        if lot.restant == 0:
            break
        prise = min(lot.restant, ouverte.dette)
        lot.restant -= prise
        ouverte.dette -= prise
        ouverte.save(update_fields=["dette"])
    lot.save(update_fields=["restant"])


@transaction.atomic
def crediter_livraison(commande):
    """Appelé à la livraison. Idempotent. Retourne la transaction ou None (programme fermé, pas de compte, 0 point)."""
    parametres = ParametresFidelite.charger()
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    if not parametres.actif or commande.statut_paiement != StatutPaiement.PAYE or commande.annulee_le:
        return None
    client = client_de(commande)
    if client is None:
        return None
    client = _verrouiller(client)
    if TransactionPoints.objects.filter(commande=commande, type=TypeTransaction.GAIN).exists():
        return None
    points = points_de(commande, parametres)
    if points <= 0:
        return None
    lot = TransactionPoints.objects.create(
        client=client,
        type=TypeTransaction.GAIN,
        points=points,
        restant=points,
        expire_le=ajouter_mois(timezone.now(), parametres.validite_mois),
        commande=commande,
        motif=_("Commande %(r)s livrée") % {"r": commande.reference},
    )
    _absorber_dettes(client, lot)
    journaliser(AuditEvent.Action.FIDELITE, cible=client, evenement="gain", points=points, commande=commande.reference)
    return lot


@transaction.atomic
def retirer_remboursement(commande):
    """Retrait au prorata du remboursé cumulé. Appelé après chaque remboursement enregistré. Idempotent par cumul."""
    gain = TransactionPoints.objects.filter(commande=commande, type=TypeTransaction.GAIN).first()
    if gain is None or not commande.total:
        return None
    from payments import services as paiements

    tentative = paiements.tentative_payee(commande)
    paye = tentative.montant if tentative else commande.total
    cible = round(gain.points * min(1, paiements.montant_rembourse(commande) / paye))
    deja = -(
        TransactionPoints.objects.filter(commande=commande, type=TypeTransaction.RETRAIT).aggregate(t=Sum("points"))[
            "t"
        ]
        or 0
    )
    a_retirer = cible - deja
    if a_retirer <= 0:
        return None
    client = _verrouiller(gain.client)
    pris, restant_a_prendre = 0, a_retirer
    for lot in TransactionPoints.objects.filter(
        client=client, type__in=LOTS, restant__gt=0, expire_le__gt=timezone.now()
    ).order_by("-expire_le", "-id"):  # on reprend d'abord les points les plus récents (ceux de la commande remboursée)
        part = min(lot.restant, restant_a_prendre)
        lot.restant -= part
        lot.save(update_fields=["restant"])
        pris += part
        restant_a_prendre -= part
        if not restant_a_prendre:
            break
    transaction_retrait = TransactionPoints.objects.create(
        client=client,
        type=TypeTransaction.RETRAIT,
        points=-a_retirer,
        dette=restant_a_prendre,
        commande=commande,
        motif=_("Remboursement de la commande %(r)s") % {"r": commande.reference},
    )
    journaliser(
        AuditEvent.Action.FIDELITE,
        cible=client,
        evenement="retrait",
        points=a_retirer,
        dette=restant_a_prendre,
        commande=commande.reference,
    )
    return transaction_retrait


def _consommer(client, points):
    """Consomme `points` dans les lots, ceux qui expirent en premier d'abord. Vérifie le solde sous verrou."""
    if points <= 0:
        raise FideliteRefusee(_("Nombre de points invalide."))
    if solde(client) < points:
        raise FideliteRefusee(_("Solde de points insuffisant."))
    reste = points
    for lot in TransactionPoints.objects.filter(
        client=client, type__in=LOTS, restant__gt=0, expire_le__gt=timezone.now()
    ).order_by("expire_le", "id"):
        part = min(lot.restant, reste)
        lot.restant = F("restant") - part
        lot.save(update_fields=["restant"])
        reste -= part
        if not reste:
            break


def _bon(client, valeur, parametres, nom, source):
    from promotions.services import generer_code

    maintenant = timezone.now()
    return Promotion.objects.create(
        nom=nom,
        slug=f"bon-{generer_code(10).lower()}",
        type=TypePromotion.CODE,
        code=generer_code(),
        type_remise=TypeRemise.MONTANT,
        valeur=valeur,
        minimum_panier=valeur,
        limite_globale=1,
        limite_par_client=1,
        reserve_a=client.email,
        public=False,
        statut=StatutPromotion.ACTIVE,
        debut=maintenant,
        fin=maintenant + timedelta(days=parametres.bon_validite_jours),
        description=source,
    )


@transaction.atomic
def echanger(client, points, *, recompense=None):
    """Échange des points contre un bon personnel (code à usage unique, valeur = points × valeur du point)."""
    parametres = ParametresFidelite.charger()
    if not parametres.actif:
        raise FideliteRefusee(_("Le programme NÉVARYS PRIVILÈGE n'est pas encore ouvert."))
    client = _verrouiller(client)
    if recompense is not None:
        if not recompense.actif:
            raise FideliteRefusee(_("Cette récompense n'est plus proposée."))
        if RANG[niveau_de(client.email)] < RANG[recompense.niveau_minimum]:
            raise FideliteRefusee(_("Cette récompense est réservée à un niveau supérieur."))
        points, valeur, nom = recompense.cout_points, recompense.valeur_fcfa, recompense.nom
    else:
        if points < parametres.conversion_minimum:
            raise FideliteRefusee(_("Un bon demande au moins %(n)d points.") % {"n": parametres.conversion_minimum})
        valeur, nom = points * parametres.valeur_point, _("Bon PRIVILÈGE")
    _consommer(client, points)
    promotion = _bon(client, valeur, parametres, nom, _("Bon personnel NÉVARYS PRIVILÈGE"))
    ligne = TransactionPoints.objects.create(
        client=client,
        type=TypeTransaction.UTILISATION,
        points=-points,
        recompense=recompense,
        promotion=promotion,
        motif=nom[:200],
    )
    journaliser(AuditEvent.Action.FIDELITE, cible=client, evenement="echange", points=points, valeur=valeur)
    return ligne


@transaction.atomic
def ajuster(client, points, motif, acteur):
    """Ajustement manuel motivé de la Direction (positif : nouveau lot ; négatif : consommation, jamais sous zéro)."""
    if not motif.strip():
        raise FideliteRefusee(_("Le motif est obligatoire."))
    if points == 0:
        raise FideliteRefusee(_("Indiquez un nombre de points non nul."))
    parametres = ParametresFidelite.charger()
    client = _verrouiller(client)
    if points > 0:
        lot = TransactionPoints.objects.create(
            client=client,
            type=TypeTransaction.AJUSTEMENT,
            points=points,
            restant=points,
            expire_le=ajouter_mois(timezone.now(), parametres.validite_mois),
            motif=motif[:200],
            acteur=acteur,
        )
        _absorber_dettes(client, lot)
    else:
        _consommer(client, -points)
        TransactionPoints.objects.create(
            client=client, type=TypeTransaction.AJUSTEMENT, points=points, motif=motif[:200], acteur=acteur
        )
    journaliser(AuditEvent.Action.FIDELITE, acteur=acteur, cible=client, evenement="ajustement", points=points)


def expirer(maintenant=None):
    """Tâche planifiée, idempotente : les lots échus passent à zéro et laissent une trace d'expiration."""
    maintenant = maintenant or timezone.now()
    nombre = 0
    for lot in TransactionPoints.objects.filter(type__in=LOTS, restant__gt=0, expire_le__lte=maintenant).select_related(
        "client"
    ):
        with transaction.atomic():
            verrou = TransactionPoints.objects.select_for_update().get(pk=lot.pk)
            if verrou.restant == 0:
                continue
            TransactionPoints.objects.create(
                client=lot.client,
                type=TypeTransaction.EXPIRATION,
                points=-verrou.restant,
                motif=_("Points expirés"),
                commande=None,
            )
            verrou.restant = 0
            verrou.save(update_fields=["restant"])
            nombre += 1
    return {"points_expires": nombre}


def membres(maintenant=None):
    """[(email, montant 12 mois, niveau)] pour tous les acheteurs ayant des commandes livrées sur 12 mois."""
    maintenant = maintenant or timezone.now()
    parametres = ParametresFidelite.charger()
    cumul = {}
    commandes = Commande.objects.filter(
        statut_paiement=StatutPaiement.PAYE,
        livree_le__isnull=False,
        livree_le__gte=ajouter_mois(maintenant, -12),
        annulee_le__isnull=True,
    ).prefetch_related("remboursements")
    for commande in commandes:
        base = base_eligible(commande)
        rembourse = sum(r.montant for r in commande.remboursements.all() if r.statut != "echoue")
        if commande.total:
            base -= round(base * min(1, rembourse / commande.total))
        cle = commande.email.lower()
        if not cle:  # sans e-mail (DEC-274) : aucun rapprochement par adresse
            continue
        cumul[cle] = cumul.get(cle, 0) + max(0, base)
    return sorted(
        ((email, montant, niveau_pour(montant, parametres)) for email, montant in cumul.items()),
        key=lambda x: -x[1],
    )


def indicateurs(maintenant=None):
    maintenant = maintenant or timezone.now()
    parametres = ParametresFidelite.charger()
    lots = TransactionPoints.objects.filter(type__in=LOTS, restant__gt=0, expire_le__gt=maintenant)
    en_circulation = lots.aggregate(t=Sum("restant"))["t"] or 0
    dettes = TransactionPoints.objects.filter(dette__gt=0).aggregate(t=Sum("dette"))["t"] or 0
    en_circulation = max(0, en_circulation - dettes)
    depuis = maintenant - timedelta(days=30)

    def somme(type_):
        return abs(
            TransactionPoints.objects.filter(type=type_, cree_le__gte=depuis).aggregate(t=Sum("points"))["t"] or 0
        )

    return {
        "actif": parametres.actif,
        "en_circulation": en_circulation,
        "passif_fcfa": en_circulation * parametres.valeur_point,
        "porteurs": lots.values("client").distinct().count(),
        "gagnes_30j": somme(TypeTransaction.GAIN),
        "utilises_30j": somme(TypeTransaction.UTILISATION),
        "expires_30j": somme(TypeTransaction.EXPIRATION),
        "retires_30j": somme(TypeTransaction.RETRAIT),
    }
