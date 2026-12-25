"""Passkeys WebAuthn de WORKSHOP (E02-B) : enrôlement, vérification, politique d'exigence, révocation.

La cryptographie et le protocole sont ceux de `fido2` (Yubico) ; ce module n'ajoute que la politique : origine exacte,
défi à usage unique et à durée courte, vérification de l'utilisateur obligatoire, compteur croissant, journal d'audit.
Aucune clé privée ne parvient au serveur ; ni défi, ni réponse, ni identifiant brut ne sont journalisés."""

import hashlib
import json
import logging
import time

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.backends.base import UpdateError
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from django_otp.plugins.otp_static.models import StaticDevice
from fido2.server import Fido2Server, reject_cross_origin
from fido2.webauthn import (
    AttestationConveyancePreference,
    AttestedCredentialData,
    AuthenticationResponse,
    PublicKeyCredentialRpEntity,
    PublicKeyCredentialUserEntity,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from operations.models import AuditEvent, journaliser

from .models import CredentialPasskey
from .roles import DIRECTION, FINANCE, roles_de

ROLES_PASSKEY = frozenset({DIRECTION, FINANCE})
CLE_CEREMONIE = "nevarys_webauthn"
CLE_PREUVE = "nevarys_preuve_le"
DUREE_CEREMONIE = 300  # secondes
DUREE_PREUVE = 600  # ajout ou révocation : second facteur présenté il y a moins de 10 minutes
MAX_PAR_COMPTE = 10
TAILLE_REPONSE_MAX = 20_000
journal = logging.getLogger("nevarys.passkeys")


class PasskeyRefusee(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


# --- Politique ------------------------------------------------------------------------------------------


def exigence_active():
    return settings.NEVARYS_MFA_OBLIGATOIRE and settings.NEVARYS_PASSKEY_OBLIGATOIRE


def exigee(user):
    """Direction, Finance et superutilisateur : une passkey est obligatoire."""
    return bool(exigence_active() and (user.is_superuser or roles_de(user) & ROLES_PASSKEY))


def de(user):
    return CredentialPasskey.objects.filter(user=user, confirmed=True)


def recuperation_a_deux(user):
    """Deux personnes pour rétablir l'accès : rôle soumis à l'exigence, ou compte ayant DÉJÀ eu une passkey.

    L'historique vient du journal (ajout seul) : retirer un rôle ou révoquer le compte ne permet pas d'agir seul."""
    return exigee(user) or bool(
        exigence_active()
        and AuditEvent.objects.filter(
            action=AuditEvent.Action.MFA_ACTIVE,
            cible_type=user._meta.label,
            cible_id=str(user.pk),
            details__moyen="passkey",
        ).exists()
    )


def etape_requise(user):
    """Étape encore due par un compte déjà vérifié : None, « comptes:passkeys » ou « comptes:verification ».

    Un code TOTP seul n'ouvre jamais WORKSHOP à un rôle soumis à l'exigence. Un code de secours (passkey perdue) ne
    donne accès qu'à l'enrôlement d'une nouvelle passkey."""
    appareil = getattr(user, "otp_device", None)
    if isinstance(appareil, CredentialPasskey) or not exigee(user):
        return None
    if isinstance(appareil, StaticDevice) or not de(user).exists():
        return "comptes:passkeys"
    return "comptes:verification"


def marquer_preuve(request):
    request.session[CLE_PREUVE] = int(time.time())


def preuve_recente(request):
    return 0 <= time.time() - request.session.get(CLE_PREUVE, 0) <= DUREE_PREUVE


# --- Protocole ------------------------------------------------------------------------------------------


def _serveur(request):
    origine = f"{request.scheme}://{request.get_host()}"  # hôte déjà validé (ALLOWED_HOSTS, surface WORKSHOP)
    return Fido2Server(
        PublicKeyCredentialRpEntity(id=settings.NEVARYS_WORKSHOP_HOST, name="NÉVARYS WORKSHOP"),
        attestation=AttestationConveyancePreference.NONE,
        verify_origin=lambda recue: recue == origine,
        verify_top_origin=reject_cross_origin,
        timeout=DUREE_CEREMONIE * 1000,
    )


def _ouvrir(request, operation, options, etat):
    request.session[CLE_CEREMONIE] = {
        "operation": operation,
        "compte": request.user.pk,
        "le": int(time.time()),
        "etat": {**etat, "user_verification": str(UserVerificationRequirement.REQUIRED.value)},
    }
    return json.dumps(dict(options)["publicKey"])


def _consommer_ceremonie(request):
    """Une seule requête obtient la cérémonie, même si deux arrivent ensemble avec la même session.

    Chacune a déjà sa copie en mémoire : sous un verrou propre à la session, c'est la copie ENREGISTRÉE qui fait foi."""
    ceremonie = request.session.pop(CLE_CEREMONIE, None)
    cle = request.session.session_key
    if ceremonie is None or cle is None:
        return None
    with transaction.atomic():
        with connection.cursor() as curseur:
            curseur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [f"nevarys:webauthn:{cle}"])
        if CLE_CEREMONIE not in type(request.session)(cle).load():
            return None  # déjà prise par une autre requête, ou session fermée
        try:
            request.session.save()
        except UpdateError:  # fermée entre la relecture et l'écriture
            return None
    return ceremonie


def _reprendre(request, operation):
    """Défi à usage unique : retiré de la session et enregistré AVANT tout contrôle de la réponse."""
    ceremonie = _consommer_ceremonie(request)
    if (
        not ceremonie
        or ceremonie["operation"] != operation
        or ceremonie["compte"] != request.user.pk
        or not 0 <= time.time() - ceremonie["le"] <= DUREE_CEREMONIE
    ):
        raise PasskeyRefusee("defi", _("Demande expirée ou déjà utilisée. Réessayez."))
    return ceremonie["etat"]


def _lire(reponse):
    if not reponse or len(reponse) > TAILLE_REPONSE_MAX:
        raise PasskeyRefusee("reponse", _("Réponse de passkey illisible. Réessayez."))
    try:
        donnees = json.loads(reponse)
    except (ValueError, RecursionError):
        donnees = None
    if not isinstance(donnees, dict):
        raise PasskeyRefusee("reponse", _("Réponse de passkey illisible. Réessayez."))
    return donnees


def _donnees(passkeys):
    return [AttestedCredentialData(bytes(p.donnees)) for p in passkeys]


def preparer_enrolement(request):
    user = request.user
    options, etat = _serveur(request).register_begin(
        PublicKeyCredentialUserEntity(
            # Identifiant opaque : ni e-mail ni numéro de compte en clair dans l'authentificateur.
            id=hashlib.sha256(f"nevarys-workshop:{user.pk}".encode()).digest(),
            name=user.email,
            display_name=user.get_full_name() or user.email,
        ),
        credentials=_donnees(de(user)),
        resident_key_requirement=ResidentKeyRequirement.PREFERRED,
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    return _ouvrir(request, "enrolement", options, etat)


def preparer_verification(request):
    options, etat = _serveur(request).authenticate_begin(
        _donnees(de(request.user)), user_verification=UserVerificationRequirement.REQUIRED
    )
    return _ouvrir(request, "verification", options, etat)


def enroler(request, reponse, nom=""):
    user = request.user
    etat = _reprendre(request, "enrolement")
    donnees = _lire(reponse)
    try:
        auth = _serveur(request).register_complete(etat, donnees)
    except Exception as exc:  # toute réponse que la bibliothèque n'admet pas est refusée (fermé par défaut)
        journal.warning("enrôlement de passkey refusé (%s)", type(exc).__name__)
        raise PasskeyRefusee("invalide", _("Cette passkey n'a pas pu être vérifiée. Réessayez.")) from exc
    nom = " ".join((nom or "").split())[:64] or _("Passkey")
    try:
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=user.pk)  # sérialise plafond et enrôlements simultanés
            if de(user).count() >= MAX_PAR_COMPTE:
                raise PasskeyRefusee("plafond", _("Nombre maximal de passkeys atteint : révoquez-en une."))
            passkey = CredentialPasskey.objects.create(
                user=user,
                name=nom,
                confirmed=True,
                empreinte=hashlib.sha256(auth.credential_data.credential_id).hexdigest(),
                donnees=bytes(auth.credential_data),
                compteur=auth.counter,
                synchronisable=bool(auth.flags & auth.FLAG.BE),
            )
            journaliser(AuditEvent.Action.MFA_ACTIVE, acteur=user, cible=user, moyen="passkey", passkey=passkey.pk)
    except IntegrityError as exc:
        raise PasskeyRefusee("doublon", _("Cette passkey est déjà enregistrée.")) from exc
    return passkey


def verifier(request, reponse):
    """Vérifie la signature et rend la passkey utilisée. Un compteur qui recule (clé copiée) est refusé et tracé."""
    user = request.user
    etat = _reprendre(request, "verification")
    donnees = _lire(reponse)
    connues = list(de(user))
    try:
        utilisee = _serveur(request).authenticate_complete(etat, _donnees(connues), donnees)
        compteur = AuthenticationResponse.from_dict(donnees).response.authenticator_data.counter
    except Exception as exc:  # fermé par défaut
        journal.warning("vérification de passkey refusée (%s)", type(exc).__name__)
        raise PasskeyRefusee("invalide", _("Passkey non reconnue. Réessayez.")) from exc
    empreinte = hashlib.sha256(utilisee.credential_id).hexdigest()
    with transaction.atomic():
        passkey = CredentialPasskey.objects.select_for_update().filter(user=user, empreinte=empreinte).first()
        if passkey is None:  # révoquée entre-temps
            raise PasskeyRefusee("invalide", _("Passkey non reconnue. Réessayez."))
        suspecte = bool(compteur or passkey.compteur) and compteur <= passkey.compteur
        if not suspecte:
            passkey.compteur, passkey.dernier_usage_le = compteur, timezone.now()
            passkey.save(update_fields=["compteur", "dernier_usage_le"])
    if suspecte:
        journaliser(
            AuditEvent.Action.EQUIPE, acteur=user, cible=user, operation="passkey_compteur_suspect", passkey=passkey.pk
        )
        raise PasskeyRefusee(
            "compteur", _("Cette passkey semble avoir été copiée : elle est refusée. Prévenez la Direction.")
        )
    return passkey


def revoquer(user, passkey_id):
    """Supprime une passkey : toute session ouverte avec elle cesse aussitôt d'être vérifiée."""
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=user.pk)
        passkey = de(user).filter(pk=passkey_id).first()
        if passkey is None:
            raise PasskeyRefusee("inconnue", _("Passkey introuvable."))
        if exigee(user) and de(user).count() == 1:
            raise PasskeyRefusee(
                "derniere", _("Votre rôle exige une passkey : enregistrez-en une autre avant de révoquer celle-ci.")
            )
        journaliser(AuditEvent.Action.EQUIPE, acteur=user, cible=user, operation="passkey_revoquee", passkey=passkey.pk)
        passkey.delete()
