"""Contexte des courriels de compte client (rendus au moment de l'envoi)."""

from django.conf import settings
from django.urls import reverse

from .models import Client


def contexte_message(message):
    client = Client.objects.get(pk=message.contexte["client"])
    contexte = {
        "client": client,
        "code": message.contexte.get("code", ""),
        "minutes": message.contexte.get("minutes", settings.NEVARYS_CLIENT_OTP_MINUTES),
        "objet": message.contexte.get("objet", ""),
        "adresse": message.contexte.get("adresse", ""),
        "lien_connexion": settings.NEVARYS_BEAUTY_URL + reverse("compte_connexion", urlconf="nevarys.urls_beauty"),
        "lien_reinitialisation": settings.NEVARYS_BEAUTY_URL
        + reverse("compte_mot_de_passe_oublie", urlconf="nevarys.urls_beauty"),
    }
    return contexte
