"""Adaptateur de stockage des médias.

Local par défaut (NEVARYS_MEDIA_ROOT, hors des statiques) : originaux et
dérivés restent privés, servis par une vue Django contrôlée. Le lot 4
ajoutera un adaptateur Cloud Storage avec la même interface.
"""

from pathlib import Path

from django.conf import settings
from django.utils.module_loading import import_string


class StockageLocal:
    def __init__(self, racine=None):
        self.racine = Path(racine or settings.NEVARYS_MEDIA_ROOT)

    def _chemin(self, nom):
        chemin = (self.racine / nom).resolve()
        if self.racine.resolve() not in chemin.parents:
            raise ValueError("Chemin de média invalide.")
        return chemin

    def enregistrer(self, nom, contenu: bytes):
        chemin = self._chemin(nom)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        temporaire = chemin.with_suffix(chemin.suffix + ".tmp")
        temporaire.write_bytes(contenu)
        temporaire.replace(chemin)  # écriture atomique

    def lire(self, nom) -> bytes:
        return self._chemin(nom).read_bytes()

    def existe(self, nom):
        return self._chemin(nom).is_file()


def stockage():
    return import_string(settings.NEVARYS_MEDIA_STOCKAGE)()
