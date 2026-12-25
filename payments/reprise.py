"""Idempotence des formulaires web qui créent une commande à payer (commande, carte cadeau)."""

import hashlib

from django.shortcuts import redirect

from orders import services as commandes
from orders.session import memoriser_commande

from . import services as paiements


def cle_formulaire(request, portee):
    """Clé propre au navigateur et au formulaire envoyé : un renvoi ramène à la commande déjà créée.

    Le navigateur est désigné par son secret CSRF : il existe avant le premier envoi, alors que la session d'un
    visiteur anonyme peut n'être créée que par cet envoi.
    """
    saisie = request.POST.get("cle_envoi", "") if request.method == "POST" else ""
    navigateur = request.META.get("CSRF_COOKIE") or request.session.session_key
    if not 8 <= len(saisie) <= 64 or not navigateur:
        return None
    return f"{portee}-" + hashlib.sha256(f"{navigateur}|{saisie}".encode()).hexdigest()


def reprendre_commande(request, commande):
    """Même destination que le premier envoi ; rien n'est recréé."""
    memoriser_commande(request, commande)
    tentative = paiements.tentative_active(commande)
    if tentative is not None and tentative.url_paiement and tentative.statut == "en_attente":
        return redirect(tentative.url_paiement)
    return redirect("suivi", jeton=commandes.jeton_de(commande))
