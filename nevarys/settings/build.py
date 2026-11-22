"""Construction de l'image : collecte des statiques, sans secret ni base."""

from .base import *  # noqa: F403

NEVARYS_ENV = "build"
SECRET_KEY = "construction-de-l-image-uniquement-" + "x" * 40  # noqa: S105
DATABASES = {"default": {"ENGINE": "django.db.backends.dummy"}}
STORAGES = {
    **STORAGES,  # noqa: F405
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
