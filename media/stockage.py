"""Adaptateurs de stockage des médias : deux espaces distincts.

- **privé** : originaux réencodés et tous les dérivés (aperçus WORKSHOP) ;
- **public** : uniquement les dérivés des visuels publiés, sous une clé
  versionnée ``derives/<uuid>/<version>/<largeur>.webp``.

Un original ou un dérivé non publié n'est jamais écrit dans l'espace public.

``StockageLocal`` (défaut) : deux dossiers hors des statiques.
``StockageGCS`` : deux buckets Cloud Storage, API JSON appelée avec le jeton
du compte de service de la VM (serveur de métadonnées) : aucune clé JSON
n'est stockée sur la machine ni dans le dépôt.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from django.conf import settings
from django.utils.module_loading import import_string


class ObjetIntrouvable(FileNotFoundError):
    pass


class StockageLocal:
    def __init__(self, espace="prive"):
        racine = settings.NEVARYS_MEDIA_ROOT if espace == "prive" else settings.NEVARYS_MEDIA_PUBLIC_ROOT
        self.racine = Path(racine)

    def _chemin(self, nom):
        chemin = (self.racine / nom).resolve()
        if self.racine.resolve() not in chemin.parents:
            raise ValueError("Chemin de média invalide.")
        return chemin

    def enregistrer(self, nom, contenu: bytes, type_contenu="application/octet-stream"):
        chemin = self._chemin(nom)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        # Nom temporaire unique : deux écritures simultanées ne se gênent pas.
        temporaire = chemin.with_name(f".{chemin.name}.{uuid.uuid4().hex}.tmp")
        temporaire.write_bytes(contenu)
        temporaire.replace(chemin)  # écriture atomique

    def lire(self, nom) -> bytes:
        try:
            return self._chemin(nom).read_bytes()
        except FileNotFoundError as exc:
            raise ObjetIntrouvable(nom) from exc

    def existe(self, nom):
        return self._chemin(nom).is_file()

    def supprimer(self, nom):
        chemin = self._chemin(nom)
        chemin.unlink(missing_ok=True)
        # Range les dossiers vides (dérivés d'un visuel retiré).
        for parent in chemin.parents:
            if parent == self.racine.resolve() or any(parent.iterdir()):
                break
            parent.rmdir()

    def lister(self, prefixe=""):
        if not self.racine.exists():
            return []
        racine = self.racine.resolve()
        return sorted(
            str(p.relative_to(racine))
            for p in racine.rglob("*")
            if p.is_file() and not p.name.endswith(".tmp") and str(p.relative_to(racine)).startswith(prefixe)
        )


class StockageGCS:
    """Cloud Storage par l'API JSON, identifiants de la VM (ADC via métadonnées).

    Le compte de service de la VM reçoit ``roles/storage.objectAdmin`` sur
    les deux buckets seulement. Les buckets gardent la prévention d'accès
    public : les dérivés publiés sont servis par la route Django dédiée.
    """

    METADONNEES = "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"
    API = "https://storage.googleapis.com"

    def __init__(self, espace="prive"):
        self.bucket = settings.NEVARYS_GCS_BUCKET_PRIVE if espace == "prive" else settings.NEVARYS_GCS_BUCKET_PUBLIC
        if not self.bucket:
            raise ValueError(f"Bucket Cloud Storage {espace} non configuré.")
        self._jeton = None
        self._expire = 0.0

    def _token(self):
        if self._jeton and time.monotonic() < self._expire - 60:
            return self._jeton
        requete = urllib.request.Request(self.METADONNEES, headers={"Metadata-Flavor": "Google"})  # noqa: S310
        with urllib.request.urlopen(requete, timeout=5) as reponse:  # noqa: S310 — hôte fixe interne GCP
            donnees = json.load(reponse)
        self._jeton = donnees["access_token"]
        self._expire = time.monotonic() + int(donnees.get("expires_in", 300))
        return self._jeton

    def _appel(self, methode, url, corps=None, entetes=None):
        requete = urllib.request.Request(  # noqa: S310 — URL construite sur self.API (HTTPS)
            url,
            data=corps,
            method=methode,
            headers={"Authorization": f"Bearer {self._token()}", **(entetes or {})},
        )
        try:
            with urllib.request.urlopen(requete, timeout=settings.NEVARYS_GCS_DELAI_SECONDES) as reponse:  # noqa: S310
                return reponse.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise ObjetIntrouvable(url) from exc
            raise

    def _objet(self, nom):
        return f"{self.API}/storage/v1/b/{self.bucket}/o/{urllib.parse.quote(nom, safe='')}"

    def enregistrer(self, nom, contenu: bytes, type_contenu="application/octet-stream"):
        url = f"{self.API}/upload/storage/v1/b/{self.bucket}/o?" + urllib.parse.urlencode(
            {"uploadType": "media", "name": nom}
        )
        self._appel("POST", url, contenu, {"Content-Type": type_contenu})

    def lire(self, nom) -> bytes:
        return self._appel("GET", self._objet(nom) + "?alt=media")

    def existe(self, nom):
        try:
            self._appel("GET", self._objet(nom) + "?fields=name")
        except ObjetIntrouvable:
            return False
        return True

    def supprimer(self, nom):
        try:
            self._appel("DELETE", self._objet(nom))
        except ObjetIntrouvable:
            pass

    def lister(self, prefixe=""):
        noms, jeton = [], None
        while True:
            params = {"prefix": prefixe, "fields": "items(name),nextPageToken"}
            if jeton:
                params["pageToken"] = jeton
            donnees = json.loads(
                self._appel("GET", f"{self.API}/storage/v1/b/{self.bucket}/o?" + urllib.parse.urlencode(params))
            )
            noms += [o["name"] for o in donnees.get("items", [])]
            jeton = donnees.get("nextPageToken")
            if not jeton:
                return sorted(noms)


def stockage(espace="prive"):
    return import_string(settings.NEVARYS_MEDIA_STOCKAGE)(espace)


def stockage_public():
    return stockage("public")
