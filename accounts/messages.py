"""Contexte des messages d'équipe (LOT 03). Le lien n'est reconstruit qu'au rendu, à partir du code éphémère."""

from django.conf import settings
from django.urls import reverse

from .models import Invitation


def contexte_message(message):
    invitation = Invitation.objects.select_related("cree_par").get(pk=message.contexte["invitation"])
    chemin = reverse("comptes:invitation", args=[message.contexte.get("code", "")], urlconf="nevarys.urls_workshop")
    return {
        "invitation": invitation,
        "roles": invitation.roles,
        "lien": settings.NEVARYS_WORKSHOP_URL + chemin,
        "invite_par": invitation.cree_par.get_full_name() or "NÉVARYS",
    }
