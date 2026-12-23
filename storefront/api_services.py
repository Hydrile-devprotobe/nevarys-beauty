"""API mobile v1 — services du compte : achat de carte cadeau, demandes d'assistance, appareils push (préparation).

Aucun envoi push : l'enregistrement mémorise seulement l'appareil et les catégories acceptées. Un prestataire push ne
sera activé qu'avec une autorisation distincte."""

from django.http import HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from customers.api import _corps, _erreur, jeton_requis
from giftcards import services as cartes
from giftcards.models import CarteCadeau
from messaging.models import AppareilPush, PlateformeAppareil
from orders import apres_vente as av
from orders import services as commandes
from orders.models import Commande
from payments import services as paiements
from storefront.api import representation

CATEGORIES_PUSH = ("orders", "delivery", "messages", "promotions", "loyalty")


@never_cache
@require_http_methods(["GET"])
def cartes_offres(request):
    from django.conf import settings

    return JsonResponse({"amounts": cartes.montants_proposes(), "validityMonths": settings.NEVARYS_CARTE_VALIDITE_MOIS})


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def carte_acheter(request):
    """Achat d'une carte cadeau (commande numérique) : retourne la commande avec la page de paiement du prestataire."""
    donnees = _corps(request)
    client = request.client_api
    if donnees is None or donnees.get("acceptedTerms") is not True:
        return _erreur(422, "terms_required", fields=["acceptedTerms"])
    try:
        montant = int(donnees.get("amount"))
    except (TypeError, ValueError):
        return _erreur(422, "invalid_amount", fields=["amount"])
    try:
        commande, _carte = cartes.acheter(
            montant,
            commandes.Coordonnees(
                client.nom_affiche, str(donnees.get("phone") or client.telephone), client.email, "", "", ""
            ),
            str(donnees.get("operator", "")),
            client=client,
            destinataire_nom=str(donnees.get("recipientName", "")),
            destinataire_email=str(donnees.get("recipientEmail", "")),
            message=str(donnees.get("message", "")),
        )
    except cartes.CarteRefusee as refus:
        erreurs = refus.args[0]
        return _erreur(
            422, "invalid_card_purchase", details=erreurs if isinstance(erreurs, dict) else {"_": str(erreurs)}
        )
    tentative = paiements.tentative_active(commande) or commande.tentatives.first()
    paiements.initier(tentative)
    commande.refresh_from_db()
    return JsonResponse(representation(commande), status=201)


@never_cache
@jeton_requis
@require_http_methods(["GET"])
def carte_detail(request, reference):
    carte = CarteCadeau.objects.filter(proprietaire=request.client_api, reference=reference).first()
    if carte is None:
        return _erreur(404, "not_found")
    return JsonResponse(
        {
            "reference": carte.reference,
            "status": carte.statut,
            "balance": carte.solde,
            "initial": carte.montant_initial,
            "expiresAt": carte.expire_le.isoformat() if carte.expire_le else None,
            "codeEnd": carte.code_fin,
            "usable": not services_raison(carte),
            "unusableReason": services_raison(carte) or None,
            "movements": [
                {"type": m.type, "amount": m.montant, "date": m.cree_le.isoformat()}
                for m in carte.mouvements.all()[:50]
            ],
        }
    )


def services_raison(carte):
    return str(cartes.utilisable(carte)) if carte.statut != "en_attente" else "Carte en attente d'activation."


# --- Assistance -----------------------------------------------------------------------------------------------


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def assistance_commande(request, reference):
    """Problème de livraison, produit endommagé ou question : {type: livraison|produit|autre, message}."""
    commande = Commande.objects.filter(client=request.client_api, reference=reference).first()
    if commande is None:
        return _erreur(404, "not_found")
    donnees = _corps(request)
    if donnees is None:
        return _erreur(422, "invalid_body")
    try:
        demande = av.deposer_demande_generale(
            commande, str(donnees.get("type", "")), str(donnees.get("message", "")), request.client_api
        )
    except av.ApresVenteRefuse as refus:
        return _erreur(422, "invalid_request", message=str(refus))
    return JsonResponse({"number": demande.numero, "type": demande.type, "status": demande.statut}, status=201)


# --- Appareils push (préparation) --------------------------------------------------------------------------


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["GET", "POST"])
def appareils(request):
    client = request.client_api
    if request.method == "GET":
        return JsonResponse(
            {
                "items": [
                    {"platform": a.plateforme, "categories": a.categories, "appVersion": a.version_app}
                    for a in client.appareils_push.all()
                ],
                "pushActive": False,  # aucun prestataire push n'est activé : rien n'est envoyé
            }
        )
    donnees = _corps(request)
    jeton = str(donnees.get("token", "")).strip() if donnees else ""
    plateforme = str(donnees.get("platform", "")) if donnees else ""
    if not 10 <= len(jeton) <= 300 or plateforme not in PlateformeAppareil.values:
        return _erreur(422, "invalid_device")
    categories = [c for c in (donnees.get("categories") or []) if c in CATEGORIES_PUSH]
    appareil, _cree = AppareilPush.objects.update_or_create(
        jeton=jeton,
        defaults={
            "client": client,  # un jeton déjà connu change de titulaire : jamais partagé entre comptes
            "plateforme": plateforme,
            "version_app": str(donnees.get("appVersion", ""))[:20],
            "langue": str(donnees.get("locale", ""))[:10],
            "categories": list(dict.fromkeys(categories)),
        },
    )
    return JsonResponse(
        {"platform": appareil.plateforme, "categories": appareil.categories, "pushActive": False}, status=201
    )


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["DELETE"])
def appareil(request, jeton):
    request.client_api.appareils_push.filter(jeton=jeton).delete()
    return HttpResponse(status=204)
