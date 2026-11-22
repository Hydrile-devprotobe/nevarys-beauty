"""Vérifications système propres à NÉVARYS (manage.py check)."""

from django.conf import settings
from django.core.checks import Error, Tags, register


@register(Tags.security)
def hotes_distincts(app_configs, **kwargs):
    erreurs = []
    publics = {settings.NEVARYS_BEAUTY_HOST, settings.NEVARYS_WORKSHOP_HOST}
    if len(publics) != 2:
        erreurs.append(Error("BEAUTY et WORKSHOP doivent utiliser deux hôtes différents.", id="nevarys.E001"))
    if publics & set(settings.NEVARYS_PROBE_HOSTS):
        erreurs.append(Error("Un hôte de sonde ne peut pas être un hôte public.", id="nevarys.E002"))
    if settings.SESSION_COOKIE_DOMAIN or settings.CSRF_COOKIE_DOMAIN:
        erreurs.append(Error("Les cookies doivent rester propres à l'hôte (pas de Domain).", id="nevarys.E003"))
    return erreurs
