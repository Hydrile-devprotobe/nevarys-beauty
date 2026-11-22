"""Prestataire simulé : même contrat que Notch Pay, sans réseau ni débit.

Comportements déclenchés par le téléphone de contact (calqués sur les
numéros de test Notch Pay) :
- se terminant par 0003 : délai dépassé APRÈS création chez le prestataire ;
- se terminant par 0009 : délai dépassé AVANT création (rien n'existe).
Les autres issues (succès, refus, attente, sans notification, notification
rejouée, montant incohérent, succès tardif) se jouent sur la page simulée,
avec `manage.py nevarys_simuler_paiement`, ou dans les tests.
"""

import hashlib
import hmac
import json
import secrets

from django.conf import settings
from django.urls import reverse

from ..models import PaiementSimule
from .base import (
    ANNULE,
    ECHOUE,
    EN_ATTENTE,
    EXPIRE,
    REUSSI,
    ErreurIncertaine,
    Fournisseur,
    NonSupporte,
    Notification,
    ResultatInitiation,
    StatutFournisseur,
)

STATUTS = {
    "pending": EN_ATTENTE,
    "processing": EN_ATTENTE,
    "complete": REUSSI,
    "failed": ECHOUE,
    "canceled": ANNULE,
    "expired": EXPIRE,
}


def cle_signature():
    return hmac.new(settings.SECRET_KEY.encode(), b"nevarys-paiement-simule", hashlib.sha256).hexdigest()


def signer(corps: bytes):
    return hmac.new(cle_signature().encode(), corps, hashlib.sha256).hexdigest()


class Simule(Fournisseur):
    nom = "simule"
    remboursement_api = False

    def initier(self, tentative, commande, url_retour):
        if commande.telephone.endswith("0009"):
            raise ErreurIncertaine("Délai dépassé (simulé, avant création).")
        paiement, _ = PaiementSimule.objects.get_or_create(
            reference_marchande=tentative.reference_marchande,
            defaults={
                "reference_fournisseur": f"sim_{secrets.token_hex(8)}",
                "montant": tentative.montant,
                "operateur": tentative.operateur,
            },
        )
        if commande.telephone.endswith("0003"):
            raise ErreurIncertaine("Délai dépassé (simulé, après création).")
        url = settings.NEVARYS_BEAUTY_URL + reverse(
            "paiement_simule", urlconf="nevarys.urls_beauty", args=[paiement.reference_fournisseur]
        )
        return ResultatInitiation(paiement.reference_fournisseur, url, STATUTS[paiement.statut])

    def _paiement(self, tentative):
        return PaiementSimule.objects.filter(reference_marchande=tentative.reference_marchande).first()

    def consulter(self, tentative):
        paiement = self._paiement(tentative)
        if paiement is None:
            return StatutFournisseur(None)
        montant = paiement.montant_rapporte if paiement.montant_rapporte is not None else paiement.montant
        return StatutFournisseur(
            STATUTS[paiement.statut],
            montant,
            paiement.devise,
            paiement.reference_fournisseur,
            paiement.reference_marchande,
        )

    def annuler(self, tentative):
        paiement = self._paiement(tentative)
        if paiement is None or paiement.statut != "pending":
            return False
        paiement.statut = "canceled"
        paiement.save(update_fields=["statut"])
        return True

    def verifier_signature(self, corps, entetes):
        recue = entetes.get("X-Notch-Signature", "")
        return bool(recue) and hmac.compare_digest(signer(corps), recue)

    def lire_notification(self, corps):
        donnees = json.loads(corps)
        objet = donnees.get("data") or {}
        return Notification(
            str(donnees.get("id") or ""),
            str(donnees.get("type") or ""),
            str(objet.get("id") or ""),
            str(objet.get("reference") or ""),
        )

    def rembourser(self, tentative, montant, motif):
        raise NonSupporte("Le prestataire simulé n'offre pas de remboursement par API.")


def notification(paiement, type_evenement, identifiant=None):
    """Corps et signature d'une notification, au format des webhooks Notch Pay."""
    corps = json.dumps(
        {
            "id": identifiant or f"evt_{secrets.token_hex(8)}",
            "type": type_evenement,
            "data": {
                "id": paiement.reference_fournisseur,
                "reference": paiement.reference_marchande,
                "amount": paiement.montant_rapporte if paiement.montant_rapporte is not None else paiement.montant,
                "currency": paiement.devise,
                "status": paiement.statut,
            },
        }
    ).encode()
    return corps, signer(corps)
