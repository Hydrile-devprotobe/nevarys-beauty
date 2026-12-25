"""MFA TOTP : enrôlement, codes de secours et réinitialisation contrôlée."""

import base64
import io
from datetime import timedelta

import qrcode
import qrcode.image.svg
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.db import transaction
from django.utils import timezone
from django_otp import devices_for_user
from django_otp.plugins.otp_static.models import StaticDevice, StaticToken
from django_otp.plugins.otp_totp.models import TOTPDevice

from operations.models import AuditEvent, journaliser

NOM_TOTP = "Application d'authentification"
NOM_SECOURS = "Codes de secours"


def totp_confirme(user):
    return TOTPDevice.objects.filter(user=user, confirmed=True).first()


def a_mfa_actif(user):
    return TOTPDevice.objects.filter(user=user, confirmed=True).exists()


def verifier_totp(appareil, jeton):
    """Vérifie un code sur la ligne verrouillée : des requêtes simultanées ne contournent ni la temporisation de
    django-otp ni le refus d'un code déjà utilisé. Retourne (accepté, secondes à attendre si temporisé, sinon 0)."""
    with transaction.atomic():
        courant = TOTPDevice.objects.select_for_update().filter(pk=appareil.pk).first()
        if courant is None:
            return False, 0
        autorise, info = courant.verify_is_allowed()
        if not autorise:
            jusqu_a = (info or {}).get("locked_until")
            return False, max(1, int((jusqu_a - timezone.now()).total_seconds())) if jusqu_a else 1
        accepte = courant.verify_token(jeton)
    appareil.refresh_from_db()
    return accepte, 0


def totp_en_attente(user):
    """Appareil non confirmé, créé au premier affichage de l'enrôlement."""
    appareil = TOTPDevice.objects.filter(user=user, confirmed=False).first()
    if appareil is None:
        appareil = TOTPDevice.objects.create(user=user, name=NOM_TOTP, confirmed=False)
    return appareil


def codes_restants(user):
    appareil = StaticDevice.objects.filter(user=user, confirmed=True).first()
    return appareil.token_set.count() if appareil else 0


@transaction.atomic
def creer_codes_secours(user):
    # Le compte est verrouillé : deux créations simultanées ne laissent jamais deux appareils de secours.
    get_user_model().objects.select_for_update(no_key=True).get(pk=user.pk)
    appareil, _ = StaticDevice.objects.get_or_create(user=user, name=NOM_SECOURS, defaults={"confirmed": True})
    appareil.confirmed = True
    appareil.save()
    appareil.token_set.all().delete()
    codes = [StaticToken.random_token() for _ in range(settings.NEVARYS_MFA_CODES_SECOURS)]
    StaticToken.objects.bulk_create(StaticToken(device=appareil, token=c) for c in codes)
    return codes


@transaction.atomic
def confirmer_enrolement(user, appareil):
    appareil.confirmed = True
    appareil.save(update_fields=["confirmed"])
    TOTPDevice.objects.filter(user=user, confirmed=False).delete()
    user.mfa_enrolement_jusqu_a = None
    user.save(update_fields=["mfa_enrolement_jusqu_a"])
    codes = creer_codes_secours(user)
    journaliser(AuditEvent.Action.MFA_ACTIVE, acteur=user, cible=user)
    return codes


def ouvrir_fenetre_enrolement(user, heures=None):
    heures = heures or settings.NEVARYS_MFA_FENETRE_ENROLEMENT_HEURES
    user.mfa_enrolement_jusqu_a = timezone.now() + timedelta(hours=heures)
    user.save(update_fields=["mfa_enrolement_jusqu_a"])


def supprimer_sessions(user):
    """Ferme toutes les sessions ouvertes du compte."""
    for session in Session.objects.filter(expire_date__gt=timezone.now()).iterator():
        if session.get_decoded().get("_auth_user_id") == str(user.pk):
            session.delete()


@transaction.atomic
def reinitialiser_mfa(user, acteur=None, acteur_libelle="", motif="", ouvrir=True):
    """Récupération contrôlée : appareils supprimés, sessions fermées,
    nouvelle fenêtre d'enrôlement, événement tracé."""
    for appareil in devices_for_user(user, confirmed=None):
        appareil.delete()
    if ouvrir:
        ouvrir_fenetre_enrolement(user)
    else:
        user.mfa_enrolement_jusqu_a = None
        user.save(update_fields=["mfa_enrolement_jusqu_a"])
    supprimer_sessions(user)
    journaliser(
        AuditEvent.Action.MFA_REINITIALISE, acteur=acteur, acteur_libelle=acteur_libelle, cible=user, motif=motif[:200]
    )


def qr_code_data_uri(url):
    image = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2)
    tampon = io.BytesIO()
    image.save(tampon)
    return "data:image/svg+xml;base64," + base64.b64encode(tampon.getvalue()).decode("ascii")


def secret_lisible(appareil):
    secret = base64.b32encode(appareil.bin_key).decode("ascii").rstrip("=")
    return " ".join(secret[i : i + 4] for i in range(0, len(secret), 4))
