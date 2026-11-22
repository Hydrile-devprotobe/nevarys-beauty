"""Adaptateur de recette Notch Pay (page hébergée, MTN MoMo et Orange Money).

Sources : documentation développeur Notch Pay consultée le 22/11/2026
(developer.notchpay.co : authentication, api-reference/payments,
initialize-a-payment, retrieve-a-payment, cancel-a-payment,
get-started/webhooks/verify, get-started/testing, accept-payments/refunds).

- Base https://api.notchpay.co ; clé publique dans « Authorization »,
  clé privée dans « X-Grant » pour les opérations sensibles.
- POST /payments : amount, currency, email|phone|customer, reference,
  callback, description, locked_channel (cm.mtn, cm.orange),
  locked_country, locked_currency. Réponse : transaction{id, reference,
  status}, authorization_url.
- GET /payments/{reference} : « Your custom reference » (référence
  marchande). Statuts : pending, processing, complete, failed, canceled,
  expired.
- DELETE /payments/{reference} : annule un paiement « pending ».
- Une référence déjà utilisée renvoie 409 : c'est la garantie
  d'idempotence documentée (aucun en-tête Idempotency-Key n'est publié).
- Webhooks : HMAC SHA-256 hexadécimal du corps brut avec la clé de
  hachage (hsk_…), en-tête x-notch-signature. Événement {id, type, data}.
- Remboursements : POST /refunds décrit dans un guide mais absent de la
  référence d'API et de l'OpenAPI : désactivé tant que le contrat et le bac
  à sable ne l'ont pas validé (NOTCHPAY_REMBOURSEMENT_API).
"""

import hashlib
import hmac
import json
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

from .base import (
    ANNULE,
    ECHOUE,
    EN_ATTENTE,
    EXPIRE,
    REUSSI,
    ErreurDefinitive,
    ErreurIncertaine,
    Fournisseur,
    NonSupporte,
    Notification,
    ResultatInitiation,
    StatutFournisseur,
    montant_entier,
)

STATUTS = {
    "pending": EN_ATTENTE,
    "processing": EN_ATTENTE,
    "complete": REUSSI,
    "failed": ECHOUE,
    "canceled": ANNULE,
    "cancelled": ANNULE,
    "expired": EXPIRE,
}
CANAUX = {"mtn": "cm.mtn", "orange": "cm.orange"}


class NotchPay(Fournisseur):
    nom = "notchpay"
    hotes_paiement = ("pay.notchpay.co",)

    def __init__(self):
        self.base = settings.NOTCHPAY_BASE_URL.rstrip("/")
        self.cle_publique = settings.NOTCHPAY_PUBLIC_KEY
        self.cle_privee = settings.NOTCHPAY_PRIVATE_KEY
        self.cle_hachage = settings.NOTCHPAY_HASH_KEY
        self.remboursement_api = settings.NOTCHPAY_REMBOURSEMENT_API
        self.delai = settings.NOTCHPAY_DELAI_SECONDES

    def _requete(self, methode, chemin, corps=None, privee=False):
        if not self.cle_publique:
            raise ErreurDefinitive("Clé publique Notch Pay absente.")
        entetes = {"Authorization": self.cle_publique, "Accept": "application/json"}
        if privee:
            entetes["X-Grant"] = self.cle_privee
        donnees = None
        if corps is not None:
            donnees = json.dumps(corps).encode()
            entetes["Content-Type"] = "application/json"
        if not self.base.startswith("https://"):
            raise ErreurDefinitive("NOTCHPAY_BASE_URL doit être en HTTPS.")
        requete = urllib.request.Request(  # noqa: S310 — schéma HTTPS vérifié ci-dessus
            self.base + chemin, data=donnees, method=methode, headers=entetes
        )
        try:
            with urllib.request.urlopen(requete, timeout=self.delai) as reponse:  # noqa: S310 — HTTPS vérifié
                return reponse.status, json.loads(reponse.read() or b"{}")
        except urllib.error.HTTPError as exc:
            try:
                contenu = json.loads(exc.read() or b"{}")
            except ValueError:
                contenu = {}
            if exc.code >= 500 or exc.code == 429:
                raise ErreurIncertaine(f"Notch Pay HTTP {exc.code}") from exc
            return exc.code, contenu
        except (TimeoutError, urllib.error.URLError, ConnectionError) as exc:
            raise ErreurIncertaine("Notch Pay injoignable ou délai dépassé") from exc

    def _statut(self, transaction):
        return StatutFournisseur(
            STATUTS.get(str(transaction.get("status", "")).lower(), EN_ATTENTE),
            montant_entier(transaction.get("amount")),
            str(transaction.get("currency", "")).upper(),
            str(transaction.get("id") or ""),
            str(transaction.get("reference") or ""),
        )

    def initier(self, tentative, commande, url_retour):
        corps = {
            "amount": tentative.montant,
            "currency": "XAF",
            "email": commande.email,  # reçu ; le portefeuille débité est saisi sur la page hébergée
            "reference": tentative.reference_marchande,
            "callback": url_retour,
            "description": f"NÉVARYS — commande {commande.reference}",
            "locked_channel": CANAUX[tentative.operateur],
            "locked_country": "CM",
            "locked_currency": "XAF",
        }
        code, contenu = self._requete("POST", "/payments", corps)
        if code in (200, 201):
            transaction = contenu.get("transaction") or {}
            url = contenu.get("authorization_url") or ""
            if not url:
                raise ErreurIncertaine("Réponse sans authorization_url")
            return ResultatInitiation(
                str(transaction.get("id") or transaction.get("reference") or ""),
                url,
                STATUTS.get(str(transaction.get("status", "pending")), EN_ATTENTE),
            )
        if code == 409:
            # Référence déjà créée lors d'un appel précédent dont la réponse a été perdue.
            statut = self.consulter(tentative)
            return ResultatInitiation(statut.reference_fournisseur, "", statut.statut or EN_ATTENTE)
        raise ErreurDefinitive(f"Notch Pay HTTP {code} : {str(contenu.get('message', ''))[:120]}")

    def consulter(self, tentative):
        reference = urllib.parse.quote(tentative.reference_marchande, safe="")
        code, contenu = self._requete("GET", f"/payments/{reference}")
        if code in (200, 202):
            return self._statut(contenu.get("transaction") or {})
        if code == 404:
            return StatutFournisseur(None)
        if code in (401, 403):
            raise ErreurIncertaine("Clés Notch Pay refusées : statut non vérifiable")
        raise ErreurIncertaine(f"Notch Pay HTTP {code}")

    def annuler(self, tentative):
        reference = urllib.parse.quote(tentative.reference_marchande, safe="")
        code, _contenu = self._requete("DELETE", f"/payments/{reference}")
        return code in (200, 202)

    def verifier_signature(self, corps, entetes):
        recue = entetes.get("X-Notch-Signature", "")
        if not (recue and self.cle_hachage):
            return False
        attendue = hmac.new(self.cle_hachage.encode(), corps, hashlib.sha256).hexdigest()
        return hmac.compare_digest(attendue, recue)

    def lire_notification(self, corps):
        donnees = json.loads(corps)
        objet = donnees.get("data") or {}
        cle = str(donnees.get("id") or "") or "sha256:" + hashlib.sha256(corps).hexdigest()
        return Notification(
            cle, str(donnees.get("type") or ""), str(objet.get("id") or ""), str(objet.get("reference") or "")
        )

    def rembourser(self, tentative, montant, motif):
        if not self.remboursement_api:
            raise NonSupporte("Remboursement par API non validé pour ce contrat.")
        code, contenu = self._requete(
            "POST",
            "/refunds",
            {
                "payment": tentative.reference_fournisseur or tentative.reference_marchande,
                "amount": montant,
                "reason": motif[:120],
            },
            privee=True,
        )
        if code not in (200, 201, 202):
            raise ErreurDefinitive(f"Remboursement refusé (HTTP {code})")
        remboursement = contenu.get("refund") or {}
        return str(remboursement.get("id") or ""), str(remboursement.get("status") or "")
