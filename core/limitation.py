"""Limitation de débit des opérations publiques sensibles (E02-A A02, corrigé en A02 V02).

Quatre familles de contrôles (COR-04, COR-05, COR-10) :
- adresse client (IP ; IPv6 en /64) : quota de tentatives, consommé à chaque requête admise par la frontière de
  confiance des proxys (core.reseau) ;
- jeton Bearer VALIDÉ uniquement : un jeton inconnu, révoqué ou expiré n'ouvre aucun quota d'identité ;
- quotas métier (courriel de contact, session) : vérifiés AVANT la décision, consommés SEULEMENT après acceptation
  effective (une soumission invalide ne consomme pas le quota métier) ;
- un lot de demandes est atomique : un refus n'entraîne aucune consommation (services.consommer_lot).

Politique de panne (COR-06, COR-07) :
- « ouvert » (devis, box_valider, sans effet financier ni de stock) : si le stockage est indisponible, un compartiment
  local au processus, borné en taille, applique le même plafond ; sans stockage ni compartiment, la requête passe
  avec journal. Borne effective : plafond × nombre de processus (documentée, R-100).
- « fermé » (creer, commande) : 503 sans effet.
- 429 = quota réellement dépassé (Retry-After). 503 = protection indisponible (Retry-After). Jamais l'un pour l'autre.

Ni seuil, ni mécanisme, ni adresse, ni jeton ne figurent dans les réponses ni dans les journaux.
"""

import hashlib
import logging
import math
import threading
from collections import OrderedDict
from datetime import timedelta

from django.conf import settings
from django.db import DatabaseError
from django.http import HttpResponse, JsonResponse
from django.template.loader import render_to_string
from django.utils import timezone

from core.reseau import cle_adresse
from customers import services as comptes

journal = logging.getLogger("nevarys.limitation")

ADRESSE_INCONNUE = "inconnue"  # compartiment partagé et borné, utilisé seulement en politique « ouvert »
MESSAGE_QUOTA = "Trop de demandes. Réessayez dans {minutes} minute(s)."
MESSAGE_INDISPONIBLE = "Service momentanément indisponible. Réessayez dans quelques instants."
RETRY_INDISPONIBLE_S = 30
GABARIT_WEB = "storefront/limitation.html"


def pseudonyme(valeur):
    """Empreinte SHA-256 d'un identifiant (session, courriel, identifiant de client) avant le HMAC du limiteur."""
    return hashlib.sha256(str(valeur).encode("utf-8")).hexdigest()


class CompartimentSecours:
    """Compteurs locaux au processus, bornés en nombre d'entrées (COR-06). Utilisés seulement pendant une panne du
    stockage pour les opérations « ouvert ». Chaque processus applique le plafond : borne = plafond × processus.
    Une entrée évincée (LRU) peut être rouverte : c'est le coût borné, documenté, de la dégradation (R-100)."""

    ENTREES_MAX = 10_000

    def __init__(self):
        self._verrou = threading.Lock()
        self._etat = OrderedDict()

    def admettre(self, cle, maximum, fenetre, maintenant):
        with self._verrou:
            entree = self._etat.get(cle)
            if entree is None or maintenant - entree[1] > fenetre:
                entree = [0, maintenant]
            refus = entree[0] >= maximum
            if not refus:
                entree[0] += 1
            self._etat[cle] = entree
            self._etat.move_to_end(cle)
            while len(self._etat) > self.ENTREES_MAX:
                self._etat.popitem(last=False)
            return not refus

    def vider(self):
        with self._verrou:
            self._etat.clear()

    def taille(self):
        with self._verrou:
            return len(self._etat)


SECOURS = CompartimentSecours()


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
    metier : suite de (nom, valeur pseudonymisée, maximum) vérifiée sans consommer (voir enregistrer_succes).
    html : réponse de page web au lieu de JSON.
    """
    if not settings.NEVARYS_LIMITES_ACTIVES:
        return None
    reglage = settings.NEVARYS_DEBIT[operation]
    politique = reglage["politique"]
    fenetre = timedelta(minutes=reglage["fenetre_min"])
    demandes = []
    try:
        if ip:
            adresse = cle_adresse(request)
            if adresse is None:  # proxy attendu, en-tête absent ou invalide
                journal.warning("adresse client indéterminable ; opération=%s politique=%s", operation, politique)
                if politique == "ferme":
                    return _reponse_indisponible(request, html)
                adresse = ADRESSE_INCONNUE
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
            demandes.append(comptes.Demande(f"{operation}:{nom}", valeur, maximum, fenetre, consommer=False))
        if not demandes:
            return None
        decisions = comptes.consommer_lot(demandes)
    except (comptes.LimiteIndisponible, DatabaseError):
        journal.error("compteurs de limitation indisponibles ; opération=%s politique=%s", operation, politique)
        if politique == "ferme":
            return _reponse_indisponible(request, html)
        return _secours(request, operation, demandes, fenetre, html)
    for decision in decisions:
        if not decision.autorise:
            return _reponse_quota(request, html, decision.reessai_s)
    return None


def _secours(request, operation, demandes, fenetre, html):
    """Politique « ouvert » pendant une panne : plafond local borné (COR-06)."""
    maintenant = timezone.now()
    for demande in demandes:
        if demande.consommer and demande.maximum is not None:
            if not SECOURS.admettre(f"{demande.portee}:{demande.valeur}", demande.maximum, fenetre, maintenant):
                journal.warning("plafond de secours atteint ; opération=%s", operation)
                return _reponse_quota(request, html, int(fenetre.total_seconds()))
    journal.warning("stockage indisponible : opération=%s admise sous plafond local", operation)
    return None


def enregistrer_succes(operation, metier):
    """Consomme les quotas métier après acceptation effective (COR-10). Une commande déjà acceptée n'est jamais
    annulée par un échec de stockage ici : le sous-comptage éventuel est journalisé (R-99)."""
    if not metier or not settings.NEVARYS_LIMITES_ACTIVES:
        return
    fenetre = timedelta(minutes=settings.NEVARYS_DEBIT[operation]["fenetre_min"])
    demandes = [comptes.Demande(f"{operation}:{nom}", valeur, None, fenetre) for nom, valeur, _ in metier]
    try:
        comptes.consommer_lot(demandes)
    except (comptes.LimiteIndisponible, DatabaseError):
        journal.error("quota métier non enregistré après acceptation ; opération=%s", operation)
