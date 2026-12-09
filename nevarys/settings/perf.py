"""LOT 05 (R-60) : profil de MESURE de laboratoire proche de la production pour les fichiers statiques
(WhiteNoise, fichiers compressés gzip et empreintes), sur la machine de développement. Jamais utilisé pour servir
des utilisateurs ; données fictives uniquement. La production ajoute Caddy (zstd/gzip) : non mesuré ici."""

from .local import *  # noqa: F403
from .env import env

DEBUG = False
STATIC_ROOT = Path(env("NEVARYS_PERF_STATIC_ROOT", "/tmp/nevarys-perf-static"))  # noqa: F405
STORAGES = {
    **STORAGES,  # noqa: F405
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
