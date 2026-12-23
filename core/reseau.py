"""Adresse IP du client pour la limitation des tentatives."""

import ipaddress

from django.conf import settings


def adresse_fiable(request):
    """Adresse IP du client retenue pour la limitation de débit (E02-A A02), ou None si elle est indéterminable.

    Topologie : client -> Caddy (seul point publié, réseau « bordure ») -> web. Avec NEVARYS_PROXY_COUNT=N>0,
    seule la N-ième entrée depuis la fin de X-Forwarded-For est retenue (écrite par le proxy de confiance) ; les
    entrées antérieures, fournies par le client, sont ignorées. Aucun repli silencieux sur REMOTE_ADDR quand un
    proxy est attendu : REMOTE_ADDR serait l'IP de Caddy, partagée par tous les clients.
    """
    compte = getattr(settings, "NEVARYS_PROXY_COUNT", 0)
    if compte <= 0:
        brute = request.META.get("REMOTE_ADDR", "")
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


def ip_client(request):
    """REMOTE_ADDR, ou l'adresse ajoutée par le proxy de confiance (Caddy).

    Avec NEVARYS_PROXY_COUNT=1, on retient la dernière entrée de
    X-Forwarded-For, celle écrite par Caddy ; les entrées précédentes,
    fournies par le client, sont ignorées.
    """
    compte = getattr(settings, "NEVARYS_PROXY_COUNT", 0)
    adresse = request.META.get("REMOTE_ADDR", "")
    if compte > 0:
        chaine = [x.strip() for x in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if x.strip()]
        if len(chaine) >= compte:
            adresse = chaine[-compte]
    try:
        return str(ipaddress.ip_address(adresse))
    except ValueError:
        return "0.0.0.0"  # noqa: S104  # nosec B104
