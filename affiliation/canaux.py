"""LOT 05 (R-53 / B-20) : adaptateur de messages des affiliés. AUCUN canal réel n'est branché.

- « aucun » (défaut, production) : rien n'est envoyé ; le parcours répond quand même de façon uniforme.
- « simule » (local, tests, démonstration isolée) : le message est déposé dans une boîte EN MÉMOIRE du processus,
  jamais en base ni dans les journaux (le journal ne contient qu'un destinataire masqué, sans le secret).
Un canal réel (SMS, e-mail transactionnel) relève du LOT 06, après choix d'un prestataire et avis juridique.
"""

import logging
from collections import deque

from django.conf import settings
from django.utils import timezone

journal = logging.getLogger("nevarys.affiliation")
BOITE_SIMULEE = deque(maxlen=100)


def masquer(destinataire):
    valeur = str(destinataire or "")
    if "@" in valeur:
        local, _a, domaine = valeur.partition("@")
        return f"{local[:1]}***@{domaine}"
    return f"***{valeur[-2:]}" if len(valeur) > 2 else "***"


def envoyer(canal, destinataire, objet, corps):
    """canal ∈ {"email", "sms"}. Retourne vrai si un message (simulé) a été déposé."""
    if settings.NEVARYS_AFFILIE_CANAL != "simule":
        journal.info("message d'affilié non envoyé : aucun canal configuré (%s, %s)", canal, masquer(destinataire))
        return False
    BOITE_SIMULEE.append(
        {"canal": canal, "destinataire": destinataire, "objet": objet, "corps": corps, "le": timezone.now()}
    )
    journal.info("message d'affilié SIMULÉ (%s, %s)", canal, masquer(destinataire))
    return True


def derniers(destinataire, canal=None):
    """Messages simulés d'un destinataire (tests et démonstration locale)."""
    return [m for m in BOITE_SIMULEE if m["destinataire"] == destinataire and (canal is None or m["canal"] == canal)]
