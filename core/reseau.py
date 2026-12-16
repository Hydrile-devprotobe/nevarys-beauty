"""Adresse IP du client pour la limitation des tentatives."""

import ipaddress

from django.conf import settings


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
        return "0.0.0.0"  # noqa: S104  # nosec B104 — valeur neutre, jamais utilisée pour écouter
