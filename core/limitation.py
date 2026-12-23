"""Limitation de débit des opérations publiques sensibles (E02-A A02, corrigé en A02 V02 puis V03).

Quatre familles de contrôles (COR-04, COR-05, COR-10) :
- adresse client (IP ; IPv6 en /64) : quota de tentatives, consommé à chaque requête admise par la frontière de
  confiance des proxys (core.reseau) ;
- jeton Bearer VALIDÉ uniquement : un jeton inconnu, révoqué ou expiré n'ouvre aucun quota d'identité ;
- quotas métier (courriel de contact, session) : RÉSERVÉS dans le même lot que les autres demandes (V03-04). Une
  réservation est validée quand la commande est créée, et libérée si la requête échoue ou ne crée rien (rejeu,
  soumission invalide, transaction annulée). Un dépassement concurrent est impossible : le lot est atomique ;
- un lot de demandes est atomique : un refus n'entraîne aucune écriture (services.consommer_lot).

Politique de panne unique (V03-03) : si le stockage, la configuration ou le budget est indisponible, la requête
reçoit 503 avec Retry-After. Aucun compartiment local, aucune admission « dégradée » : une LRU par processus ne borne
pas le travail accepté. 429 = quota réellement dépassé (Retry-After). 503 = protection indisponible (Retry-After).
Jamais l'un pour l'autre.

Ni seuil, ni mécanisme, ni adresse, ni jeton ne figurent dans les réponses ni dans les journaux.
"""

import hashlib
import logging
import math
from datetime import timedelta

from django.conf import settings
from django.db import DatabaseError
from django.http import HttpResponse, JsonResponse
from django.template.loader import render_to_string

from core.reseau import cle_adresse
from customers import services as comptes

journal = logging.getLogger("nevarys.limitation")

MESSAGE_QUOTA = "Trop de demandes. Réessayez dans {minutes} minute(s)."
MESSAGE_INDISPONIBLE = "Service momentanément indisponible. Réessayez dans quelques instants."
RETRY_INDISPONIBLE_S = 30
GABARIT_WEB = "storefront/limitation.html"
CLE_RESERVATIONS = "_reservations_limite"  # attribut de la requête : réservations métier non encore validées


def pseudonyme(valeur):
    """Empreinte SHA-256 d'un identifiant (session, courriel, identifiant de client) avant le HMAC du limiteur."""
    return hashlib.sha256(str(valeur).encode("utf-8")).hexdigest()


def _jeton_brut(request):
    entete = request.headers.get("Authorization", "")
    if not entete.startswith("Bearer "):
        return ""
    return entete[7:].strip()


def _reponse_quota(request, html, reessai_s):
    minutes = max(1, math.ceil(reessai_s / 60))
    message = MESSAGE_QUOTA.format(minutes=minutes)
    return _reponse(request, 429, html, "rate_limited", message, reessai_s)


def _reponse_indisponible(request, html):
    return _reponse(request, 503, html, "limit_unavailable", MESSAGE_INDISPONIBLE, RETRY_INDISPONIBLE_S)


def _reponse(request, statut, html, erreur, message, reessai_s):
    if html:
        contenu = render_to_string(GABARIT_WEB, {"message": message, "code": statut}, request=request)
        reponse = HttpResponse(contenu, status=statut, content_type="text/html; charset=utf-8")
    else:
        reponse = JsonResponse({"error": erreur, "retryAfter": reessai_s, "message": message}, status=statut)
    reponse["Retry-After"] = str(reessai_s)
    reponse["Cache-Control"] = "no-store"
    return reponse


def verifier(request, operation, *, ip=True, jeton=False, metier=(), html=False):
    """None si la requête est admise ; sinon une réponse 429 (quota dépassé) ou 503 (protection indisponible).

    ip : quota d'adresse (tentatives) ; jeton : quota d'identité du jeton Bearer, seulement s'il est validé ;
    metier : suite de (nom, valeur pseudonymisée, maximum), réservée dans le même lot ; elle reste réservée jusqu'à
    valider() (création effective) ou liberer() (échec, rejeu, annulation).
    html : réponse de page web au lieu de JSON.
    """
    if not settings.NEVARYS_LIMITES_ACTIVES:
        return None
    reglage = settings.NEVARYS_DEBIT[operation]
    fenetre = timedelta(minutes=reglage["fenetre_min"])
    demandes = []
    try:
        if ip:
            adresse = cle_adresse(request)
            if adresse is None:  # proxy attendu, en-tête absent ou invalide : aucune décision fiable
                journal.warning("adresse client indéterminable ; opération=%s", operation)
                return _reponse_indisponible(request, html)
            demandes.append(comptes.Demande(f"{operation}:ip", adresse, reglage["ip"], fenetre))
        if jeton:
            brut = _jeton_brut(request)
            if brut:
                client = comptes.client_par_jeton(brut)  # jeton non validé : aucun quota d'identité
                if client is not None:
                    demandes.append(
                        comptes.Demande(f"{operation}:jeton", pseudonyme(client.pk), reglage["jeton"], fenetre)
                    )
        for nom, valeur, maximum in metier:
            demandes.append(comptes.Demande(f"{operation}:{nom}", valeur, maximum, fenetre))
        if not demandes:
            return None
        decisions = comptes.consommer_lot(demandes)
    except (comptes.LimiteIndisponible, DatabaseError):
        journal.error("compteurs de limitation indisponibles ; opération=%s", operation)
        return _reponse_indisponible(request, html)
    for decision in decisions:
        if not decision.autorise:
            return _reponse_quota(request, html, decision.reessai_s)
    if metier:
        reservations = [decision.reservation for decision in decisions[len(decisions) - len(metier) :]]
        existantes = getattr(request, CLE_RESERVATIONS, [])
        setattr(request, CLE_RESERVATIONS, existantes + [r for r in reservations if r is not None])
    return None


def valider(request):
    """La création a eu lieu : les réservations métier deviennent définitives (elles ne seront plus libérées)."""
    setattr(request, CLE_RESERVATIONS, [])


def liberer(request):
    """Libère les réservations métier non validées (échec, rejeu, exception, transaction annulée). Idempotent."""
    reservations = getattr(request, CLE_RESERVATIONS, [])
    setattr(request, CLE_RESERVATIONS, [])
    for reservation in reservations:
        try:
            comptes.liberer_reservation(reservation)
        except DatabaseError:
            journal.error("réservation métier non libérée ; opération de limitation sans effet sur la commande")
