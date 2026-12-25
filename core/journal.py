"""Journaux applicatifs : ni jeton, ni courriel, ni adresse en clair ; chaque ligne porte l'identifiant de requête.

`django.request` écrit par exemple « Not Found: /reservation/suivi/<jeton>/ » pour un lien révoqué ou expiré
(ou pour tous les liens si la clé HMAC est mal configurée). Les chemins passés en argument sont masqués avec
les mêmes motifs que le journal d'accès Gunicorn.
"""

import logging
from contextvars import ContextVar

from django.utils.crypto import salted_hmac

from .journal_gunicorn import masquer

requete_courante = ContextVar("nevarys_requete", default="-")


def empreinte(valeur):
    """Pseudonyme stable d'un identifiant : permet de relier des événements sans écrire la valeur."""
    return salted_hmac("nevarys.journal", str(valeur or "").lower(), algorithm="sha256").hexdigest()[:12]


def client_axes(username, ip_address, user_agent, path_info, request):
    """Description d'un essai de connexion pour django-axes (AXES_CLIENT_STR_CALLABLE)."""
    return f"compte: {empreinte(username)}, origine: {empreinte(ip_address)}, chemin: {masquer(str(path_info))}"


class FiltreSansSecret(logging.Filter):
    def filter(self, record):
        # django.request journalise après les middlewares : l'identifiant est alors lu sur la demande elle-même.
        demande = getattr(record, "request", None)
        record.id_requete = getattr(demande, "id_requete", None) or requete_courante.get()
        if isinstance(record.args, tuple) and record.args:
            record.args = tuple(masquer(a) if isinstance(a, str) and a.startswith("/") else a for a in record.args)
        elif isinstance(record.msg, str) and record.msg.startswith("/"):
            record.msg = masquer(record.msg)
        return True
