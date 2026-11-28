"""Rattache le client connecté à la requête (BEAUTY uniquement) et applique l'inactivité et l'invalidation."""

from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from . import services
from .models import Client


class ClientMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.client = None
        request.client_session_expiree = False
        identifiant = request.session.get(services.CLE_SESSION)
        if identifiant:
            client = Client.objects.filter(pk=identifiant, supprime_le__isnull=True).first()
            maintenant = timezone.now()
            derniere = request.session.get(services.CLE_ACTIVITE, 0)
            inactif = (
                maintenant.timestamp() - derniere
                > timedelta(minutes=settings.NEVARYS_CLIENT_INACTIVITE_MINUTES).total_seconds()
            )
            if client is None or request.session.get(services.CLE_VERSION) != client.version_session:
                services.fermer_session(request)
            elif inactif:
                services.fermer_session(request)
                request.client_session_expiree = True
                request.session["client_session_expiree"] = True
            else:
                request.client = client
                if maintenant.timestamp() - derniere > 60:  # écrit au plus une fois par minute
                    request.session[services.CLE_ACTIVITE] = int(maintenant.timestamp())
        return self.get_response(request)
