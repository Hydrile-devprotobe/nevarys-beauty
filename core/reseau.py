"""Adresse IP du client pour la limitation des tentatives."""

import ipaddress

from django.conf import settings


def _reseaux_approuves():
    reseaux = []
    for valeur in getattr(settings, "NEVARYS_PROXIES_APPROUVES", ()):
        reseaux.append(ipaddress.ip_network(valeur, strict=False))
    return reseaux


def proxy_approuve(adresse):
    """Vrai si l'adresse source appartient à un proxy de confiance (NEVARYS_PROXIES_APPROUVES, réseaux CIDR)."""
    try:
        ip = ipaddress.ip_address(adresse)
    except ValueError:
        return False
    return any(ip in reseau for reseau in _reseaux_approuves())


def adresse_fiable(request):
    """Adresse IP du client retenue pour la limitation de débit (E02-A A02 V02, COR-02), ou None si indéterminable.

    Frontière de confiance : X-Forwarded-For n'est lu QUE si le pair immédiat (REMOTE_ADDR) est un proxy approuvé
    (NEVARYS_PROXIES_APPROUVES, p. ex. l'adresse fixe de Caddy). Un pair non approuvé est lui-même le client :
    son en-tête est ignoré, qu'il soit falsifié ou non. NEVARYS_PROXY_COUNT=N n'est une preuve de confiance qu'avec
    cette liste. Avec un proxy approuvé, la N-ième entrée depuis la fin est retenue ; un en-tête absent ou
    insuffisant donne None (aucun repli sur l'adresse du proxy, partagée par tous les clients).
    """
    distante = request.META.get("REMOTE_ADDR", "")
    compte = getattr(settings, "NEVARYS_PROXY_COUNT", 0)
    if compte <= 0 or not proxy_approuve(distante):
        brute = distante
    else:
        chaine = [x.strip() for x in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if x.strip()]
        if len(chaine) < compte:
            return None
        brute = chaine[-compte]
    try:
        return str(ipaddress.ip_address(brute))
    except ValueError:
        return None


def cle_adresse(request):
    """Identifiant d'adresse pour les compteurs : IPv4 telle quelle ; IPv6 réduite au préfixe /64 (un abonné dispose
    de tout un /64, un compteur par adresse serait contournable). Une IP n'est jamais une identité certaine."""
    adresse = adresse_fiable(request)
    if adresse is None:
        return None
    ip = ipaddress.ip_address(adresse)
    if ip.version == 6 and ip.ipv4_mapped is not None:  # ::ffff:a.b.c.d = la même machine que a.b.c.d
        return str(ip.ipv4_mapped)
    if ip.version == 6:
        return str(ipaddress.ip_network(f"{adresse}/64", strict=False))
    return adresse


INDETERMINEE = "0.0.0.0"  # noqa: S104  # nosec B104 — valeur de compteur partagée, jamais une écoute réseau


def ip_client(request):
    """Identifiant d'adresse des limitations par fonction (E02 V02, R-95) : même frontière de confiance qu'A02.

    Un pair non approuvé est lui-même le client (son X-Forwarded-For est ignoré) ; IPv6 est réduite à son /64.
    Derrière le proxy approuvé sans en-tête exploitable, tous ces cas partagent un même compteur (restrictif) :
    jamais l'adresse du proxy, commune à tous les clients."""
    return cle_adresse(request) or INDETERMINEE


def ip_axes(request):
    """Même règle pour django-axes, dont la colonne attend une adresse simple : le /64 devient son adresse réseau."""
    return ip_client(request).split("/")[0]
