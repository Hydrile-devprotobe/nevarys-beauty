"""Développement local : beauty.localhost et workshop.localhost."""

from .base import *  # noqa: F403
from .env import ajouter_alias_proprietaire, database_from_env, env, env_int, env_list

NEVARYS_ENV = "local"
DEBUG = True
NEVARYS_CATALOGUE_COMPOSANTS = True  # E02-D : page interne, données fictives
NEVARYS_THEMES_ETUDE = True  # E02-E : variante d'étude, choisie depuis le bandeau d'environnement
NEVARYS_THEMES_CIBLE = env_list("NEVARYS_THEMES_CIBLE")  # activation par plateforme ; vide : Imperial Nocturne
# Clé locale uniquement : production refuse toute clé « django-insecure ».
SECRET_KEY = env("DJANGO_SECRET_KEY", "django-insecure-locale-nevarys-ne-pas-utiliser-ailleurs-0123456789")
NEVARYS_PAIEMENT_RESEAU_INTERDIT = True  # LOT 06 : aucun appel à un prestataire, même en bac à sable distant
NEVARYS_AFFILIE_CANAL = "simule"  # LOT 05 : messages d'affiliés simulés en mémoire
NEVARYS_COMMISSIONS_AFFILIES_SIMULATION = True  # LOT 05 : bandeau « simulation » obligatoire
NEVARYS_RESA_CLE_HMAC = env("NEVARYS_RESA_CLE_HMAC", "locale-resa-ne-pas-utiliser-ailleurs-0123456789abcdef")  # noqa: S105

_URL = "postgres://nevarys:nevarys-local@localhost:5432/nevarys"
DATABASES = ajouter_alias_proprietaire({"default": database_from_env(_URL)})

# Mail local : Mailpit si EMAIL_HOST est défini (Compose), sinon console.
if env("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = env("EMAIL_HOST")
    EMAIL_PORT = env_int("EMAIL_PORT", 1025)
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
