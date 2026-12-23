"""Limitation de débit des opérations publiques sensibles (E02-A A02).

Politique par opération (settings.NEVARYS_DEBIT) :
- « ouvert » : lecture ou calcul sans écriture (devis, box_valider). Si le stockage des compteurs est indisponible,
  la requête passe, avec journal (aucun effet financier ni de stock).
- « ferme » : création de commande (creer, commande). Si le stockage est indisponible ou si l'adresse client est
  indéterminable, la requête est refusée (503). Jamais d'acceptation silencieuse.

429 = dépassement de quota (Retry-After). 503 = indisponibilité technique (Retry-After). Ni le seuil, ni le
mécanisme, ni une adresse, ni un jeton ne figurent dans les réponses ni dans les journaux.
"""

import hashlib
import logging
import math
from datetime import timedelta

from django.conf import settings
from django.http import HttpResponse, JsonResponse

from core.reseau import cle_adresse
from customers import services as comptes

journal = logging.getLogger("nevarys.limitation")

ADRESSE_INCONNUE = "inconnue"  # compteur partagé et borné, utilisé seulement en politique « ouvert »


def pseudonyme(valeur):
    """Empreinte SHA-256 d'un identifiant (jeton, session, courriel) avant pseudonymisation HMAC par le limiteur."""
    return hashlib.sha256(str(valeur).encode("utf-8")).hexdigest()


def identites_jeton(request, operation):
    """Identité portée par un jeton Bearer, s'il est présent (jamais le jeton brut)."""
    entete = request.headers.get("Authorization", "")
    if not entete.startswith("Bearer "):
        return []
    jeton = entete[7:].strip()
    if not jeton:
        return []
    return [("jeton", pseudonyme(jeton), settings.NEVARYS_DEBIT[operation]["jeton"])]


def _reponse_json(statut, erreur, message, reessai):
    reponse = JsonResponse({"error": erreur, "retryAfter": reessai, "message": message}, status=statut)
    reponse["Retry-After"] = str(reessai)
    return reponse


def _reponse_texte(statut, message, reessai):
    reponse = HttpResponse(message, status=statut, content_type="text/plain; charset=utf-8")
    reponse["Retry-After"] = str(reessai)
    return reponse


def _refus(statut, reessai, html, erreur, message):
    if html:
        return _reponse_texte(statut, message, reessai)
    return _reponse_json(statut, erreur, message, reessai)


def verifier(request, operation, *, identites=(), ip=True, html=False):
    """Retourne None si la requête est admise, sinon une réponse 429 ou 503.

    identites : suite de (nom, valeur pseudonymisée, maximum), en plus de l'adresse client si ip=True.
    html : réponse texte (pages web) au lieu de JSON (API).
    """
    if not settings.NEVARYS_LIMITES_ACTIVES:
        return None
    reglage = settings.NEVARYS_DEBIT[operation]
    politique = reglage["politique"]
    fenetre = timedelta(minutes=reglage["fenetre_min"])
    portees = []
    if ip:
        adresse = cle_adresse(request)
        if adresse is None:  # proxy attendu, adresse absente ou invalide
            journal.warning("adresse client indéterminable ; opération=%s politique=%s", operation, politique)
            if politique == "ferme":
                return _refus(503, 30, html, "limit_unavailable", "Service momentanément indisponible. Réessayez.")
            adresse = ADRESSE_INCONNUE
        portees.append(("ip", adresse, reglage["ip"]))
    portees.extend(identites)
    try:
        for nom, valeur, maximum in portees:
            decision = comptes.consommer(f"{operation}:{nom}", valeur, maximum, fenetre)
            if not decision.autorise:
                minutes = max(1, math.ceil(decision.reessai_s / 60))
                return _refus(
                    429,
                    decision.reessai_s,
                    html,
                    "rate_limited",
                    f"Trop de demandes. Réessayez dans {minutes} minute(s).",
                )
    except comptes.LimiteIndisponible:
        journal.error("compteurs de limitation indisponibles ; opération=%s politique=%s", operation, politique)
        if politique == "ferme":
            return _refus(503, 30, html, "limit_unavailable", "Service momentanément indisponible. Réessayez.")
        return None
    return None
