"""Fabriques de test des commissions : données FICTIVES uniquement."""

import uuid
from datetime import timedelta

from django.utils import timezone

from accounts.roles import DIRECTION, FINANCE, VENTES
from accounts.tests.outils import creer_compte
from affiliation.models import AttributionVente
from affiliation.tests.outils import actif, ouvrir
from commissions.models import ParametresCommission, RegleCommission
from orders.models import Commande, StatutLogistique, StatutPaiement
from reservations.tests.outils import catalogue


def equipe():
    return {
        "direction": creer_compte(email="direction@nevarys.test", role=DIRECTION),
        "direction2": creer_compte(email="direction2@nevarys.test", role=DIRECTION),
        "finance": creer_compte(email="finance@nevarys.test", role=FINANCE),
        "finance2": creer_compte(email="finance2@nevarys.test", role=FINANCE),
        "ventes": creer_compte(email="ventes@nevarys.test", role=VENTES),
    }


def programme(actif_=True):
    p = ParametresCommission.courants()
    p.programme_actif = actif_
    p.bloque_par_rapprochement = False
    p.save()
    return p


def regle(proposeur, approbateur, *, version="H-PILOTE-1", taux=500, delai=14, effet=None, **kw):
    """Règle APPROUVÉE créée directement (hypothèse de test) avec une date d'effet passée."""
    return RegleCommission.objects.create(
        version=version,
        taux_pour_dix_mille=taux,
        delai_validation_jours=delai,
        effet_le=effet or timezone.now() - timedelta(days=30),
        motif="Hypothèse de test fictive, non décision commerciale",
        proposee_par=proposeur,
        approuvee_par=approbateur,
        approuvee_le=timezone.now() - timedelta(days=31),
        statut="approuvee",
        **kw,
    )


def vente(
    marche,
    zone,
    affilie,
    *,
    sous_total=20000,
    remise=0,
    frais=1500,
    taxes=0,
    carte=0,
    payee=True,
    livree=True,
    figee=True,
    quand=None,
):
    quand = quand or timezone.now() - timedelta(days=1)
    total = sous_total - remise - carte + frais
    commande = Commande.objects.create(
        reference=f"T{uuid.uuid4().hex[:10].upper()}",
        jeton_sel=uuid.uuid4().hex,
        jeton_empreinte=uuid.uuid4().hex,
        canal="web",
        marche=marche,
        pays="CM",
        devise="XAF",
        statut_paiement=StatutPaiement.PAYE if payee else StatutPaiement.EN_ATTENTE,
        statut_logistique=StatutLogistique.LIVREE if livree else StatutLogistique.EXPEDIEE,
        nom="Client Fictif",
        telephone="+237655000001",
        zone=zone,
        zone_libelle="Douala",
        quartier="Akwa",
        sous_total=sous_total,
        frais_livraison=frais,
        taxes_incluses=taxes,
        remise=remise,
        carte_cadeau=carte,
        total=total,
        reservation_expire_le=quand,
        paye_le=quand if payee else None,
        livree_le=quand if livree else None,
    )
    attribution = AttributionVente.objects.create(
        commande=commande, affilie=affilie, mode="automatique", fige_le=quand if figee else None
    )
    return commande, attribution


def rembourser(commande, montant, statut="execute"):
    from payments.models import Remboursement, StatutTentative, TentativePaiement

    tentative = commande.tentatives.first() or TentativePaiement.objects.create(
        commande=commande,
        reference_marchande=uuid.uuid4().hex[:20],
        fournisseur="simule",
        operateur="mtn",
        montant=commande.total,
        statut=StatutTentative.REUSSIE,
    )
    return Remboursement.objects.create(
        commande=commande, tentative=tentative, montant=montant, mode="manuel", statut=statut, motif="Retour fictif"
    )


def socle(test):
    """Catalogue, équipe, affiliés actifs, programme actif, règle hypothétique 5 % / 14 jours."""
    test.marche, test.zone, test.variante = catalogue(stock=10)
    test.e = equipe()
    ouvrir()
    test.a1 = actif(test.e["direction"])
    test.a2 = actif(test.e["direction"], email="bea@example.com", telephone="677 00 11 22", nom="Bea B.")
    programme()
    test.regle = regle(test.e["finance"], test.e["direction"])
