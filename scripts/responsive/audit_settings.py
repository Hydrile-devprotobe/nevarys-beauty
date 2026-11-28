"""Réglages d'audit responsive : réglages locaux, DEBUG désactivé (vraies pages d'erreur,
statiques servis par WhiteNoise après collectstatic), pas de connexions persistantes."""

from nevarys.settings.local import *  # noqa: F403

DEBUG = False
DATABASES["default"]["CONN_MAX_AGE"] = 0  # noqa: F405

CSRF_TRUSTED_ORIGINS = [
    "https://beauty.localhost"
]  # recette mobile : page du prestataire simulé servie en HTTPS par le proxy de test
