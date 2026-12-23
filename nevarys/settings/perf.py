"""LOT 05 (R-60) : profil de MESURE de laboratoire proche de la production pour les fichiers statiques
(WhiteNoise, fichiers compressés gzip et empreintes), sur la machine de développement. Jamais utilisé pour servir
des utilisateurs ; données fictives uniquement. En production, Caddy compresse le HTML : reproduit en gzip (E02-D)."""

import tempfile

from .env import env
from .local import *  # noqa: F403

DEBUG = False
STATIC_ROOT = Path(env("NEVARYS_PERF_STATIC_ROOT", "") or tempfile.mkdtemp(prefix="nevarys-perf-static-"))  # noqa: F405
STORAGES = {
    **STORAGES,  # noqa: F405
    "staticfiles": {"BACKEND": "core.stockage.StatiquesAllegees"},
}
MIDDLEWARE = ["django.middleware.gzip.GZipMiddleware", *MIDDLEWARE]  # noqa: F405 — laboratoire seulement
