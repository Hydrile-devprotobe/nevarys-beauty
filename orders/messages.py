"""Contexte des courriels transactionnels (rendus au moment de l'envoi)."""

from django.conf import settings
from django.urls import reverse

from .models import Commande, DemandeSAV
from .services import jeton_de


def lien_suivi(commande):
    return settings.NEVARYS_BEAUTY_URL + reverse("suivi", urlconf="nevarys.urls_beauty", args=[jeton_de(commande)])


def contexte_message(message):
    commande = Commande.objects.prefetch_related("lignes").get(pk=message.contexte["commande"])
    contexte = {"commande": commande, "lignes": list(commande.lignes.all()), "lien_suivi": lien_suivi(commande)}
    if "sav" in message.contexte:
        contexte["demande"] = DemandeSAV.objects.get(pk=message.contexte["sav"])
    return contexte
