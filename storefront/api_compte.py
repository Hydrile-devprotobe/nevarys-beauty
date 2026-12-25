"""API mobile v1 — compte client (D01) : inscription, code à 6 chiffres, connexion, mot de passe oublié, profil,
adresses, confidentialité (consentements, export, suppression) et configuration publique de l'application.

Mêmes services, mêmes limitations d'essais et mêmes journaux que le web. L'identité vient toujours du jeton.
Aucune réponse ne révèle si une adresse e-mail possède déjà un compte."""

from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from catalog.models import ZoneLivraison, marche_actif
from core.reseau import cle_adresse
from customers import services
from customers.api import _corps, _erreur, client_json, jeton_requis
from customers.models import AdresseClient, Client, ObjetCode, TypeConsentement
from orders.services import _normaliser_texte, telephone_e164

FENETRE_REINIT_MIN = 15


def _texte(donnees, cle, maximum):
    valeur = donnees.get(cle, "")
    return valeur.strip()[:maximum] if isinstance(valeur, str) else ""


def _jeton_reponse(client, appareil=""):
    brut = services.creer_jeton(client, appareil[:60])
    return {"token": brut, "tokenType": "Bearer", "expiresInDays": 30, "customer": _client_json(client)}


_client_json = client_json


def _adresse_json(a):
    return {
        "id": a.pk,
        "label": a.libelle,
        "fullName": a.nom_complet,
        "phone": a.telephone,
        "zoneId": a.zone.slug,
        "zone": a.zone.libelle,
        "area": a.quartier,
        "landmark": a.repere,
        "default": a.par_defaut,
    }


def _controle_anonyme(request, portee, maximum, fenetre=timedelta(hours=1)):
    """Limitation d'une route d'authentification par adresse (E02-A A02 V02, COR-07).

    Retourne None si la requête est admise. Sinon une réponse distincte :
    - 429 too_many_attempts : quota réellement dépassé (Retry-After) ;
    - 503 limit_unavailable : protection indisponible, adresse indéterminable ou stockage en panne (Retry-After).
    Aucun seuil ni adresse n'est renvoyé.
    """
    adresse = cle_adresse(request)
    if adresse is None:
        return _erreur_limite_indisponible()
    try:
        decision = services.consommer(portee, adresse, maximum, fenetre)
    except services.LimiteIndisponible:
        return _erreur_limite_indisponible()
    if not decision.autorise:
        reponse = _erreur(429, "too_many_attempts", retryAfter=decision.reessai_s)
        reponse["Retry-After"] = str(decision.reessai_s)
        return reponse
    return None


def _controle_mot_de_passe(client, saisie, champ):
    """Mot de passe actuel d'un client connecté : même compteur que le web. None si correct, sinon 422 ou 429."""
    essai, attente = services.essai_mot_de_passe(client, saisie)
    if essai == "bride":
        reponse = _erreur(429, "too_many_attempts", retryAfter=attente)
        reponse["Retry-After"] = str(attente)
        return reponse
    if essai == "faux":
        return _erreur(422, "invalid_credentials", fields=[champ])
    return None


def _erreur_limite_indisponible():
    reponse = _erreur(503, "limit_unavailable", retryAfter=30)
    reponse["Retry-After"] = "30"
    return reponse


# --- Configuration publique ------------------------------------------------------------------------


def _version(texte):
    try:
        return tuple(int(p) for p in str(texte).split(".")[:3])
    except ValueError:
        return (0,)


@never_cache
@require_http_methods(["GET"])
def configuration(request):
    """Politique de version et paramètres publics. `updateRequired` est calculé pour la version annoncée en en-tête."""
    marche = marche_actif()
    version = request.headers.get("X-App-Version", "")
    minimum = settings.NEVARYS_APP_VERSION_MIN
    return JsonResponse(
        {
            "apiVersion": 1,
            "minAppVersion": minimum,
            "latestAppVersion": settings.NEVARYS_APP_VERSION_LATEST,
            "updateRequired": bool(version) and _version(version) < _version(minimum),
            "market": {
                "country": marche.code,
                "currency": marche.devise,
                "operators": list(marche.operateurs),
            }
            if marche
            else None,
            "termsVersion": services.VERSION_CGV,
            "privacyVersion": services.VERSION_CONFIDENTIALITE,
            "otpMinutes": settings.NEVARYS_CLIENT_OTP_MINUTES,
        }
    )


# --- Inscription et connexion ----------------------------------------------------------------------


@csrf_exempt
@never_cache
@require_http_methods(["POST"])
def inscription(request):
    donnees = _corps(request)
    if donnees is None:
        return _erreur(422, "invalid_body")
    if donnees.get("acceptedTerms") is not True:
        return _erreur(422, "terms_required", fields=["acceptedTerms"])
    email = _texte(donnees, "email", 120)
    mot_de_passe = donnees.get("password") if isinstance(donnees.get("password"), str) else ""
    if "@" not in email or not mot_de_passe:
        return _erreur(422, "invalid_body", fields=["email" if "@" not in email else "password"])
    refus = _controle_anonyme(request, "inscription-api", 20)
    if refus is not None:
        return refus
    telephone = ""
    if donnees.get("phone"):
        marche = marche_actif()
        if marche is None:
            return _erreur(503, "market_unavailable")
        telephone = telephone_e164(str(donnees["phone"]), marche.code) or ""
        if not telephone:
            return _erreur(422, "invalid_phone", fields=["phone"])
    try:
        services.inscrire(
            email,
            mot_de_passe[:200],
            _texte(donnees, "firstName", 60),
            _texte(donnees, "lastName", 60),
            telephone,
            donnees.get("newsletter") is True,
        )
    except services.InscriptionRefusee as refus:
        return _erreur(422, "weak_password", fields=["password"], messages=refus.erreurs.get("mot_de_passe", []))
    # Réponse identique que l'adresse soit nouvelle ou déjà connue.
    return JsonResponse({"status": "verification_required", "email": email.lower()}, status=202)


def _client_par_email(email):
    if not isinstance(email, str):
        return None
    return Client.objects.filter(email=email.strip().lower()[:120], supprime_le__isnull=True).first()


_MESSAGES = {
    services.RESULTAT_EXPIRE: "code_expired",
    services.RESULTAT_BLOQUE: "code_locked",
    services.RESULTAT_INVALIDE: "code_invalid",
}


@csrf_exempt
@never_cache
@require_http_methods(["POST"])
def verification(request):
    """Confirme l'e-mail avec le code reçu, puis ouvre la session (jeton)."""
    donnees = _corps(request)
    if donnees is None:
        return _erreur(422, "invalid_body")
    refus = _controle_anonyme(request, "verification-api", 30)
    if refus is not None:
        return refus
    client = _client_par_email(donnees.get("email"))
    if client is None:
        return _erreur(422, "code_invalid")
    resultat = services.verifier_code(client, ObjetCode.INSCRIPTION, str(donnees.get("code", "")))
    if resultat != services.RESULTAT_OK:
        return _erreur(
            422,
            _MESSAGES.get(resultat, "code_invalid"),
            attemptsLeft=services.essais_restants(client, ObjetCode.INSCRIPTION),
        )
    services.confirmer_email(client)
    return JsonResponse(_jeton_reponse(client, str(donnees.get("device", ""))), status=201)


@csrf_exempt
@never_cache
@require_http_methods(["POST"])
def renvoyer_code(request):
    donnees = _corps(request)
    if donnees is None:
        return _erreur(422, "invalid_body")
    refus = _controle_anonyme(request, "renvoi-api", 10)
    if refus is not None:
        return refus
    client = _client_par_email(donnees.get("email"))
    if client is not None and not client.verifie:
        services.envoyer_code(client, ObjetCode.INSCRIPTION)
    return JsonResponse({"status": "sent_if_applicable"}, status=202)


# --- Mot de passe ----------------------------------------------------------------------------------------


@csrf_exempt
@never_cache
@require_http_methods(["POST"])
def mot_de_passe_oublie(request):
    donnees = _corps(request)
    if donnees is None:
        return _erreur(422, "invalid_body")
    refus = _controle_anonyme(request, "reinit-ip", 10)
    if refus is not None:
        return refus
    client = _client_par_email(donnees.get("email"))
    if client is not None:
        services.envoyer_code(client, ObjetCode.REINITIALISATION)
    return JsonResponse({"status": "sent_if_applicable"}, status=202)


@csrf_exempt
@never_cache
@require_http_methods(["POST"])
def mot_de_passe_reinitialiser(request):
    """E-mail + code + nouveau mot de passe. Le mot de passe est validé AVANT de consommer le code."""
    donnees = _corps(request)
    if donnees is None:
        return _erreur(422, "invalid_body")
    refus = _controle_anonyme(request, "reinit-confirm-api", 30)
    if refus is not None:
        return refus
    client = _client_par_email(donnees.get("email"))
    nouveau = donnees.get("password") if isinstance(donnees.get("password"), str) else ""
    if client is None:
        return _erreur(422, "code_invalid")
    erreurs = services.valider_mot_de_passe(nouveau[:200], client)
    if erreurs:
        return _erreur(422, "weak_password", fields=["password"], messages=erreurs)
    resultat = services.verifier_code(client, ObjetCode.REINITIALISATION, str(donnees.get("code", "")))
    if resultat != services.RESULTAT_OK:
        return _erreur(422, _MESSAGES.get(resultat, "code_invalid"))
    services.changer_mot_de_passe(client, nouveau[:200])
    services.confirmer_email(client)
    services.reinitialiser_limite("connexion", client.email)
    return JsonResponse({"status": "password_changed"})


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def mot_de_passe_changer(request):
    donnees = _corps(request)
    client = request.client_api
    if donnees is None:
        return _erreur(422, "invalid_credentials", fields=["current"])
    refus = _controle_mot_de_passe(client, str(donnees.get("current", ""))[:200], "current")
    if refus is not None:
        return refus
    nouveau = str(donnees.get("new", ""))[:200]
    erreurs = services.valider_mot_de_passe(nouveau, client)
    if erreurs:
        return _erreur(422, "weak_password", fields=["new"], messages=erreurs)
    services.changer_mot_de_passe(client, nouveau)
    # Les anciens jetons sont révoqués ; un nouveau est remis à l'appareil courant.
    client.jetons.all().delete()
    return JsonResponse(_jeton_reponse(client, str(donnees.get("device", ""))))


# --- Profil -------------------------------------------------------------------------------------------------


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["GET", "PATCH"])
def profil(request):
    client = request.client_api
    if request.method == "PATCH":
        donnees = _corps(request)
        if donnees is None:
            return _erreur(422, "invalid_body")
        champs = []
        if "firstName" in donnees:
            client.prenom = _texte(donnees, "firstName", 60)
            champs.append("prenom")
        if "lastName" in donnees:
            client.nom = _texte(donnees, "lastName", 60)
            champs.append("nom")
        if "phone" in donnees:
            valeur = _texte(donnees, "phone", 30)
            marche = marche_actif() if valeur else None
            if valeur and marche is None:
                return _erreur(503, "market_unavailable")
            e164 = telephone_e164(valeur, marche.code) if valeur else ""
            if valeur and not e164:
                return _erreur(422, "invalid_phone", fields=["phone"])
            client.telephone = e164 or ""
            champs.append("telephone")
        if champs:
            client.save(update_fields=[*champs, "maj_le"])
        if "marketing" in donnees and isinstance(donnees["marketing"], bool):
            if donnees["marketing"] != services.etat_consentement(client, TypeConsentement.ACTUALITES):
                services.consigner(client, TypeConsentement.ACTUALITES, donnees["marketing"])
    return JsonResponse(_client_json(client))


# --- Adresses -----------------------------------------------------------------------------------------------


def _valider_adresse(donnees, marche):
    """Retourne (valeurs, erreurs). Mêmes règles que le formulaire du web (zone livrable, quartier desservi)."""
    erreurs = {}
    zone = ZoneLivraison.objects.livrables(marche).filter(slug=str(donnees.get("zoneId", ""))).first()
    if zone is None:
        erreurs["zoneId"] = "invalid"
    libelle = _texte(donnees, "label", 40)
    nom = _texte(donnees, "fullName", 96)
    quartier = _texte(donnees, "area", 80)
    if not libelle:
        erreurs["label"] = "required"
    if not nom:
        erreurs["fullName"] = "required"
    telephone = telephone_e164(str(donnees.get("phone", "")), marche.code)
    if not telephone:
        erreurs["phone"] = "invalid"
    if not quartier:
        erreurs["area"] = "required"
    elif zone is not None and zone.quartiers:
        connus = {_normaliser_texte(q): q for q in zone.quartiers}
        trouve = connus.get(_normaliser_texte(quartier))
        if trouve is None:
            erreurs["area"] = "not_served"
        else:
            quartier = trouve
    if erreurs:
        return None, erreurs
    return {
        "libelle": libelle,
        "nom_complet": nom,
        "telephone": telephone,
        "zone": zone,
        "quartier": quartier,
        "repere": _texte(donnees, "landmark", 96),
    }, {}


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["GET", "POST"])
def adresses(request):
    client = request.client_api
    if request.method == "GET":
        return JsonResponse({"items": [_adresse_json(a) for a in client.adresses.select_related("zone")]})
    donnees = _corps(request)
    if donnees is None:
        return _erreur(422, "invalid_body")
    marche = marche_actif()
    if marche is None:
        return _erreur(503, "market_unavailable")
    valeurs, erreurs = _valider_adresse(donnees, marche)
    if erreurs:
        return _erreur(422, "invalid_address", fields=sorted(erreurs), details=erreurs)
    try:
        adresse = services.enregistrer_adresse(client, AdresseClient(**valeurs), donnees.get("default") is True)
    except ValidationError as exc:
        return _erreur(422, "address_limit", message=" ".join(exc.messages))
    return JsonResponse(_adresse_json(adresse), status=201)


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["PUT", "DELETE"])
def adresse(request, pk):
    client = request.client_api
    cible = client.adresses.select_related("zone").filter(pk=pk).first()
    if cible is None:
        return _erreur(404, "not_found")
    if request.method == "DELETE":
        services.supprimer_adresse(client, cible)
        return HttpResponse(status=204)
    donnees = _corps(request)
    if donnees is None:
        return _erreur(422, "invalid_body")
    marche = marche_actif()
    if marche is None:
        return _erreur(503, "market_unavailable")
    valeurs, erreurs = _valider_adresse(donnees, marche)
    if erreurs:
        return _erreur(422, "invalid_address", fields=sorted(erreurs), details=erreurs)
    for cle, valeur in valeurs.items():
        setattr(cible, cle, valeur)
    services.enregistrer_adresse(client, cible, donnees.get("default") is True or cible.par_defaut)
    return JsonResponse(_adresse_json(cible))


# --- Confidentialité ----------------------------------------------------------------------------------------


@never_cache
@jeton_requis
@require_http_methods(["GET"])
def export_donnees(request):
    return JsonResponse(services.exporter_donnees(request.client_api))


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def suppression_demander(request):
    client = request.client_api
    if not services.envoyer_code(client, ObjetCode.SUPPRESSION):
        return _erreur(429, "too_many_attempts")
    return JsonResponse({"status": "code_sent"}, status=202)


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def suppression_confirmer(request):
    """Suppression définitive : mot de passe ET code reçu par e-mail sont exigés."""
    donnees = _corps(request)
    client = request.client_api
    if donnees is None:
        return _erreur(422, "invalid_credentials", fields=["password"])
    refus = _controle_mot_de_passe(client, str(donnees.get("password", ""))[:200], "password")
    if refus is not None:
        return refus
    resultat = services.verifier_code(client, ObjetCode.SUPPRESSION, str(donnees.get("code", "")))
    if resultat != services.RESULTAT_OK:
        return _erreur(422, _MESSAGES.get(resultat, "code_invalid"))
    services.supprimer_compte(client)
    return HttpResponse(status=204)
