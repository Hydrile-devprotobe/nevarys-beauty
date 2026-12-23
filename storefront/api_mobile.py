"""API de l'application mobile (D18/L8), version 1. Jeton client uniquement : l'identité vient du jeton, jamais du
corps ni de l'URL. Disponible ne veut pas dire « interface mobile terminée » : le registre distingue les deux.
Réponses en camelCase, montants en FCFA entiers, dates ISO 8601."""

from datetime import timedelta

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from contents import services as contenus
from contents.models import QuestionFAQ, TypeContenu
from core.reseau import ip_client
from customers import services as comptes
from customers.api import _corps, _erreur, jeton_requis
from giftcards import services as cartes
from giftcards.models import CarteCadeau, StatutCarte
from loyalty import parrainage as parrainages
from loyalty import services as fidelite
from loyalty.models import Niveau, ParametresFidelite, Recompense, TransactionPoints
from messaging import services as messagerie
from messaging.models import Categorie, Conversation, Notification
from promotions import services as promos


def _iso(d):
    return d.isoformat() if d else None


# --- Fidélité et parrainage ---


@never_cache
@jeton_requis
@require_http_methods(["GET"])
def fidelite_resume(request):
    client, p = request.client_api, ParametresFidelite.charger()
    solde = fidelite.solde(client)
    prog = fidelite.progression(client)
    bientot, echeance = fidelite.expire_bientot(client)
    return JsonResponse(
        {
            "open": p.actif,
            "balance": solde,
            "balanceValue": solde * p.valeur_point,
            "level": {
                "key": prog["niveau"],
                "label": str(prog["libelle"]),
                "spent12m": prog["montant"],
                "next": prog["suivant"] or None,
                "remaining": prog["reste"],
                "progress": prog["pourcentage"],
            },
            "levels": [
                {"key": n, "label": str(Niveau(n).label), "threshold": p.seuil(n), "current": n == prog["niveau"]}
                for n in (Niveau.ESSENTIEL, Niveau.SILVER, Niveau.GOLD, Niveau.PLATINUM)
            ],
            "expiringSoon": {"points": bientot, "date": _iso(echeance)},
            "rules": {
                "fcfaPerPoint": p.fcfa_par_point,
                "pointValue": p.valeur_point,
                "validityMonths": p.validite_mois,
                "minimumRedeem": p.conversion_minimum,
            },
            "rewards": [
                {"id": r.pk, "name": r.nom, "cost": r.cout_points, "value": r.valeur_fcfa, "minLevel": r.niveau_minimum}
                for r in Recompense.objects.filter(actif=True)
            ],
            "history": [
                {"type": t.type, "points": t.points, "note": t.motif, "date": _iso(t.cree_le)}
                for t in TransactionPoints.objects.filter(client=client)[:20]
            ],
        }
    )


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def fidelite_echange(request):
    donnees = _corps(request)
    if donnees is None:
        return _erreur(422, "invalid_body")
    try:
        if isinstance(donnees.get("rewardId"), int):
            ligne = fidelite.echanger(request.client_api, 0, recompense=Recompense.objects.get(pk=donnees["rewardId"]))
        elif isinstance(donnees.get("points"), int) and not isinstance(donnees.get("points"), bool):
            ligne = fidelite.echanger(request.client_api, donnees["points"])
        else:
            return _erreur(422, "invalid_body")
    except Recompense.DoesNotExist:
        return _erreur(404, "not_found")
    except fidelite.FideliteRefusee as refus:
        return _erreur(409, "refused", message=str(refus))
    bon = ligne.promotion
    return JsonResponse({"code": bon.code, "value": bon.valeur, "expiresAt": _iso(bon.fin)}, status=201)


@never_cache
@jeton_requis
@require_http_methods(["GET"])
def parrainage_resume(request):
    client, p = request.client_api, ParametresFidelite.charger()
    code = parrainages.code_de(client)
    r = parrainages.resume(client)
    return JsonResponse(
        {
            "open": p.parrainage_actif,
            "code": code,
            "link": f"{settings.NEVARYS_BEAUTY_URL}/parrainage/{code}/",
            "reward": {"sponsor": p.points_parrain, "referee": p.points_filleul, "maxPerYear": p.parrainage_max_an},
            "stats": {
                "invited": r["invites"],
                "converted": r["convertis"],
                "pending": r["en_attente"],
                "pointsEarned": r["points_gagnes"],
                "remainingThisYear": r["restantes"],
            },
        }
    )


# --- Cartes cadeaux ---


def _carte(c):
    return {
        "reference": c.reference,
        "status": c.statut,
        "balance": c.solde,
        "initial": c.montant_initial,
        "expiresAt": _iso(c.expire_le),
        "codeEnd": c.code_fin,
    }


@never_cache
@jeton_requis
@require_http_methods(["GET"])
def cartes_liste(request):
    qs = CarteCadeau.objects.filter(proprietaire=request.client_api).exclude(statut=StatutCarte.EN_ATTENTE)
    return JsonResponse({"cards": [_carte(c) for c in qs], "amounts": cartes.montants_proposes()})


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["POST"])
def cartes_ajouter(request):
    donnees = _corps(request)
    if donnees is None or not isinstance(donnees.get("code"), str):
        return _erreur(422, "invalid_body")
    ip, fenetre = ip_client(request), timedelta(hours=1)
    if comptes.limite_atteinte("carte-code", ip, settings.NEVARYS_CARTE_ESSAIS_CODE, fenetre):
        return _erreur(429, "too_many_attempts")
    comptes.compter("carte-code", ip, fenetre)
    try:
        carte = cartes.rattacher(request.client_api, donnees["code"][:30])
    except cartes.CarteRefusee as refus:
        return _erreur(409, "refused", message=str(refus))
    return JsonResponse(_carte(carte), status=201)


# --- Notifications ---


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["GET", "POST"])
def notifications(request):
    client = request.client_api
    if request.method == "POST":  # tout marquer comme lu
        Notification.objects.filter(client=client, lue_le__isnull=True).update(lue_le=timezone.now())
        return HttpResponse(status=204)
    qs = Notification.objects.filter(client=client)[:50]
    return JsonResponse(
        {
            "unread": Notification.objects.filter(client=client, lue_le__isnull=True).count(),
            "items": [
                {
                    "id": n.pk,
                    "type": n.type,
                    "title": n.titre,
                    "text": n.texte,
                    "link": n.lien,
                    "read": n.lue_le is not None,
                    "date": _iso(n.cree_le),
                }
                for n in qs
            ],
        }
    )


# --- Messagerie ---


def _conv(c):
    return {"id": c.pk, "subject": c.sujet, "category": c.categorie, "status": c.statut, "updatedAt": _iso(c.maj_le)}


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["GET", "POST"])
def messages_liste(request):
    client = request.client_api
    if request.method == "GET":
        return JsonResponse(
            {
                "conversations": [_conv(c) for c in Conversation.objects.filter(client=client)[:50]],
                "unread": messagerie.non_lus(client),
            }
        )
    donnees = _corps(request)
    if donnees is None or not isinstance(donnees.get("subject"), str) or not isinstance(donnees.get("text"), str):
        return _erreur(422, "invalid_body")
    ip, fenetre = ip_client(request), timedelta(hours=1)
    if comptes.limite_atteinte("msg-ouvrir", ip, settings.NEVARYS_MESSAGES_PAR_HEURE, fenetre):
        return _erreur(429, "too_many_attempts")
    comptes.compter("msg-ouvrir", ip, fenetre)
    try:
        conv, _j = messagerie.ouvrir(
            client=client,
            email=client.email,
            nom=client.nom_affiche,
            sujet=donnees["subject"],
            texte=donnees["text"],
            categorie=Categorie.MESSAGE,
        )
    except messagerie.MessagerieRefusee as refus:
        return _erreur(422, "invalid", message=str(refus))
    return JsonResponse(_conv(conv), status=201)


@csrf_exempt
@never_cache
@jeton_requis
@require_http_methods(["GET", "POST"])
def message_detail(request, pk):
    try:
        conv = Conversation.objects.get(pk=pk, client=request.client_api)
    except Conversation.DoesNotExist:
        return _erreur(404, "not_found")
    if request.method == "POST":
        donnees = _corps(request)
        if donnees is None or not isinstance(donnees.get("text"), str):
            return _erreur(422, "invalid_body")
        try:
            messagerie.repondre_client(conv, donnees["text"])
        except messagerie.MessagerieRefusee as refus:
            return _erreur(409, "refused", message=str(refus))
        conv.refresh_from_db()
    messagerie.marquer_lue(conv)
    fil = conv.messages.filter(interne=False)
    return JsonResponse(
        {**_conv(conv), "messages": [{"from": m.auteur, "text": m.texte, "date": _iso(m.cree_le)} for m in fil]}
    )


# --- Public : promotions et contenus ---


@never_cache
@require_http_methods(["GET"])
def promotions_publiques(request):
    return JsonResponse(
        {
            "promotions": [
                {
                    "slug": p.slug,
                    "name": p.nom,
                    "description": p.description,
                    "type": p.type,
                    "discount": p.libelle_remise,
                    "endsAt": _iso(p.fin),
                    "code": p.code if p.afficher_code else None,
                }
                for p in promos.publiques()[:50]
            ]
        }
    )


@never_cache
@require_http_methods(["GET"])
def faq_publique(request):
    return JsonResponse(
        {
            "items": [
                {"category": q.categorie, "question": q.question, "answer": q.reponse}
                for q in QuestionFAQ.objects.filter(publiee=True)
            ]
        }
    )


@never_cache
@require_http_methods(["GET"])
def article_detail(request, slug):
    """Article ou tutoriel publié : texte et visuel. La vidéo se lit sur le site (droits vérifiés)."""
    from contents.models import Contenu
    from storefront.api_catalogue import _image

    contenu = Contenu.objects.select_related("visuel").filter(slug=slug).first()
    if contenu is None or not contenu.visible or contenu.type == TypeContenu.PAGE:
        return _erreur(404, "not_found")
    return JsonResponse(
        {
            "slug": contenu.slug,
            "type": contenu.type,
            "title": contenu.titre,
            "summary": contenu.chapo,
            "body": contenu.corps,
            "imageUrl": _image(request, contenu.visuel, 960),
            "publishedAt": _iso(contenu.publie_le),
            "hasVideo": bool(contenu.video_cle),
            "webPath": f"/conseils/{contenu.slug}/",
        }
    )


@never_cache
@require_http_methods(["GET"])
def articles_publics(request):
    return JsonResponse(
        {
            "items": [
                {
                    "slug": c.slug,
                    "type": c.type,
                    "title": c.titre,
                    "summary": c.chapo,
                    "publishedAt": _iso(c.publie_le),
                }
                for c in contenus.visibles().exclude(type=TypeContenu.PAGE)[:30]
            ]
        }
    )
