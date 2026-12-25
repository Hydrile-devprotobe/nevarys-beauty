"""Tests automatisés : PostgreSQL obligatoire (transactions et verrous)."""

from .base import *  # noqa: F403
from .env import database_from_env, env

NEVARYS_ENV = "test"
DEBUG = False
SECRET_KEY = "test-uniquement-" + "x" * 50  # noqa: S105
DATABASES = {"default": database_from_env("postgres://nevarys:nevarys-local@localhost:5432/nevarys")}
DATABASES["default"]["CONN_MAX_AGE"] = 0
DATABASES["default"]["TEST"] = {"NAME": env("NEVARYS_TEST_DB", "test_nevarys")}

NEVARYS_BEAUTY_HOST = "beauty.localhost"
NEVARYS_WORKSHOP_HOST = "workshop.localhost"
NEVARYS_PROBE_HOSTS = ["localhost", "127.0.0.1"]
ALLOWED_HOSTS = [NEVARYS_BEAUTY_HOST, NEVARYS_WORKSHOP_HOST, *NEVARYS_PROBE_HOSTS]

NEVARYS_PAYOUT_SECRET_SIMULE = "test-payout-" + "z" * 32  # noqa: S105 — secret FICTIF de test
NEVARYS_TESTS_ATOMIQUES = True  # TestCase enveloppe tout dans une transaction : garde « hors transaction » relâchée
NEVARYS_PAIEMENT_RESEAU_INTERDIT = True  # LOT 06 : aucun appel à un prestataire, même en bac à sable distant
NEVARYS_AFFILIE_CANAL = "simule"  # LOT 05 : messages d'affiliés simulés en mémoire
NEVARYS_RESA_CLE_HMAC = "test-resa-" + "y" * 40  # noqa: S105
# E02 V02 : exigence activée et éprouvée par affiliation/tests/test_second_facteur.py (parcours complets).
NEVARYS_AFFILIE_MFA_OBLIGATOIRE = False
NEVARYS_PASSKEY_OBLIGATOIRE = False  # E02-B : exigence activée et éprouvée par accounts/tests/test_passkeys.py
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # vitesse des tests
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
LOGGING["root"]["level"] = "ERROR"  # noqa: F405
LOGGING["loggers"]["django.request"]["level"] = "ERROR"  # noqa: F405
LOGGING["loggers"]["django.security.DisallowedHost"]["level"] = "CRITICAL"  # noqa: F405

import tempfile  # noqa: E402

NEVARYS_MEDIA_ROOT = Path(tempfile.mkdtemp(prefix="nevarys-medias-test-"))  # noqa: F405
NEVARYS_MEDIA_PUBLIC_ROOT = Path(tempfile.mkdtemp(prefix="nevarys-medias-public-test-"))  # noqa: F405

# E02-A A02 V02 : le client de test (127.0.0.1) est traité comme un proxy approuvé.
NEVARYS_PROXIES_APPROUVES = ["127.0.0.1/32", "::1/128"]
