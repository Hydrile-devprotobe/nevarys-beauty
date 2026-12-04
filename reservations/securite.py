"""Primitives de sécurité des demandes : HMAC à clé dédiée, jetons de suivi, secret d'appareil.

Aucune de ces fonctions n'utilise SECRET_KEY (R-38 : le patron historique du suivi de commande n'est pas
recopié). Comparaison à temps constant, aucune donnée personnelle dans les jetons.
"""

import hashlib
import hmac
import ipaddress
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

OCTETS_JETON = 32  # 256 bits issus du CSPRNG du système (module secrets)
COOKIE_APPAREIL = "nx_resa_appareil"


def _cle():
    cle = settings.NEVARYS_RESA_CLE_HMAC
    if not cle or len(cle) < 32:
        raise ImproperlyConfigured("NEVARYS_RESA_CLE_HMAC absente ou trop courte : réservations désactivées.")
    return cle


def configuration_complete():
    try:
        _cle()
    except ImproperlyConfigured:
        return False
    return True


def _hmac(cle, domaine, valeur):
    return hmac.new(cle.encode(), f"{domaine}:{valeur}".encode(), hashlib.sha256).hexdigest()


def empreinte(domaine, valeur):
    """Empreinte HMAC-SHA256 avec séparation de domaine (« tel », « jeton », « reseau », « appareil »)."""
    return _hmac(_cle(), domaine, valeur)


def empreintes_acceptees(domaine, valeur):
    """Empreintes avec la clé courante puis les anciennes clés (rotation sans couper les liens émis).
    Une ancienne clé trop courte est ignorée (même exigence que la clé courante)."""
    cles = [_cle(), *[c for c in settings.NEVARYS_RESA_CLES_ANCIENNES if c and len(c) >= 32]]
    return [_hmac(c, domaine, valeur) for c in cles]


def reseau_de(adresse):
    """Clé de limitation par réseau : adresse IPv4 telle quelle, IPv6 regroupée par /64 (une machine IPv6
    dispose en général d'un /64 entier et peut faire tourner ses adresses)."""
    try:
        ip = ipaddress.ip_address(adresse)
    except ValueError:
        return ""
    if ip.version == 6:
        if ip.ipv4_mapped is not None:
            return str(ip.ipv4_mapped)
        return str(ipaddress.ip_network(f"{ip}/64", strict=False))
    return str(ip)


def nouveau_jeton():
    return secrets.token_urlsafe(OCTETS_JETON)


def nouveau_secret_appareil():
    return secrets.token_urlsafe(24)


def jeton_bien_forme(jeton):
    return isinstance(jeton, str) and 20 <= len(jeton) <= 64 and all(c.isalnum() or c in "-_" for c in jeton)


def expiration_jeton(demande):
    return demande.plafond_absolu_le + timedelta(days=settings.NEVARYS_RESA_JETON_JOURS)


def egal(a, b):
    return hmac.compare_digest(a or "", b or "")


def maintenant():
    return timezone.now()
