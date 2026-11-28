"""Contexte des e-mails d'abonnement (rendus au moment de l'envoi)."""

from django.conf import settings
from django.urls import reverse

from .models import Abonnement, Echeance


def contexte_message(message):
    abonnement = Abonnement.objects.select_related("formule__box", "client", "zone").get(
        pk=message.contexte["abonnement"]
    )
    contexte = {
        "abonnement": abonnement,
        "client": abonnement.client,
        "box": abonnement.formule.box,
        "formule": abonnement.formule,
        "lien_abonnement": settings.NEVARYS_BEAUTY_URL
        + reverse("compte_abonnement", urlconf="nevarys.urls_beauty", args=[abonnement.pk]),
    }
    if "echeance" in message.contexte:
        contexte["echeance"] = Echeance.objects.get(pk=message.contexte["echeance"])
    return contexte
