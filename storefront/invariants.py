"""E02-L : contrôle en lecture seule des invariants financiers (stock, paiements, remboursements, cartes, ledger).

Ne corrige rien et n'écrit rien : hors transaction englobante, le contrôle s'exécute dans un instantané PostgreSQL
`REPEATABLE READ, READ ONLY`. Les écarts ne portent que des références techniques, jamais de donnée personnelle.
"""

from dataclasses import dataclass

from django.db import connection, transaction
from django.db.models import Count, F, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce

from commissions import rapprochement
from giftcards.models import CarteCadeau, MouvementCarte, StatutCarte, TypeMouvementCarte
from orders.models import Canal, Commande, StatutPaiement
from payments.models import StatutRemboursement, StatutTentative, TentativePaiement
from reservations.services import verifier_invariants

# Placé dans `storefront`, qu'aucune application n'importe : le contrôle lit plusieurs domaines sans créer de cycle.


@dataclass(frozen=True)
class Ecart:
    code: str
    reference: str
    detail: str


def _stock():
    for e in verifier_invariants():
        yield Ecart("stock_reserve", e["sku"], f"réservé {e['reserve']}, attendu {e['attendu']}")


def _paiements():
    # Une commande issue d'une réservation est réglée hors ligne : pas de tentative de paiement attendue.
    en_ligne = Commande.objects.exclude(canal=Canal.RESA)
    # Réglée entièrement par carte cadeau : aucune tentative ; la preuve est le débit de la carte, du même montant.
    debit = (
        MouvementCarte.objects.filter(commande=OuterRef("pk"), type=TypeMouvementCarte.UTILISATION)
        .values("commande")
        .annotate(total=Sum("montant"))
        .values("total")
    )
    sans_preuve = (
        en_ligne.filter(statut_paiement=StatutPaiement.PAYE)
        .annotate(
            reussies=Count("tentatives", filter=Q(tentatives__statut=StatutTentative.REUSSIE)),
            debit_carte=Coalesce(Subquery(debit), 0),
        )
        .filter(
            Q(paye_le__isnull=True) | (Q(reussies=0) & ~Q(total=0, carte_cadeau__gt=0, debit_carte=-F("carte_cadeau")))
        )
    )
    for reference in sans_preuve.values_list("reference", flat=True):
        yield Ecart("paye_sans_verification", reference, "payée sans tentative vérifiée")
    reussies = TentativePaiement.objects.filter(statut=StatutTentative.REUSSIE)
    for reference in reussies.exclude(montant=F("commande__total")).values_list("commande__reference", flat=True):
        yield Ecart("montant_encaisse", reference, "montant vérifié différent du total de la commande")
    doubles = reussies.values("commande__reference").annotate(n=Count("pk")).filter(n__gt=1)
    for ligne in doubles:
        yield Ecart("double_encaissement", ligne["commande__reference"], f"{ligne['n']} paiements réussis")


def _remboursements():
    rembourses = TentativePaiement.objects.annotate(
        rendu=Sum("remboursements__montant", filter=~Q(remboursements__statut=StatutRemboursement.ECHOUE))
    ).filter(rendu__gt=F("montant"))
    for reference, rendu, montant in rembourses.values_list("commande__reference", "rendu", "montant"):
        yield Ecart("trop_rembourse", reference, f"remboursé {rendu} XAF pour {montant} XAF encaissés")


def _cartes():
    activees = CarteCadeau.objects.filter(
        statut__in=(StatutCarte.ACTIVE, StatutCarte.BLOQUEE),
        mouvements__type=TypeMouvementCarte.ACTIVATION,
    ).values_list("pk", flat=True)
    suivies = CarteCadeau.objects.filter(pk__in=activees).annotate(total=Sum("mouvements__montant"))
    for reference, solde, total in suivies.exclude(solde=F("total")).values_list("reference", "solde", "total"):
        yield Ecart("solde_carte", reference, f"solde {solde} XAF, mouvements {total} XAF")


def _ledger():
    for constat in rapprochement.rapprocher_par_lots().critiques:
        yield Ecart(constat.code, constat.reference, constat.detail)


def _tous():
    ecarts = []
    for controle in (_stock, _paiements, _remboursements, _cartes):
        ecarts += list(controle())
    return ecarts


def controler():
    """Liste des écarts constatés (vide : tous les invariants tiennent)."""
    if connection.in_atomic_block:
        return _tous() + list(_ledger())
    with transaction.atomic(), connection.cursor() as curseur:
        curseur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        ecarts = _tous()
    return ecarts + list(_ledger())  # le rapprochement du ledger ouvre son propre instantané en lecture seule
