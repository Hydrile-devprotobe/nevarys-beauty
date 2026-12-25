"""Journaux applicatifs : ni jeton, ni courriel, ni adresse en clair ; chaque ligne porte l'identifiant de requête.

`django.request` écrit par exemple « Not Found: /reservation/suivi/<jeton>/ » pour un lien révoqué ou expiré
(ou pour tous les liens si la clé HMAC est mal configurée). Les chemins passés en argument sont masqués avec
les mêmes motifs que le journal d'accès Gunicorn.
"""

import json
import logging
import time
from contextvars import ContextVar
from datetime import UTC, datetime

from django.utils.crypto import salted_hmac

from .journal_gunicorn import masquer

requete_courante = ContextVar("nevarys_requete", default="-")


def empreinte(valeur):
    """Pseudonyme stable d'un identifiant : permet de relier des événements sans écrire la valeur."""
    return salted_hmac("nevarys.journal", str(valeur or "").lower(), algorithm="sha256").hexdigest()[:12]


def client_axes(username, ip_address, user_agent, path_info, request):
    """Description d'un essai de connexion pour django-axes (AXES_CLIENT_STR_CALLABLE)."""
    return f"compte: {empreinte(username)}, origine: {empreinte(ip_address)}, chemin: {masquer(str(path_info))}"


def correler_audit(sender, instance, **kwargs):
    """Un événement d'audit créé pendant une demande porte le même identifiant que ses lignes de journal.

    Branché par signal (`core.apps`) : le socle n'importe aucun domaine et les domaines n'ont rien à fournir."""
    if instance._state.adding and requete_courante.get() != "-":
        instance.details.setdefault("requete", requete_courante.get())


def evenement(type_, gravite="elevee", **details):
    """Événement de sécurité ou de finance : une ligne JSON en UTC, corrélée à la requête, comptée par le
    contrôle d’état de la VM. `details` : compteurs, codes ou pseudonymes (`empreinte`), aucune donnée personnelle."""
    ligne = {
        "ts": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "evenement": type_,
        "gravite": gravite,
        "requete": requete_courante.get(),
        **details,
    }
    logging.getLogger("nevarys.evenement").warning(json.dumps(ligne, ensure_ascii=False))


def compte_verrouille(sender, request=None, username=None, ip_address=None, **kwargs):
    """Signal django-axes : compte d'équipe temporairement verrouillé."""
    evenement("auth.verrouillage", compte=empreinte(username), origine=empreinte(ip_address))


class FormateurUTC(logging.Formatter):
    """Horodatage ISO 8601 en UTC (Django place le processus sur l'heure de Douala)."""

    converter = time.gmtime
    default_time_format = "%Y-%m-%dT%H:%M:%S"
    default_msec_format = "%s.%03dZ"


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
