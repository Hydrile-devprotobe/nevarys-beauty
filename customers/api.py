"""API de l'application (D04) : jeton client et favoris synchronisés avec le web.

- POST /api/account/token : e-mail + mot de passe -> jeton opaque (durée limitée, révocable).
  Mêmes limitations d'essais que le web.
- DELETE /api/account/token : révoque le jeton courant.
- GET /api/favorites ; PUT|DELETE /api/favorites/{slug} : idempotents, réservés au titulaire du jeton.
Aucune donnée d'un autre client n'est jamais lue ni écrite : l'identité vient uniquement du jeton.
"""

from functools import wraps

from django.http import HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from catalog import vitrine
from catalog.models import Produit, marche_actif
from core.pages import lire_json
from core.reseau import ip_client

from . import services


def _erreur(code, erreur, **extra):
    reponse = JsonResponse({"error": erreur, **extra}, status=code)
    if code == 401:
        reponse["WWW-Authenticate"] = "Bearer"
    return reponse


def _jeton(request):
    entete = request.headers.get("Authorization", "")
    return entete[7:].strip() if entete.lower().startswith("bearer ") else ""


def jeton_requis(vue):
    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        client = services.client_par_jeton(_jeton(request))
        if client is None:
            return _erreur(401, "unauthorized")
        request.client_api = client
        return vue(request, *args, **kwargs)

    return enveloppe


def _corps(request):
    try:
        donnees = lire_json(request.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        return None
    return donnees if isinstance(donnees, dict) else None


@csrf_exempt
@never_cache
@require_http_methods(["POST", "DELETE"])
def jeton(request):
    if request.method == "DELETE":
        services.revoquer_jeton(_jeton(request))
        return HttpResponse(status=204)
    donnees = _corps(request)
    if donnees is None or not isinstance(donnees.get("email"), str) or not isinstance(donnees.get("password"), str):
        return _erreur(422, "invalid_body")
    client, motif = services.authentifier(donnees["email"], donnees["password"][:200], ip_client(request))
    if motif == "bride":
        return _erreur(429, "too_many_attempts")
    if motif == "non_verifie":
        return _erreur(403, "email_not_verified")
    if motif != "ok":
        return _erreur(401, "invalid_credentials")
    brut = services.creer_jeton(client, str(donnees.get("device", ""))[:60])
    return JsonResponse(
        {"token": brut, "tokenType": "Bearer", "expiresInDays": 30, "customer": client_json(client)},
        status=201,
    )


def client_json(client):
    """Représentation du client pour l'application : identique à la connexion, à la vérification et au profil."""
    from .models import TypeConsentement

    return {
        "displayName": client.nom_affiche,
        "email": client.email,
        "firstName": client.prenom,
        "lastName": client.nom,
        "phone": client.telephone,
        "emailVerified": client.verifie,
        "marketing": services.etat_consentement(client, TypeConsentement.ACTUALITES),
    }


def _produit_json(p, marche):
    return {
        "slug": p.slug,
        "name": p.nom,
        "category": p.categorie.nom,
        "brand": p.marque.nom if p.marque_id else None,
        "olfactiveFamily": p.famille_olfactive.nom if p.famille_olfactive_id else None,
        "priceFrom": p.prix_min,
        "currency": marche.devise,
        "available": bool(p.disponible_total),
    }


@never_cache
@jeton_requis
@require_http_methods(["GET"])
def favoris(request):
    marche = marche_actif()
    ordre = {pk: i for i, pk in enumerate(request.client_api.favoris.values_list("produit_id", flat=True))}
    produits = sorted(vitrine.produits(marche).filter(favoris__client=request.client_api), key=lambda p: ordre[p.pk])
    return JsonResponse({"items": [_produit_json(p, marche) for p in produits], "count": len(produits)})


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["PUT", "DELETE"])
def favori(request, slug):
    produit = Produit.objects.vendus(marche_actif()).filter(slug=slug).first()
    if produit is None:
        if request.method == "DELETE":  # idempotent : un produit retiré de la vente peut toujours être ôté de la liste
            ancien = Produit.objects.filter(slug=slug).first()
            if ancien is not None:
                services.definir_favori(request.client_api, ancien, False)
            return HttpResponse(status=204)
        return _erreur(404, "not_found")
    services.definir_favori(request.client_api, produit, request.method == "PUT")
    return JsonResponse({"slug": produit.slug, "favorite": request.method == "PUT"})
