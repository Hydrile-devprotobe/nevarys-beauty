"""Sélection de l'interface par hôte validé.

L'hôte est validé par Django (ALLOWED_HOSTS) avant toute résolution de route.
Un hôte inconnu lève DisallowedHost : réponse 400 sans route applicative.
Les routes WORKSHOP ne figurent que dans l'URLconf de l'hôte WORKSHOP.
"""

from django.conf import settings
from django.core.exceptions import DisallowedHost
from django.http.request import split_domain_port
from django.urls import set_urlconf

BEAUTY = "beauty"
WORKSHOP = "workshop"
SONDE = "sonde"

URLCONFS = {
    BEAUTY: "nevarys.urls_beauty",
    WORKSHOP: "nevarys.urls_workshop",
    SONDE: "nevarys.urls_sondes",
}


def table_des_hotes():
    table = {host: SONDE for host in settings.NEVARYS_PROBE_HOSTS}
    table[settings.NEVARYS_BEAUTY_HOST] = BEAUTY
    table[settings.NEVARYS_WORKSHOP_HOST] = WORKSHOP
    return table


class HostRoutingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        domaine, _port = split_domain_port(request.get_host())  # lève DisallowedHost
        surface = table_des_hotes().get(domaine.lower())
        if surface is None:
            raise DisallowedHost("Hôte non routé.")
        request.surface = surface
        request.urlconf = URLCONFS[surface]
        # Dès maintenant : les middlewares suivants (garde WORKSHOP) peuvent
        # résoudre des URL. Django réinitialise la valeur en fin de requête.
        set_urlconf(request.urlconf)
        return self.get_response(request)
