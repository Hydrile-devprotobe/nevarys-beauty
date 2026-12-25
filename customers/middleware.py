"""Rattache le client connecté à la requête (BEAUTY uniquement) et applique l'inactivité et l'invalidation."""

from datetime import timedelta

from django.conf import settings
from django.shortcuts import render
from django.utils import timezone

from . import limitation, services
from .models import Client


class LimiteIndisponibleMiddleware:
    """Un compteur d'essais indisponible (stockage en panne, budget atteint, configuration incompatible) donne 503 avec
    Retry-After sur toute route, jamais une erreur 500 ; comptés avant l’action, les essais refusés ne font rien."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if not isinstance(exception, services.LimiteIndisponible):
            return None
        limitation.journal.error("compteurs de limitation indisponibles ; requête refusée sans effet")
        if getattr(request, "surface", None) == "workshop":  # page de l'équipe, jamais un gabarit de la boutique
            reponse = render(request, "comptes/indisponible.html", status=503)
            reponse["Retry-After"] = str(limitation.RETRY_INDISPONIBLE_S)
            return reponse
        return limitation.reponse_indisponible(request, html=not request.path.startswith("/api/"))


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
