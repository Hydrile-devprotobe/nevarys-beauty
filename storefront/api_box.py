"""API mobile v1 — coffrets, Box (configurateur) et abonnements à renouvellement MANUEL (D05).

Aucun prélèvement automatique : chaque échéance est une commande que le client règle lui-même (Mobile Money,
page du prestataire). La composition, le stock et les prix viennent des mêmes services que le web."""

from datetime import timedelta

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import cache_control, never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods

from boxes import services as bs
from boxes.models import Abonnement, FormuleAbonnement
from catalog import vitrine
from catalog.models import Nature, Produit, marche_actif
from customers import limitation
from customers.api import _corps, _erreur, jeton_requis
from orders import services as commandes
from payments import services as paiements
from storefront.api import representation
from storefront.api_catalogue import _image
from storefront.api_compte import _valider_adresse


def _fiche(request, produit, marche):
    """`produit` vient de vitrine.produits, ses compositions de vitrine.lire_compositions."""
    variante = min(produit.variantes_vendues, key=lambda v: (v.ordre, v.pk), default=None)
    if variante is None:
        return None
    liens = variante.composants_lus

    def composant(lien):
        return {
            "sku": lien.composant.sku,
            "name": lien.composant.produit.nom,
            "label": lien.composant.libelle,
            "quantity": lien.quantite,
            "available": lien.composant.disponible >= lien.quantite,
        }

    return {
        "slug": produit.slug,
        "name": produit.nom,
        "tagline": produit.accroche,
        "description": produit.description,
        "imageUrl": _image(request, vitrine.image_principale(produit)),
        "sku": variante.sku,
        "price": variante.montant,
        "currency": marche.devise,
        "available": variante.disponible > 0,
        "fixed": [composant(x) for x in liens if not x.optionnel],
        "options": [composant(x) for x in liens if x.optionnel],
        "choose": produit.nb_choix,
    }


def _liste(request, nature):
    marche = marche_actif()
    produits = vitrine.lire_compositions(list(vitrine.produits(marche, natures=(nature,))))
    fiches = [_fiche(request, p, marche) for p in produits]
    return JsonResponse({"items": [f for f in fiches if f]})


def _detail(request, slug, nature):
    marche = marche_actif()
    produit = vitrine.produits(marche, natures=(nature,)).filter(slug=slug).first()
    if produit:
        vitrine.lire_compositions([produit])
    fiche = _fiche(request, produit, marche) if produit else None
    if fiche is None:
        return None
    if nature == Nature.BOX:
        fiche["formulas"] = [_formule_json(f) for f in produit.formules.filter(actif=True)]
    return fiche


def _formule_json(f):
    return {
        "id": f.pk,
        "label": f.libelle,
        "period": f.periodicite,
        "months": f.mois,
        "reminderDays": f.rappel_jours,
    }


@require_GET
@cache_control(private=True, max_age=60)
def coffrets(request):
    return _liste(request, Nature.COFFRET)


@require_GET
@cache_control(private=True, max_age=60)
def coffret(request, slug):
    fiche = _detail(request, slug, Nature.COFFRET)
    return JsonResponse(fiche) if fiche else _erreur(404, "not_found")


@require_GET
@cache_control(private=True, max_age=60)
def boxes(request):
    return _liste(request, Nature.BOX)


@require_GET
@cache_control(private=True, max_age=60)
def box(request, slug):
    fiche = _detail(request, slug, Nature.BOX)
    return JsonResponse(fiche) if fiche else _erreur(404, "not_found")


@csrf_exempt
@never_cache
@require_http_methods(["POST"])
def box_valider(request, slug):
    """Validation du configurateur : exactement `choose` articles parmi les options, stock compris."""
    refus = limitation.verifier(request, "box_valider", jeton=True)
    if refus is not None:
        return refus
    marche = marche_actif()
    produit = Produit.objects.vendus(marche).filter(slug=slug, nature=Nature.BOX).first()
    donnees = _corps(request)
    if produit is None:
        return _erreur(404, "not_found")
    if donnees is None or not isinstance(donnees.get("selection"), list):
        return _erreur(422, "invalid_body")
    variante = produit.variantes.filter(actif=True, prix__marche=marche).order_by("ordre", "id").first()
    selection = [str(s).strip().upper() for s in donnees["selection"][:20]]
    try:
        besoins = commandes.besoins_de(variante, 1, selection)
    except commandes.CommandeRefusee as refus:
        return JsonResponse({"valid": False, "message": refus.message})
    from catalog.models import Variante

    if any(Variante.objects.get(pk=pk).disponible < unites for pk, unites in besoins.items()):
        return JsonResponse({"valid": False, "message": "Un des articles choisis n'est plus disponible."})
    return JsonResponse({"valid": True, "message": ""})


# --- Abonnements -----------------------------------------------------------------------------------------


def _abonnement_json(a, detail=False):
    # En Python : utilise les échéances préchargées par `liste_synchronisee`.
    ouverte = min(
        (e for e in a.echeances.all() if e.payee_le is None and e.annulee_le is None),
        key=lambda e: e.numero,
        default=None,
    )
    reglable_des = ouverte.date_echeance - timedelta(days=a.formule.rappel_jours) if ouverte else None
    corps = {
        "id": a.pk,
        "box": {"slug": a.formule.box.slug, "name": a.formule.box.nom},
        "formula": _formule_json(a.formule),
        "status": a.statut,
        "statusLabel": a.get_statut_display(),
        "nextDueDate": a.prochaine_echeance.isoformat() if a.prochaine_echeance else None,
        "payable": bool(ouverte) and reglable_des <= timezone.localdate(),
        "payableFrom": reglable_des.isoformat() if reglable_des else None,
        "selection": a.selection,
        "operator": a.operateur,
        "address": {
            "name": a.nom,
            "phone": a.telephone,
            "zone": a.zone.libelle,
            "area": a.quartier,
            "landmark": a.repere,
        },
        "canSuspend": a.statut == "actif",
        "canResume": a.statut == "suspendu",
        "canCancel": a.ouvert,
        "manualRenewal": True,
    }
    if detail:
        corps["installments"] = [
            {
                "number": e.numero,
                "dueDate": e.date_echeance.isoformat(),
                "paid": e.payee_le is not None,
                "cancelled": e.annulee_le is not None,
                "orderReference": e.commande.reference if e.commande else None,
            }
            for e in a.echeances.select_related("commande").order_by("numero")
        ]
    return corps


def _abonnement(request, pk):
    return Abonnement.objects.select_related("formule__box", "zone").filter(pk=pk, client=request.client_api).first()


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["GET", "POST"])
def abonnements(request):
    client = request.client_api
    if request.method == "GET":
        return JsonResponse({"items": [_abonnement_json(a) for a in bs.liste_synchronisee(client)]})
    donnees = _corps(request)
    if donnees is None:
        return _erreur(422, "invalid_body")
    formule = FormuleAbonnement.objects.select_related("box").filter(pk=_entier(donnees.get("formulaId"))).first()
    if formule is None:
        return _erreur(404, "formula_not_found")
    marche = marche_actif()
    if donnees.get("addressId"):
        adresse_client = client.adresses.select_related("zone").filter(pk=_entier(donnees.get("addressId"))).first()
        if adresse_client is None:
            return _erreur(404, "address_not_found")
        adresse = {
            "nom": adresse_client.nom_complet,
            "telephone": adresse_client.telephone,
            "zone": adresse_client.zone,
            "quartier": adresse_client.quartier,
            "repere": adresse_client.repere,
        }
    else:
        valeurs, erreurs = _valider_adresse({**(donnees.get("address") or {}), "label": "Abonnement"}, marche)
        if erreurs:
            return _erreur(422, "invalid_address", fields=sorted(erreurs), details=erreurs)
        adresse = {k: valeurs[k] for k in ("zone", "quartier", "repere")} | {
            "nom": valeurs["nom_complet"],
            "telephone": valeurs["telephone"],
        }
    selection = [str(s).strip().upper() for s in (donnees.get("selection") or [])][:20]
    try:
        abonnement, echeance = bs.souscrire(
            client,
            formule,
            selection,
            donnees.get("personalization") if isinstance(donnees.get("personalization"), dict) else {},
            adresse,
            str(donnees.get("operator", "")),
        )
    except bs.AbonnementRefuse as refus:
        return _erreur(409, "subscription_refused", message=str(refus))
    commande = echeance.commande
    tentative = paiements.tentative_active(commande) or commande.tentatives.first()
    if tentative is not None:
        paiements.initier(tentative)
        commande.refresh_from_db()
    return JsonResponse(
        {"subscription": _abonnement_json(abonnement, True), "order": representation(commande)}, status=201
    )


def _entier(valeur):
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return None


@never_cache
@jeton_requis
@require_http_methods(["GET"])
def abonnement(request, pk):
    a = _abonnement(request, pk)
    if a is None:
        return _erreur(404, "not_found")
    return JsonResponse(_abonnement_json(bs.synchroniser(a), True))


def _action(request, pk, fonction):
    a = _abonnement(request, pk)
    if a is None:
        return _erreur(404, "not_found")
    try:
        fonction(bs.synchroniser(a))  # état à jour d'après les paiements avant toute action
    except bs.AbonnementRefuse as refus:
        return _erreur(409, "subscription_refused", message=str(refus))
    return JsonResponse(_abonnement_json(_abonnement(request, pk), True))


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def suspendre(request, pk):
    return _action(request, pk, bs.suspendre)


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def reprendre(request, pk):
    return _action(request, pk, bs.reprendre)


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def resilier(request, pk):
    return _action(request, pk, bs.resilier)


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def payer(request, pk):
    """Règle l'échéance en cours : retourne la commande avec la page de paiement du prestataire."""
    a = _abonnement(request, pk)
    if a is None:
        return _erreur(404, "not_found")
    try:
        commande = bs.renouveler(a)
    except bs.AbonnementRefuse as refus:
        return _erreur(409, "subscription_refused", message=str(refus))
    if commande.statut_paiement != "paye":
        tentative = paiements.tentative_active(commande) or commande.tentatives.first()
        if tentative is not None:
            paiements.initier(tentative)
            commande.refresh_from_db()
    return JsonResponse(representation(commande))
