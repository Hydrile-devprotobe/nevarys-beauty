"""Contrat d'adaptateur de décaissement (version 1.0) et simulateur LOCAL déterministe.

Le contrat reprend les capacités nécessaires, sans inventer d'API de prestataire
(docs/lot06/B_PRESTATAIRES_ET_CONTRAT.md, R11) : décaisser avec une référence marchande unique (clé d'idempotence
côté NÉVARYS), consulter le statut par cette référence, authentifier une notification, la lire, rapprocher un
relevé ; le remboursement est optionnel (non supporté par défaut). Aucun faux adaptateur de prestataire réel : seul
le simulateur existe, il n'ouvre AUCUNE connexion réseau.

Scénarios du simulateur : déterminés par les DEUX derniers chiffres du numéro fictif du bénéficiaire.
  00 succès immédiat · 01 en attente puis succès (à interroger) · 02 échec définitif après acceptation
  03 refus immédiat (aucune opération créée) · 04 coupure AVANT acceptation (aucune opération)
  05 coupure APRÈS acceptation (l'opération existe) · 06 succès avec montant rapporté erroné
  07 succès puis annulation du prestataire (contradictoire) · 08 reste en attente indéfiniment (incertitude)
  autres : succès immédiat.
"""

import hashlib
import hmac
import json
import time
import uuid
from dataclasses import dataclass

from django.conf import settings
from django.db import IntegrityError, transaction

from payments.fournisseurs.base import ErreurDefinitive, ErreurIncertaine, NonSupporte

from .models import PayoutSimule

CONTRAT_VERSION = "1.0"
TAILLE_MAX_NOTIFICATION = 4096  # octets
TOLERANCE_HORLOGE = 300  # secondes (anti-rejeu : horodatage signé)

# Statuts normalisés d'un décaissement.
EN_ATTENTE, REUSSI, ECHOUE, ANNULE, INVERSE = "en_attente", "reussi", "echoue", "annule", "inverse"
STATUTS = (EN_ATTENTE, REUSSI, ECHOUE, ANNULE, INVERSE)


@dataclass
class ResultatDecaissement:
    reference_fournisseur: str
    statut: str = EN_ATTENTE


@dataclass
class StatutDecaissement:
    statut: str | None  # None : introuvable chez le prestataire (ne prouve PAS la non-exécution)
    montant: int | None = None
    devise: str = ""
    reference_fournisseur: str = ""
    reference_marchande: str = ""


@dataclass
class NotificationDecaissement:
    cle_dedup: str
    reference_marchande: str
    statut: str
    montant: int | None
    devise: str
    emis_le: float


class AdaptateurDecaissement:
    """Interface du contrat v1.0. Toute implémentation doit passer la suite de conformité (tests/test_adaptateur.py)."""

    nom = "abstrait"
    version_contrat = CONTRAT_VERSION
    remboursement = False

    def decaisser(self, *, cle, montant, devise, operateur, numero) -> ResultatDecaissement:
        raise NotImplementedError

    def consulter(self, *, cle) -> StatutDecaissement:
        raise NotImplementedError

    def verifier_signature(self, corps: bytes, entetes) -> bool:
        raise NotImplementedError

    def lire_notification(self, corps: bytes) -> NotificationDecaissement:
        raise NotImplementedError

    def rembourser(self, *, cle, montant, motif):
        raise NonSupporte

    def rapprocher(self, releve: list[dict]) -> list[dict]:
        raise NotImplementedError


def _scenario(numero):
    return numero[-2:] if numero[-2:].isdigit() else "00"


class Simule(AdaptateurDecaissement):
    nom = "simule"

    # -- appels du marchand -------------------------------------------------------------------------------------
    def decaisser(self, *, cle, montant, devise, operateur, numero):
        scenario = _scenario(numero)
        if devise != "XAF" or not isinstance(montant, int) or montant <= 0:
            raise ErreurDefinitive("montant ou devise invalide")
        if scenario == "03":
            raise ErreurDefinitive("refus simulé : numéro refusé")
        if scenario == "04":
            raise ErreurIncertaine("coupure simulée avant acceptation")
        try:
            with transaction.atomic():
                op = PayoutSimule.objects.create(
                    reference_fournisseur="SIM-" + uuid.uuid4().hex[:12].upper(),
                    reference_marchande=cle,
                    montant=montant,
                    devise=devise,
                    operateur=operateur,
                    numero_masque="*" * 6 + numero[-3:],
                    scenario=scenario,
                    statut="success" if scenario in ("00", "06", "07") else "pending",
                    montant_rapporte=montant - 1 if scenario == "06" else montant,
                )
        except (
            IntegrityError
        ):  # même référence : on renvoie l'opération existante ET on compte l'appel (rejeu détectable)
            op = PayoutSimule.objects.get(reference_marchande=cle)
            PayoutSimule.objects.filter(pk=op.pk).update(emissions=op.emissions + 1)
        if scenario == "05":
            raise ErreurIncertaine("coupure simulée après acceptation")
        return ResultatDecaissement(op.reference_fournisseur, EN_ATTENTE if op.statut == "pending" else REUSSI)

    def consulter(self, *, cle):
        op = PayoutSimule.objects.filter(reference_marchande=cle).first()
        if op is None:
            return StatutDecaissement(None)
        statut = op.statut
        if statut == "pending" and op.scenario in ("01", "05"):
            statut = "pending"  # reste en attente jusqu'à avancer()
        return StatutDecaissement(
            {"pending": EN_ATTENTE, "success": REUSSI, "failed": ECHOUE, "reversed": INVERSE, "cancelled": ANNULE}[
                statut
            ],
            op.montant_rapporte,
            op.devise,
            op.reference_fournisseur,
            op.reference_marchande,
        )

    # -- pilotage du simulateur (tests, recette) ---------------------------------------------------------------
    @staticmethod
    def avancer(cle, vers=None):
        """Fait progresser l'opération simulée selon le scénario ; `vers` force un statut."""
        op = PayoutSimule.objects.get(reference_marchande=cle)
        if vers is None:
            vers = {"01": "success", "05": "success", "02": "failed", "08": "pending"}.get(op.scenario, op.statut)
        PayoutSimule.objects.filter(pk=op.pk).update(statut=vers)
        return vers

    # -- notifications (callbacks) -------------------------------------------------------------------------------
    @staticmethod
    def _secret():
        secret = settings.NEVARYS_PAYOUT_SECRET_SIMULE
        if not secret:
            raise RuntimeError("Secret du simulateur absent (fictif, fourni par l'environnement).")
        return secret.encode()

    @classmethod
    def signer(cls, corps: bytes, horodatage: int):
        return hmac.new(cls._secret(), f"{horodatage}.".encode() + corps, hashlib.sha256).hexdigest()

    @classmethod
    def notification(
        cls, cle, *, statut=None, horodatage=None, event_id=None, montant=None, devise=None, pas_signe=False
    ):
        """Fabrique (corps, entetes) d'un callback simulé ; les paramètres permettent de fabriquer des cas erronés."""
        op = PayoutSimule.objects.get(reference_marchande=cle)
        corps = json.dumps(
            {
                "event_id": event_id or f"evt-{uuid.uuid4().hex[:16]}",
                "reference": cle,
                "statut": statut
                or {"pending": EN_ATTENTE, "success": REUSSI, "failed": ECHOUE}.get(op.statut, op.statut),
                "montant": op.montant_rapporte if montant is None else montant,
                "devise": devise or op.devise,
            }
        ).encode()
        ts = int(horodatage if horodatage is not None else time.time())
        entetes = {"X-Sim-Timestamp": str(ts), "X-Sim-Signature": "0" * 64 if pas_signe else cls.signer(corps, ts)}
        return corps, entetes

    def verifier_signature(self, corps, entetes):
        try:
            ts = int(entetes.get("X-Sim-Timestamp", ""))
            attendu = self.signer(corps, ts)
        except (ValueError, TypeError, RuntimeError):
            return False
        if abs(time.time() - ts) > TOLERANCE_HORLOGE:
            return False
        return hmac.compare_digest(attendu, str(entetes.get("X-Sim-Signature", "")))

    def lire_notification(self, corps):
        d = json.loads(corps)
        montant = d.get("montant")
        return NotificationDecaissement(
            cle_dedup=str(d["event_id"])[:120],
            reference_marchande=str(d["reference"])[:60],
            statut=str(d["statut"])[:20],
            montant=montant if isinstance(montant, int) and not isinstance(montant, bool) else None,
            devise=str(d.get("devise", ""))[:3],
            emis_le=time.time(),
        )

    def rapprocher(self, releve):
        """Compare un relevé simulé [{reference, statut, montant}] à l'état du prestataire simulé : écarts."""
        ecarts = []
        for ligne in releve:
            op = PayoutSimule.objects.filter(reference_marchande=ligne["reference"]).first()
            if op is None:
                ecarts.append({"reference": ligne["reference"], "ecart": "inconnu_du_prestataire"})
            elif (op.statut, op.montant_rapporte) != (ligne["statut"], ligne["montant"]):
                ecarts.append({"reference": ligne["reference"], "ecart": "statut_ou_montant"})
        return ecarts


def adaptateur():
    """Le seul adaptateur disponible au LOT 06 est le simulateur ; aucun prestataire réel n'est sélectionné."""
    nom = getattr(settings, "NEVARYS_PAYOUT_ADAPTATEUR", "simule")
    if nom != "simule":
        raise ValueError("Aucun adaptateur de décaissement réel n'est autorisé (simulation locale seulement).")
    return Simule()
