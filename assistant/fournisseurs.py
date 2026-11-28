"""Architecture de l'assistant IA (D04) — PRÉPARÉE, AUCUN FOURNISSEUR ACTIF.

Contrat : un fournisseur reçoit une question et un contexte *catalogue uniquement* (jamais de donnée personnelle,
de commande, d'e-mail ni de téléphone) et renvoie un texte. Le fournisseur « aucun » est le seul disponible : il ne
simule jamais une réponse. L'activation d'un vrai fournisseur exige une autorisation distincte du propriétaire,
une clé (jamais dans le dépôt), une revue de confidentialité et la mise à jour de docs/v7/06-INTEGRATIONS-EXTERNES.md.
"""

from dataclasses import dataclass
from typing import Protocol

from django.conf import settings


class AssistantIndisponible(Exception):
    """Aucun fournisseur actif : l'interface affiche un état honnête, jamais une réponse inventée."""


@dataclass(frozen=True)
class Reponse:
    texte: str
    fournisseur: str


class Fournisseur(Protocol):
    nom: str

    def repondre(self, question: str, contexte: list[dict]) -> Reponse: ...


class Aucun:
    nom = "aucun"

    def repondre(self, question, contexte):
        raise AssistantIndisponible


FOURNISSEURS = {"aucun": Aucun}


def fournisseur_actif():
    """Retourne le fournisseur configuré ; toute valeur inconnue ou non autorisée retombe sur « aucun »."""
    nom = getattr(settings, "NEVARYS_ASSISTANT_FOURNISSEUR", "") or "aucun"
    return FOURNISSEURS.get(nom, Aucun)()


def actif():
    return fournisseur_actif().nom != "aucun"
