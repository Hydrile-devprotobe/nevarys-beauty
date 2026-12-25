"""API mobile v1 — panier et commandes : devis serveur (promotions, carte cadeau, paiement mixte), historique et
suivi des commandes du titulaire du jeton, annulation, retour/échange, demande de remboursement, avis, justificatif.

Le serveur reste seul juge des prix, du stock, des remises et des soldes : le devis est indicatif et le paiement
revérifie tout (409 si le total a changé). Jamais de donnée d'un autre client : tout part de `request.client_api`."""

from django.http import HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from catalog.models import Prix, Statut, Variante, ZoneLivraison, marche_actif
from customers import limitation
from customers.api import _corps, _erreur, jeton_requis
from entreprise.services import profil_public
from giftcards import services as cartes
from orders import apres_vente as av
from orders import pdf
from orders import services as commandes
from orders.models import Commande, StatutPaiement, TypeSAV
from promotions import services as promos
from reviews import services as avis_services

STATUT_PAIEMENT = {
    "en_attente": "pending",
    "paye": "paid",
    "echoue": "failed",
    "expire": "expired",
    "a_verifier": "review",
}


def _iso(d):
    return d.isoformat() if d else None


# --- Devis du panier -----------------------------------------------------------------------------------------


def _lire_lignes(donnees):
    brut = donnees.get("lines")
    if not isinstance(brut, list) or not 1 <= len(brut) <= 30:
        return None
    sortie = []
    for ligne in brut:
        if not isinstance(ligne, dict):
            return None
        try:
            quantite = int(ligne["quantity"])
            sku = str(ligne["sku"]).strip().upper()
        except (KeyError, TypeError, ValueError):
            return None
        selection = ligne.get("selection") or []
        if not isinstance(selection, list):
            return None
        sortie.append(
            {
                "sku": sku,
                "quantite": quantite,
                "selection": tuple(str(s).strip().upper() for s in selection[:20]),
                "personnalisation": ligne.get("personalization")
                if isinstance(ligne.get("personalization"), dict)
                else {},
            }
        )
    return sortie


@csrf_exempt
@never_cache
@require_http_methods(["POST"])
def devis(request):
    """Calcul serveur du panier : lignes, remises, carte cadeau, livraison, total. N'écrit rien."""
    refus = limitation.verifier(request, "devis", jeton=True)
    if refus is not None:
        return refus
    donnees = _corps(request)
    marche = marche_actif()
    if donnees is None or marche is None:
        return _erreur(422, "invalid_body")
    demandes = _lire_lignes(donnees)
    if demandes is None:
        return _erreur(422, "invalid_body", fields=["lines"])
    zone_choisie = ZoneLivraison.objects.livrables(marche).filter(slug=str(donnees.get("zoneId", ""))).first()
    skus = {d["sku"] for d in demandes}
    variantes = {v.sku: v for v in Variante.objects.filter(sku__in=skus).select_related("produit__categorie")}
    prix = dict(
        Prix.objects.filter(variante__in=variantes.values(), marche=marche).values_list("variante_id", "montant")
    )
    lignes, vendables, sous_total, bloquant = [], [], 0, False
    for d in demandes:
        v = variantes.get(d["sku"])
        entree = {"sku": d["sku"], "quantity": d["quantite"], "error": None}
        if v is None or not v.actif or v.produit.statut != Statut.PUBLIE or v.pk not in prix:
            entree.update(unitPrice=0, total=0, available=False, error="unavailable")
            bloquant = True
        else:
            unitaire = prix[v.pk]
            total = unitaire * d["quantite"]
            try:
                besoins = commandes.besoins_de(v, d["quantite"], d["selection"])
                manque = any(Variante.objects.get(pk=pk).disponible < unites for pk, unites in besoins.items())
                erreur = "insufficient_stock" if manque else None
                if zone_choisie is not None and not erreur:
                    concernes = [v.produit, *(Variante.objects.get(pk=pk).produit for pk in besoins if pk != v.pk)]
                    for produit in concernes:
                        autorisees = list(produit.zones_autorisees.values_list("pk", flat=True))
                        if autorisees and zone_choisie.pk not in autorisees:
                            erreur = "zone_not_allowed"
            except commandes.CommandeRefusee as refus:
                erreur = refus.champs.get("lignes") or refus.code
            if not 1 <= d["quantite"] <= commandes.QUANTITE_MAX:
                erreur, total = "invalid_quantity", 0  # jamais un montant négatif ou démesuré
            entree.update(
                productSlug=v.produit.slug,
                name=v.produit.nom,
                label=v.libelle,
                unitPrice=unitaire,
                total=total,
                available=erreur is None,
                error=erreur,
                maxQuantity=commandes.QUANTITE_MAX,
            )
            if erreur:
                bloquant = True
            else:
                sous_total += total
                vendables.append({"variante": v, "total": total})
        lignes.append(entree)
    email = str(donnees.get("email", ""))[:120]
    evaluation = promos.evaluer(vendables, str(donnees.get("promoCode", "")), email)
    zone = zone_choisie
    frais = zone.frais if zone else None
    net = sous_total - evaluation.remise
    carte_code = str(donnees.get("giftCardCode", "")).strip()
    carte_montant, carte_erreur, carte_solde = 0, "", 0
    if carte_code:
        carte, carte_montant, carte_erreur = cartes.evaluer(carte_code, net + (frais or 0))
        carte_solde = carte.solde if carte and not carte_erreur else 0
    total = max(0, net + (frais or 0) - carte_montant)
    return JsonResponse(
        {
            "currency": marche.devise,
            "lines": lignes,
            "subtotal": sous_total,
            "discount": evaluation.remise,
            "promotions": [{"name": p.nom, "amount": m} for p, m in evaluation.appliquees],
            "promoError": str(evaluation.erreur_code) if evaluation.erreur_code else None,
            "deliveryFee": frais,
            "deliveryDelay": zone.delai if zone else None,
            "giftCard": {"applied": carte_montant, "balance": carte_solde, "error": str(carte_erreur) or None}
            if carte_code
            else None,
            "total": total,
            "paidInFull": bool(sous_total) and zone is not None and total == 0,
            "blocking": bloquant or not vendables,
        }
    )


# --- Commandes du client ------------------------------------------------------------------------------------


def _resume(c):
    return {
        "reference": c.reference,
        "date": _iso(c.cree_le),
        "status": STATUT_PAIEMENT[c.statut_paiement],
        "fulfillment": c.statut_logistique,
        "cancelled": bool(c.annulee_le),
        "total": c.total,
        "currency": c.devise,
        "itemCount": sum(lg.quantite for lg in c.lignes.all()),
        "digital": c.numerique,
    }


def _evenements(c):
    return [{"type": e.type, "label": e.libelle, "date": _iso(e.cree_le)} for e in c.evenements.order_by("cree_le")]


def _lien_paiement(c):
    """Page de paiement du prestataire tant que le paiement peut reprendre (commande en attente seulement)."""
    from payments import services as paiements

    if c.statut_paiement != StatutPaiement.EN_ATTENTE or c.annulee_le:
        return None
    tentative = paiements.tentative_active(c)
    return tentative.url_paiement if tentative is not None and tentative.url_paiement else None


def _detail(c):
    peut_annuler, raison_annulation = av.peut_annuler(c)
    peut_retour, raison_retour = av.retour_possible(c)
    etat = {ligne.pk: (avis, peut) for ligne, avis, peut in avis_services.etat_des_lignes(c)}
    retournables = {ligne.sku: reste for ligne, reste in av.lignes_retournables(c)} if peut_retour else {}
    return {
        **_resume(c),
        "delivery": {
            "name": c.nom,
            "phone": c.telephone,
            "zone": c.zone_libelle,
            "area": c.quartier,
            "landmark": c.repere,
            "fee": c.frais_livraison,
            "delay": c.zone.delai or None,
            "carrier": c.transporteur or None,
            "trackingNumber": c.numero_suivi or None,
            "shippedAt": _iso(c.expediee_le),
            "deliveredAt": _iso(c.livree_le),
        },
        "amounts": {
            "subtotal": c.sous_total,
            "discount": c.remise,
            "promoCode": c.code_promo or None,
            "deliveryFee": c.frais_livraison,
            "giftCard": c.carte_cadeau,
            "paidByMobileMoney": c.total,
            "taxIncluded": c.taxes_incluses,
        },
        "paymentOperator": c.operateur,
        "lines": [
            {
                "sku": lg.sku,
                "name": lg.produit_nom,
                "label": lg.variante_libelle,
                "quantity": lg.quantite,
                "unitPrice": lg.prix_unitaire,
                "total": lg.total,
                "selection": lg.selection,
                "personalization": lg.personnalisation or None,
                "returnableQuantity": retournables.get(lg.sku, 0),
                "review": (
                    {"rating": etat[lg.pk][0].note, "status": etat[lg.pk][0].statut} if etat[lg.pk][0] else None
                ),
                "canReview": bool(etat[lg.pk][1]),
            }
            for lg in c.lignes.all()
        ],
        "timeline": _evenements(c),
        "canCancel": peut_annuler,
        "cancelReason": None if peut_annuler else str(raison_annulation),
        "canReturn": peut_retour,
        "returnReason": None if peut_retour else str(raison_retour),
        "refundDue": av.remboursement_du(c),
        "refunds": [
            {"amount": r.montant, "status": r.statut, "date": _iso(r.cree_le), "mode": r.mode}
            for r in c.remboursements.all()
        ],
        "requests": [
            {
                "number": d.numero,
                "type": d.type,
                "status": d.statut,
                "date": _iso(d.cree_le),
                "resolution": d.resolution,
            }
            for d in c.demandes_sav.all()
        ],
        "giftCards": [
            {"reference": k.reference, "balance": k.solde, "codeEnd": k.code_fin}
            for k in c.cartes_vendues.filter(statut="active")
        ]
        if c.numerique
        else [],
        "receiptAvailable": c.statut_paiement == StatutPaiement.PAYE,
        "paymentUrl": _lien_paiement(c),
        "returnReasons": [{"code": code, "label": str(libelle)} for code, libelle in av.MOTIFS_RETOUR],
    }


def _commande_du_client(request, reference):
    return (
        Commande.objects.filter(client=request.client_api, reference=reference)
        .select_related("zone")
        .prefetch_related("lignes", "evenements")
        .first()
    )


@never_cache
@jeton_requis
@require_http_methods(["GET"])
def liste(request):
    qs = Commande.objects.filter(client=request.client_api).prefetch_related("lignes").order_by("-cree_le")
    curseur = request.GET.get("before")
    if curseur:
        reference = Commande.objects.filter(client=request.client_api, reference=curseur).first()
        if reference:
            qs = qs.filter(cree_le__lt=reference.cree_le)
    morceau = list(qs[:21])
    return JsonResponse({"items": [_resume(c) for c in morceau[:20]], "hasMore": len(morceau) > 20})


@never_cache
@jeton_requis
@require_http_methods(["GET"])
def detail(request, reference):
    c = _commande_du_client(request, reference)
    if c is None:
        return _erreur(404, "not_found")
    return JsonResponse(_detail(c))


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def annuler(request, reference):
    c = _commande_du_client(request, reference)
    if c is None:
        return _erreur(404, "not_found")
    donnees = _corps(request) or {}
    try:
        av.annuler(c, par="client", motif=str(donnees.get("reason", "")))
    except av.ApresVenteRefuse as refus:
        return _erreur(409, "not_cancellable", message=str(refus))
    c.refresh_from_db()
    return JsonResponse(_detail(c))


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def retour(request, reference):
    """Retour ou échange : {type: "retour"|"echange", message, items: [{sku, quantity, reason, wish?}]}."""
    c = _commande_du_client(request, reference)
    if c is None:
        return _erreur(404, "not_found")
    donnees = _corps(request)
    if donnees is None or not isinstance(donnees.get("items"), list):
        return _erreur(422, "invalid_body")
    choix = {}
    for article in donnees["items"][:30]:
        if not isinstance(article, dict):
            return _erreur(422, "invalid_body")
        try:
            quantite = int(article.get("quantity") or 0)
        except (TypeError, ValueError):
            return _erreur(422, "invalid_body")
        choix[str(article.get("sku", "")).upper()] = {
            "quantite": quantite,
            "motif": article.get("reason"),
            "souhait": str(article.get("wish", "")).upper(),
        }
    try:
        demande = av.deposer_retour(
            c, str(donnees.get("type", "")), choix, str(donnees.get("message", "")), request.client_api
        )
    except av.ApresVenteRefuse as refus:
        return _erreur(409, "not_returnable", message=str(refus))
    return JsonResponse({"number": demande.numero, "type": demande.type, "status": demande.statut}, status=201)


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def demande_remboursement(request, reference):
    c = _commande_du_client(request, reference)
    if c is None:
        return _erreur(404, "not_found")
    donnees = _corps(request) or {}
    try:
        demande = av.deposer_remboursement(c, str(donnees.get("message", "")), request.client_api)
    except av.ApresVenteRefuse as refus:
        return _erreur(409, "not_refundable", message=str(refus))
    return JsonResponse({"number": demande.numero, "type": TypeSAV.REMBOURSEMENT, "status": demande.statut}, status=201)


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def avis(request, reference):
    """Avis sur un article livré : {sku, rating, title?, text?}. Un seul avis par ligne, modéré avant publication."""
    c = _commande_du_client(request, reference)
    if c is None:
        return _erreur(404, "not_found")
    donnees = _corps(request)
    if donnees is None:
        return _erreur(422, "invalid_body")
    ligne = next(
        (lg for lg in c.lignes.select_related("variante__produit") if lg.sku == str(donnees.get("sku", "")).upper()),
        None,
    )
    if ligne is None:
        return _erreur(404, "not_found")
    try:
        note = int(donnees.get("rating"))
        depose = avis_services.deposer(
            ligne, note, str(donnees.get("title", "")), str(donnees.get("text", "")), request.client_api
        )
    except (TypeError, ValueError):
        return _erreur(422, "invalid_rating", fields=["rating"])
    except avis_services.AvisRefuse as refus:
        return _erreur(409, "review_refused", message=str(refus))
    return JsonResponse({"rating": depose.note, "status": depose.statut}, status=201)


@never_cache
@jeton_requis
@require_http_methods(["GET"])
def justificatif(request, reference):
    c = _commande_du_client(request, reference)
    if c is None or c.statut_paiement != StatutPaiement.PAYE:
        return _erreur(404, "not_found")
    reponse = HttpResponse(pdf.justificatif(c, profil_public()), content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="justificatif-{c.reference}.pdf"'
    reponse["Cache-Control"] = "private, no-store"
    return reponse
