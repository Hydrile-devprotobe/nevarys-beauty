"""Interface commune des prestataires Mobile Money."""

from dataclasses import dataclass

from django.conf import settings
from django.utils.module_loading import import_string

CONTRAT_VERSION = "1.0"  # contrat d'adaptateur (collecte ici, décaissement : retraits.adaptateur) — LOT 06

# Statuts normalisés
EN_ATTENTE, REUSSI, ECHOUE, EXPIRE, ANNULE = "en_attente", "reussi", "echoue", "expire", "annule"
TERMINAUX_IMPAYES = (ECHOUE, EXPIRE, ANNULE)


class ErreurIncertaine(Exception):
    """Délai dépassé, coupure réseau, 5xx ou 429 : l'issue de l'appel est inconnue."""


class ErreurDefinitive(Exception):
    """Refus explicite du prestataire (4xx) : aucune opération n'a été créée."""


class NonSupporte(Exception):
    """Capacité non activée ou non documentée pour ce prestataire."""


@dataclass
class ResultatInitiation:
    reference_fournisseur: str
    url_paiement: str
    statut: str = EN_ATTENTE


@dataclass
class StatutFournisseur:
    statut: str | None  # None : introuvable chez le prestataire
    montant: int | None = None
    devise: str = ""
    reference_fournisseur: str = ""
    reference_marchande: str = ""

    @property
    def introuvable(self):
        return self.statut is None


@dataclass
class Notification:
    cle_dedup: str
    type: str
    reference_fournisseur: str
    reference_marchande: str


class Fournisseur:
    nom = "abstrait"
    version_contrat = CONTRAT_VERSION
    remboursement_api = False
    hotes_paiement: tuple = ()

    def initier(self, tentative, commande, url_retour) -> ResultatInitiation:
        raise NotImplementedError

    def consulter(self, tentative) -> StatutFournisseur:
        raise NotImplementedError

    def annuler(self, tentative) -> bool:
        raise NonSupporte

    def verifier_signature(self, corps: bytes, entetes) -> bool:
        raise NotImplementedError

    def lire_notification(self, corps: bytes) -> Notification:
        raise NotImplementedError

    def rembourser(self, tentative, montant, motif):
        raise NonSupporte


def fournisseur(nom=None):
    nom = nom or settings.NEVARYS_PAIEMENT_ADAPTATEUR
    if nom != "simule" and getattr(settings, "NEVARYS_PAIEMENT_RESEAU_INTERDIT", False):
        raise ValueError("Appel à un prestataire de paiement interdit dans cet environnement (simulation locale).")
    chemins = {
        "simule": "payments.fournisseurs.simule.Simule",
        "notchpay": "payments.fournisseurs.notchpay.NotchPay",
    }
    if nom not in chemins:
        raise ValueError("Prestataire de paiement inconnu.")
    return import_string(chemins[nom])()


def montant_entier(valeur):
    """Montant XAF entier strict ; None si la valeur n'est pas un entier exact."""
    try:
        if isinstance(valeur, bool):
            return None
        nombre = float(valeur)
    except (TypeError, ValueError):
        return None
    return int(nombre) if nombre.is_integer() else None
