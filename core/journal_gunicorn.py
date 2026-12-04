"""Journal d'accès Gunicorn sans secret dans les chemins.

Le lien de suivi invité porte un jeton dans son chemin (/suivi/<jeton>/) et
l'API mobile un identifiant de commande (/api/checkouts/<id>). Ces segments
sont masqués avant écriture ; la chaîne de requête n'est jamais journalisée.
"""

import re

from gunicorn.glogging import Logger

MOTIFS = (
    (re.compile(r"^/suivi/[^/]+"), "/suivi/***"),
    (re.compile(r"^/api/checkouts/[^/]+"), "/api/checkouts/***"),
    (re.compile(r"^/paiement-simule/[^/]+"), "/paiement-simule/***"),
    # Jeton de suivi des demandes de réservation (LOT 02) ; « annuler/ » est une action, pas un jeton.
    (re.compile(r"^/reservation/suivi/(?!annuler/)[^/]+"), "/reservation/suivi/***"),
    # Jeton d'invitation d'un membre de l'équipe WORKSHOP (LOT 03).
    (re.compile(r"^/comptes/invitation/[^/]+"), "/comptes/invitation/***"),
)


def masquer(chemin):
    for motif, remplacement in MOTIFS:
        chemin = motif.sub(remplacement, chemin)
    return chemin


class JournalSansSecret(Logger):
    def atoms(self, resp, req, environ, request_time):
        atomes = super().atoms(resp, req, environ, request_time)
        atomes["U"] = masquer(atomes.get("U", ""))
        return atomes
