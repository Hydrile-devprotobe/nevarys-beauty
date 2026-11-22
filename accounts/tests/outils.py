"""Fabriques de comptes et de codes TOTP pour les tests."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.roles import synchroniser_roles

BEAUTY = "beauty.localhost"
WORKSHOP = "workshop.localhost"
MOT_DE_PASSE = "Prune-et-Or-2026!"


def client_workshop(**kwargs):
    return Client(HTTP_HOST=WORKSHOP, **kwargs)


def client_beauty(**kwargs):
    return Client(HTTP_HOST=BEAUTY, **kwargs)


def creer_compte(email="direction@nevarys.test", role=None, mfa=True, staff=True, superuser=False):
    synchroniser_roles()
    User = get_user_model()
    user = User.objects.create_user(
        email=email, password=MOT_DE_PASSE, first_name="Awa", last_name="Ngo", is_staff=staff, is_superuser=superuser
    )
    if role:
        user.groups.add(Group.objects.get(name=role))
    if mfa:
        TOTPDevice.objects.create(user=user, name="test", confirmed=True)
    return user


def code_totp(appareil):
    appareil.refresh_from_db()
    return TOTP(appareil.bin_key, appareil.step, appareil.t0, appareil.digits, appareil.drift).token()


def autoriser_reutilisation(appareil):
    """django-otp refuse un code déjà utilisé dans la même fenêtre de 30 s."""
    appareil.refresh_from_db()
    appareil.last_t = -1
    appareil.throttling_failure_count = 0
    appareil.throttling_failure_timestamp = None
    appareil.save()


def connecter(client, user, avec_mfa=True):
    """Connexion par les vraies vues (mot de passe, puis code TOTP)."""
    reponse = client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
    assert reponse.status_code == 302, reponse.status_code
    if avec_mfa:
        appareil = TOTPDevice.objects.get(user=user, confirmed=True)
        autoriser_reutilisation(appareil)
        reponse = client.post("/comptes/verification/", {"jeton": f"{code_totp(appareil):06d}"})
        assert reponse.status_code == 302, reponse.content[:300]
    return reponse
