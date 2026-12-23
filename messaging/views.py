"""BEAUTY — contact (B107), messagerie client (B103, B104), notifications (B101, B102)."""

from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from core.pages import contexte_page
from core.reseau import ip_client
from customers import services as comptes
from customers.views import _page, connexion_requise
from orders.models import Commande

from . import services
from .models import Categorie, Conversation, Notification, PieceJointe, StatutConversation


def _fichiers(request):
    return request.FILES.getlist("pieces")


def _limite(request):
    ip, fenetre = ip_client(request), timedelta(hours=1)
    if comptes.limite_atteinte("msg-ouvrir", ip, settings.NEVARYS_MESSAGES_PAR_HEURE, fenetre):
        return True
    comptes.compter("msg-ouvrir", ip, fenetre)
    return False


def _fil(conversation):
    return conversation.messages.filter(interne=False).prefetch_related("pieces")


# --- Contact public (B107) --------------------------------------------------------------------------------------------


@never_cache
@require_http_methods(["GET", "POST"])
def contact(request):
    client = getattr(request, "client", None)
    erreur, champs = "", {}
    if request.method == "POST":
        champs = {k: request.POST.get(k, "") for k in ("nom", "email", "sujet", "texte")}
        if client:
            champs["nom"], champs["email"] = client.nom_affiche, client.email
        if _limite(request):
            erreur = _("Trop de messages envoyés. Réessayez dans une heure.")
        else:
            try:
                conversation, jeton = services.ouvrir(
                    client=client,
                    email=champs["email"],
                    nom=champs["nom"],
                    sujet=champs["sujet"],
                    texte=champs["texte"],
                    fichiers=_fichiers(request),
                )
            except services.MessagerieRefusee as refus:
                erreur = str(refus)
            else:
                if client:
                    return redirect("compte_conversation", pk=conversation.pk)
                return redirect("contact_suivi", jeton=jeton)
    return render(
        request,
        "messaging/contact.html",
        {**contexte_page(request), "erreur": erreur, "champs": champs, "titre_page": _("Nous contacter")},
        status=422 if erreur else 200,
    )


@never_cache
@require_http_methods(["GET", "POST"])
def contact_suivi(request, jeton):
    conversation = services.par_jeton(jeton)
    if conversation is None:
        raise Http404
    erreur = ""
    if request.method == "POST":
        try:
            if request.POST.get("action") == "noter":
                services.noter(conversation, int(request.POST.get("note", "0")), request.POST.get("commentaire", ""))
            else:
                services.repondre_client(conversation, request.POST.get("texte", ""), _fichiers(request))
            return redirect("contact_suivi", jeton=jeton)
        except (services.MessagerieRefusee, ValueError) as refus:
            erreur = str(refus) if isinstance(refus, services.MessagerieRefusee) else _("La note va de 1 à 5.")
    conversation.refresh_from_db()
    return render(
        request,
        "messaging/conversation.html",
        {
            **contexte_page(request),
            "conversation": conversation,
            "fil": _fil(conversation),
            "erreur": erreur,
            "invite": True,
            "base_gabarit": "storefront/base.html",
            "jeton": jeton,
            "peut_noter": conversation.statut in (StatutConversation.RESOLUE, StatutConversation.FERMEE)
            and not hasattr(conversation, "satisfaction"),
            "titre_page": conversation.sujet,
        },
        status=422 if erreur else 200,
    )


def _piece_reponse(piece):
    reponse = HttpResponse(services.contenu_piece(piece), content_type=piece.type_mime)
    reponse["Content-Disposition"] = f'attachment; filename="{piece.nom_original}"'
    reponse["X-Content-Type-Options"] = "nosniff"
    reponse["Cache-Control"] = "private, no-store"
    return reponse


def contact_piece(request, jeton, pk):
    conversation = services.par_jeton(jeton)
    if conversation is None:
        raise Http404
    piece = get_object_or_404(PieceJointe, pk=pk, message__conversation=conversation, message__interne=False)
    return _piece_reponse(piece)


# --- Messagerie du compte (B103, B104) --------------------------------------------------------------------------------


@connexion_requise
@require_http_methods(["GET"])
def messagerie(request):
    page = Paginator(Conversation.objects.filter(client=request.client), 15).get_page(request.GET.get("page"))
    return _page(
        request,
        "messaging/messagerie.html",
        {
            "page": page,
            "section": "messagerie",
            "titre_page": _("Messagerie"),
            "non_lus": services.non_lus(request.client),
        },
    )


@connexion_requise
@never_cache
@require_http_methods(["GET", "POST"])
def nouvelle(request):
    erreur, champs = "", {}
    commandes = list(Commande.objects.filter(client=request.client).order_by("-cree_le")[:20])
    if request.method == "POST":
        champs = {k: request.POST.get(k, "") for k in ("categorie", "sujet", "texte", "commande")}
        categorie = Categorie.TICKET if champs["categorie"] == "ticket" else Categorie.MESSAGE
        commande = next((c for c in commandes if c.reference == champs["commande"]), None)
        if categorie == Categorie.TICKET and commande is None:
            erreur = _("Choisissez la commande concernée.")
        elif _limite(request):
            erreur = _("Trop de messages envoyés. Réessayez dans une heure.")
        else:
            try:
                conversation, _jeton = services.ouvrir(
                    client=request.client,
                    email=request.client.email,
                    nom=request.client.nom_affiche,
                    sujet=champs["sujet"],
                    texte=champs["texte"],
                    categorie=categorie,
                    commande=commande,
                    fichiers=_fichiers(request),
                )
            except services.MessagerieRefusee as refus:
                erreur = str(refus)
            else:
                messages.success(request, _("Message envoyé. Nous répondons sous 24 heures ouvrées."))
                return redirect("compte_conversation", pk=conversation.pk)
    return _page(
        request,
        "messaging/nouvelle.html",
        {
            "section": "messagerie",
            "titre_page": _("Nouveau message"),
            "erreur": erreur,
            "champs": champs,
            "commandes": commandes,
        },
        statut=422 if erreur else 200,
    )


@connexion_requise
@never_cache
@require_http_methods(["GET", "POST"])
def conversation(request, pk):
    objet = get_object_or_404(Conversation, pk=pk, client=request.client)
    erreur = ""
    if request.method == "POST":
        try:
            if request.POST.get("action") == "noter":
                services.noter(objet, int(request.POST.get("note", "0")), request.POST.get("commentaire", ""))
            else:
                services.repondre_client(objet, request.POST.get("texte", ""), _fichiers(request))
            return redirect("compte_conversation", pk=pk)
        except (services.MessagerieRefusee, ValueError) as refus:
            erreur = str(refus) if isinstance(refus, services.MessagerieRefusee) else _("La note va de 1 à 5.")
    objet.refresh_from_db()
    fil = list(_fil(objet))
    services.marquer_lue(objet)
    return _page(
        request,
        "messaging/conversation.html",
        {
            "section": "messagerie",
            "conversation": objet,
            "fil": fil,
            "erreur": erreur,
            "invite": False,
            "base_gabarit": "customers/base_compte.html",
            "peut_noter": objet.statut in (StatutConversation.RESOLUE, StatutConversation.FERMEE)
            and not hasattr(objet, "satisfaction"),
            "titre_page": objet.sujet,
        },
        statut=422 if erreur else 200,
    )


@connexion_requise
def piece(request, pk):
    piece_obj = get_object_or_404(
        PieceJointe, pk=pk, message__conversation__client=request.client, message__interne=False
    )
    return _piece_reponse(piece_obj)


# --- Notifications (B101, B102) ---------------------------------------------------------------------------------------


@connexion_requise
@require_http_methods(["GET", "POST"])
def notifications(request):
    if request.method == "POST" and request.POST.get("action") == "tout_lire":
        Notification.objects.filter(client=request.client, lue_le__isnull=True).update(lue_le=timezone.now())
        return redirect("compte_notifications")
    page = Paginator(Notification.objects.filter(client=request.client), 20).get_page(request.GET.get("page"))
    return _page(
        request,
        "messaging/notifications.html",
        {
            "page": page,
            "section": "notifications",
            "titre_page": _("Notifications"),
            "nb_non_lues": Notification.objects.filter(client=request.client, lue_le__isnull=True).count(),
        },
    )


@connexion_requise
@require_http_methods(["GET"])
def notification(request, pk):
    objet = get_object_or_404(Notification, pk=pk, client=request.client)
    if objet.lue_le is None:
        objet.lue_le = timezone.now()
        objet.save(update_fields=["lue_le"])
    return _page(
        request, "messaging/notification.html", {"n": objet, "section": "notifications", "titre_page": objet.titre}
    )
