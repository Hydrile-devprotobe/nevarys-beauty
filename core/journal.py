"""Filtre de journalisation : aucun jeton de suivi en clair dans les journaux applicatifs.

`django.request` écrit par exemple « Not Found: /reservation/suivi/<jeton>/ » pour un lien révoqué ou expiré
(ou pour tous les liens si la clé HMAC est mal configurée). Les chemins passés en argument sont masqués avec
les mêmes motifs que le journal d'accès Gunicorn.
"""

import logging

from .journal_gunicorn import masquer


class FiltreSansSecret(logging.Filter):
    def filter(self, record):
        if isinstance(record.args, tuple) and record.args:
            record.args = tuple(masquer(a) if isinstance(a, str) and a.startswith("/") else a for a in record.args)
        elif isinstance(record.msg, str) and record.msg.startswith("/"):
            record.msg = masquer(record.msg)
        return True
