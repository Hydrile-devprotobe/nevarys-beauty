"""Espace affilié (BEAUTY uniquement) : rattache l'affilié connecté et lit les liens partagés `?aff=CODE`.

L'affilié n'est jamais un `request.user` : aucune permission, aucun accès à WORKSHOP ni aux comptes clients.
La capture d'un lien n'a lieu que sur l'hôte BEAUTY, en GET, si le réglage public est activé ; le visiteur est
ensuite redirigé vers la même adresse SANS le paramètre (le code n'est pas recopié par un partage de l'adresse vue)."""

import logging
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.http import HttpResponseRedirect
from django.utils import timezone
from django.utils.http import escape_leading_slashes

from . import attribution, comptes
from .models import Affilie, StatutAffilie

journal = logging.getLogger(__name__)


class AffilieMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.affilie = None
        request.affilie_session_expiree = False
        hote = request.get_host().split(":")[0].lower()
        if hote != settings.NEVARYS_BEAUTY_HOST:
            return self.get_response(request)
        reponse = self._capter(request)
        if reponse is not None:
            return reponse
        identifiant = request.session.get(comptes.CLE_SESSION)
        if identifiant:
            affilie = Affilie.objects.filter(pk=identifiant).first()
            maintenant = timezone.now().timestamp()
            derniere = request.session.get(comptes.CLE_ACTIVITE, 0)
            inactif = (
                maintenant - derniere > timedelta(minutes=settings.NEVARYS_AFFILIE_INACTIVITE_MINUTES).total_seconds()
            )
            if (
                affilie is None
                or request.session.get(comptes.CLE_VERSION) != affilie.version_session
                or affilie.statut in (StatutAffilie.REFUSE, StatutAffilie.REVOQUE)
            ):
                comptes.fermer_session(request)
            elif inactif or maintenant - request.session.get(comptes.CLE_DEBUT, maintenant) > (
                settings.NEVARYS_AFFILIE_SESSION_MAX_HEURES * 3600
            ):
                comptes.fermer_session(request)
                request.affilie_session_expiree = True
            else:
                request.affilie = affilie
                if maintenant - derniere > 60:
                    request.session[comptes.CLE_ACTIVITE] = int(maintenant)
        return self.get_response(request)

    def _capter(self, request):
        if request.method != "GET" or "aff" not in request.GET:
            return None
        code = request.GET.get("aff", "")
        # Une sous-ressource (image, script, iframe, prélecture) n'est pas une navigation : aucune capture.
        mode, destination = request.headers.get("Sec-Fetch-Mode"), request.headers.get("Sec-Fetch-Dest")
        navigation = (mode in (None, "navigate")) and (destination in (None, "document"))
        try:
            if navigation:
                attribution.capter(request.session, code)
        except Exception:  # noqa: BLE001 — un lien partagé ne doit jamais produire une erreur serveur
            journal.exception("capture : échec technique isolé")
        reste = [(k, v) for k, v in request.GET.lists() if k != "aff" for v in v]
        # Un chemin « //hote/ » deviendrait une redirection protocole-relative vers un autre site.
        cible = escape_leading_slashes(request.path) + (("?" + urlencode(reste)) if reste else "")
        reponse = HttpResponseRedirect(cible)
        reponse["Referrer-Policy"] = "no-referrer"
        reponse["Cache-Control"] = "no-store"
        return reponse
