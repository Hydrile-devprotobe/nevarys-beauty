"""Aperçus privés du gabarit public (BEAUTY) rendus dans WORKSHOP."""

import re

from django.conf import settings
from django.utils.safestring import mark_safe

_LIEN_INTERNE = re.compile(r'(<a\b[^>]*?\bhref=")(/(?!/)[^"]*)(")')


def liens_vers_beauty(html):
    """Les liens internes du gabarit public pointent vers BEAUTY (nouvel onglet), jamais vers une route
    homonyme de WORKSHOP qui répondrait 404. Images et formulaires de l'aperçu restent inchangés."""
    base = settings.NEVARYS_BEAUTY_URL
    return mark_safe(  # noqa: S308 — HTML rendu par nos gabarits, seules des URL internes sont préfixées
        _LIEN_INTERNE.sub(lambda m: f'{m.group(1)}{base}{m.group(2)}" target="_blank" rel="noopener{m.group(3)}', html)
    )
