"""API mobile (contrat mobile/README.md) : POST /checkouts, GET /checkouts/{id}.

Mêmes services de commande, de stock et de paiement que la boutique web.
- Idempotency-Key : même clé et mêmes données → même commande, même jeton ;
  même clé et autres données → 422.
- 409 : prix ou stock modifié (aucune opération financière) ; 422 : données.
- Le jeton (Authorization: Bearer) ne donne accès qu'à sa commande.
"""

import hashlib
import json

from django.conf import settings
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from catalog.models import marche_actif
from core import verrous
from core.pages import lire_json
from customers import limitation
from customers import services as services_clients
from orders import services as commandes
from orders.models import Commande, StatutPaiement
from payments import services as paiements

from .achat import LIVRAISON_PUBLIQUE, STATUT_PUBLIC


def _erreur(code, erreur, **extra):
    return JsonResponse({"error": erreur, **extra}, status=code)


def representation(commande):
    t = paiements.tentative_active(commande)
    corps = {
        "id": str(commande.pk),
        "reference": commande.reference,
        "token": commandes.jeton_de(commande),
        "status": STATUT_PUBLIC[commande.statut_paiement],
        "amount": commande.total,
        "currency": commande.devise,
    }
    if commande.statut_paiement == StatutPaiement.EN_ATTENTE and t is not None and t.url_paiement:
        corps["paymentUrl"] = t.url_paiement
    if livraison := LIVRAISON_PUBLIQUE.get(commande.statut_logistique):
        corps["fulfillment"] = livraison
    # Information de livraison de cette seule commande (jamais de nom ni de téléphone).
    corps["delivery"] = {
        "zone": commande.zone_libelle,
        "area": commande.quartier,
        "fee": commande.frais_livraison,
        **({"delay": commande.zone.delai} if commande.zone.delai else {}),
        **({"carrier": commande.transporteur} if commande.transporteur else {}),
        **({"trackingNumber": commande.numero_suivi} if commande.numero_suivi else {}),
    }
    return corps


def _jeton_porteur(request):
    entete = request.headers.get("Authorization", "")
    return entete[7:].strip() if entete.lower().startswith("bearer ") else ""


def _lire(corps):
    if not isinstance(corps, dict):  # JSON valide mais pas un objet : 422, jamais une erreur serveur
        raise ValueError
    customer = corps.get("customer") or {}
    lignes = corps.get("lines")
    if not isinstance(lignes, list) or not isinstance(customer, dict):
        raise ValueError
    demandes = [
        commandes.LigneDemandee(
            str(lg["sku"]),
            int(lg["quantity"]),
            int(lg["expectedUnitAmount"]),
            tuple(str(s).strip().upper() for s in (lg.get("selection") or [])),
            lg.get("personalization") if isinstance(lg.get("personalization"), dict) else None,
        )
        for lg in lignes
    ]
    coordonnees = commandes.Coordonnees(
        str(customer.get("name", "")),
        str(customer.get("phone", "")),
        str(customer.get("email", "")),
        str(corps.get("zoneId", "")),
        str(customer.get("area", "")),
        str(customer.get("landmark", "")),
    )
    return demandes, coordonnees, int(corps["expectedAmount"])


@csrf_exempt
@never_cache
@require_POST
def creer(request):
    # V03-04 : toute réservation métier non validée (rejeu, erreur, exception) est libérée à la sortie.
    try:
        reponse = _creer(request)
    except Exception:
        limitation.liberer(request)
        raise
    limitation.liberer(request)
    return reponse


def _creer(request):
    # E02-A A02 : limitation avant tout travail (adresse client et jeton) puis, une fois le corps lu, par courriel de
    # contact. Sans compteur fiable (stockage, configuration ou budget), la commande n'est pas créée (503).
    refus = limitation.verifier(request, "creer", jeton=True)
    if refus is not None:
        return refus
    cle = request.headers.get("Idempotency-Key", "").strip()
    if not 8 <= len(cle) <= 100:
        return _erreur(422, "idempotency_key_required")
    try:
        corps = lire_json(request.body)
        demandes, coordonnees, total_attendu = _lire(corps)
    except (ValueError, KeyError, TypeError):
        return _erreur(422, "invalid_body")
    client_declare = corps.get("customer") if isinstance(corps.get("customer"), dict) else {}
    courriel = str(client_declare.get("email", "")).strip().lower()
    metier = []
    if courriel:  # quota métier : vérifié ici, consommé seulement si la commande est créée (COR-05, COR-10)
        metier = [("contact", limitation.pseudonyme(courriel), settings.NEVARYS_DEBIT["creer"]["contact"])]
        refus = limitation.verifier(request, "creer", ip=False, metier=metier)
        if refus is not None:
            return refus
    if corps.get("acceptedTerms") is not True:  # même exigence que la case CGV du web
        return _erreur(422, "terms_required", message="Acceptez les conditions de vente.", fields=["acceptedTerms"])
    client = services_clients.client_par_jeton(_jeton_porteur(request))
    marche = marche_actif()
    if marche is None or corps.get("country") != marche.code or corps.get("currency") != marche.devise:
        return _erreur(422, "market_unavailable")
    empreinte = hashlib.sha256(json.dumps(corps, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    # E02-K K05 : un envoi répété attend la fin du premier et reçoit la même commande.
    try:
        with verrous.une_demande_a_la_fois("commande-api", cle):
            existante = Commande.objects.filter(cle_idempotence=cle).first()
            if existante is None:
                try:
                    existante = commandes.creer_commande(
                        marche,
                        demandes,
                        coordonnees,
                        str(corps.get("operator", "")),
                        "app",
                        fournisseur=settings.NEVARYS_PAIEMENT_ADAPTATEUR,
                        total_attendu=total_attendu,
                        code_promo=str(corps.get("promoCode") or "")[:30],
                        code_carte=str(corps.get("giftCardCode") or "")[:40],
                        cle_idempotence=cle,
                        empreinte_requete=empreinte,
                        cgv=True,
                    )
                except commandes.CommandeRefusee as refus:
                    code = 409 if refus.code in ("prix", "stock") else 422  # promo/carte invalides : 422, corrigeables
                    return _erreur(code, refus.code, message=refus.message, fields=list(refus.champs))
                except IntegrityError:  # deux envois simultanés de la même clé
                    existante = Commande.objects.get(cle_idempotence=cle)
                else:
                    limitation.valider(request)  # quota métier définitif : la commande vient d'être créée
                    if client is not None:  # commande rattachée au compte du titulaire du jeton (jamais à un autre)
                        Commande.objects.filter(pk=existante.pk, client__isnull=True).update(client=client)
                    tentative = existante.tentatives.first()
                    if tentative is not None:  # absente si la carte cadeau couvre tout le total
                        paiements.initier(tentative)
                    existante.refresh_from_db()
                    return JsonResponse(representation(existante), status=201)
            if existante.empreinte_requete != empreinte:
                return _erreur(422, "idempotency_key_reused")
            t = paiements.tentative_active(existante)
            if t is not None and t.statut in ("creee", "indeterminee"):
                paiements.verifier(t)  # rejeu après un appel incertain : on retrouve le résultat
                existante.refresh_from_db()
            return JsonResponse(representation(existante), status=200)
    except verrous.DemandeEnCours:
        reponse = _erreur(503, "request_in_progress")
        reponse["Retry-After"] = "5"
        return reponse


@never_cache
@require_GET
def lire(request, identifiant):
    entete = request.headers.get("Authorization", "")
    jeton = entete[7:].strip() if entete.startswith("Bearer ") else ""
    commande = commandes.commande_par_jeton(jeton)
    if commande is None or commande.pk != identifiant:
        return _erreur(404, "not_found")
    t = paiements.tentative_active(commande)
    if commande.statut_paiement == StatutPaiement.EN_ATTENTE and t is not None:
        paiements.verifier(t)
        commande.refresh_from_db()
    return JsonResponse(representation(commande))
