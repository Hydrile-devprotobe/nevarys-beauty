"""Messagerie (D10) : ouverture, réponses, pièces jointes validées, échéance de 24 h ouvrées, satisfaction,
notifications internes. Rien n'est envoyé hors de BEAUTY (aucun prestataire e-mail ou push activé)."""

import hashlib
import io
import secrets
import uuid
from datetime import UTC, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from customers.models import Client
from operations.models import AuditEvent, journaliser

from .models import (
    CampagneNotification,
    Categorie,
    Conversation,
    Message,
    Notification,
    ParametresNotifications,
    PieceJointe,
    Satisfaction,
    StatutConversation,
    TypeNotification,
)

DOUALA = ZoneInfo("Africa/Douala")
TYPES_AUTORISES = {"jpeg": "image/jpeg", "png": "image/png", "pdf": "application/pdf"}
MOTIFS_ACTIFS_PDF = (b"/JavaScript", b"/JS", b"/Launch", b"/OpenAction", b"/EmbeddedFile", b"/RichMedia")


class MessagerieRefusee(Exception):
    pass


# --- Délai de réponse : 24 heures ouvrées = un jour ouvré (lundi à vendredi, heure de Douala) -------------------------


def echeance(depuis=None):
    depuis = (depuis or timezone.now()).astimezone(DOUALA)
    cible = depuis + timedelta(days=1)
    while cible.weekday() >= 5:  # samedi, dimanche
        cible += timedelta(days=1)
    if depuis.weekday() >= 5:  # reçu le week-end : le délai court à partir du lundi, même heure
        while depuis.weekday() >= 5:
            depuis += timedelta(days=1)
        cible = depuis + timedelta(days=1)
        while cible.weekday() >= 5:
            cible += timedelta(days=1)
    return cible.astimezone(UTC)


def en_retard(conversation, maintenant=None):
    return bool(
        conversation.echeance_reponse
        and conversation.statut == StatutConversation.OUVERTE
        and conversation.echeance_reponse < (maintenant or timezone.now())
    )


# --- Pièces jointes ---------------------------------------------------------------------------------------------------


def valider_fichier(fichier):
    """Retourne (type, octets). Contrôle serveur : taille, signature (magic bytes), image réellement décodable,
    PDF sans contenu actif. Le nom et le type annoncés par le navigateur ne sont jamais crus."""
    if fichier.size > settings.NEVARYS_PIECE_MAX_OCTETS:
        raise MessagerieRefusee(_("Fichier trop lourd : 5 Mo au maximum."))
    contenu = fichier.read()
    fichier.seek(0)
    if contenu.startswith(b"\xff\xd8\xff"):
        type_ = "jpeg"
    elif contenu.startswith(b"\x89PNG\r\n\x1a\n"):
        type_ = "png"
    elif contenu.startswith(b"%PDF-"):
        type_ = "pdf"
    else:
        raise MessagerieRefusee(_("Format refusé : JPEG, PNG ou PDF uniquement."))
    if type_ in ("jpeg", "png"):
        from PIL import Image

        try:
            image = Image.open(io.BytesIO(contenu))
            image.verify()
        except Exception as exc:  # noqa: BLE001 — toute anomalie de décodage : fichier refusé
            raise MessagerieRefusee(_("Image illisible ou corrompue.")) from exc
    elif any(motif in contenu for motif in MOTIFS_ACTIFS_PDF):
        raise MessagerieRefusee(_("PDF refusé : il contient du contenu actif."))
    return type_, contenu


def _enregistrer_pieces(message, fichiers):
    fichiers = [f for f in (fichiers or []) if f]
    if len(fichiers) > settings.NEVARYS_PIECES_MAX_PAR_MESSAGE:
        raise MessagerieRefusee(
            _("%(n)d pièces jointes au maximum par message.") % {"n": settings.NEVARYS_PIECES_MAX_PAR_MESSAGE}
        )
    valides = [(f, *valider_fichier(f)) for f in fichiers]  # tout est validé avant la moindre écriture
    racine = settings.NEVARYS_PIECES_ROOT
    racine.mkdir(parents=True, exist_ok=True)
    for fichier, type_, contenu in valides:
        cle = uuid.uuid4().hex
        (racine / cle).write_bytes(contenu)
        PieceJointe.objects.create(
            message=message,
            cle=cle,
            nom_original="".join(c for c in (fichier.name or "piece") if c.isalnum() or c in "._- ")[:120] or "piece",
            type_mime=TYPES_AUTORISES[type_],
            taille=len(contenu),
        )


def contenu_piece(piece):
    return (settings.NEVARYS_PIECES_ROOT / piece.cle).read_bytes()


# --- Conversations ----------------------------------------------------------------------------------------------------


def _texte(texte):
    texte = (texte or "").strip()
    if len(texte) < 2:
        raise MessagerieRefusee(_("Écrivez votre message."))
    return texte[:2000]


@transaction.atomic
def ouvrir(*, client, email, nom, sujet, texte, categorie=Categorie.MESSAGE, commande=None, fichiers=()):
    """Crée la conversation et son premier message. Retourne (conversation, jeton|None) : le jeton ne sert qu'aux
    visiteurs sans compte (lien privé vers leur conversation)."""
    sujet = " ".join((sujet or "").split())[:120]
    if len(sujet) < 3:
        raise MessagerieRefusee(_("Indiquez le sujet de votre demande."))
    email = (email or "").strip().lower()
    nom = " ".join((nom or "").split())[:96]
    if "@" not in email or len(nom) < 2:
        raise MessagerieRefusee(_("Indiquez votre nom et une adresse e-mail valide."))
    jeton = None if client else secrets.token_urlsafe(24)
    conversation = Conversation.objects.create(
        client=client,
        email=email,
        nom=nom,
        categorie=categorie,
        sujet=sujet,
        commande=commande,
        jeton_empreinte=hashlib.sha256(jeton.encode()).hexdigest() if jeton else None,
        echeance_reponse=echeance(),
    )
    message = Message.objects.create(conversation=conversation, auteur="client", texte=_texte(texte))
    _enregistrer_pieces(message, fichiers)
    journaliser(AuditEvent.Action.MESSAGERIE, cible=conversation, evenement="ouverte", categorie=categorie)
    return conversation, jeton


def par_jeton(jeton):
    if not jeton or len(jeton) > 64:
        return None
    return Conversation.objects.filter(jeton_empreinte=hashlib.sha256(jeton.encode()).hexdigest()).first()


@transaction.atomic
def repondre_client(conversation, texte, fichiers=()):
    conversation = Conversation.objects.select_for_update().get(pk=conversation.pk)
    if conversation.statut == StatutConversation.FERMEE:
        raise MessagerieRefusee(_("Cette conversation est fermée. Ouvrez-en une nouvelle."))
    message = Message.objects.create(conversation=conversation, auteur="client", texte=_texte(texte))
    _enregistrer_pieces(message, fichiers)
    conversation.statut = StatutConversation.OUVERTE  # une réponse rouvre une conversation résolue
    conversation.echeance_reponse = echeance()
    conversation.save(update_fields=["statut", "echeance_reponse", "maj_le"])
    return message


@transaction.atomic
def repondre_equipe(conversation, utilisateur, texte, fichiers=(), interne=False):
    conversation = Conversation.objects.select_for_update().get(pk=conversation.pk)
    message = Message.objects.create(
        conversation=conversation, auteur="equipe", utilisateur=utilisateur, texte=_texte(texte), interne=interne
    )
    _enregistrer_pieces(message, fichiers)
    if interne:
        return message
    maintenant = timezone.now()
    conversation.statut = StatutConversation.ATTENTE_CLIENT
    conversation.echeance_reponse = None
    if conversation.premiere_reponse_le is None:
        conversation.premiere_reponse_le = maintenant
    if conversation.assignee_id is None:
        conversation.assignee = utilisateur
    conversation.save(update_fields=["statut", "echeance_reponse", "premiere_reponse_le", "assignee", "maj_le"])
    if conversation.client_id:
        notifier(
            conversation.client,
            TypeNotification.MESSAGERIE,
            _("Réponse à votre demande"),
            conversation.sujet,
            f"/compte/messagerie/{conversation.pk}/",
            cle=f"msg:{message.pk}",
        )
    journaliser(AuditEvent.Action.MESSAGERIE, acteur=utilisateur, cible=conversation, evenement="reponse")
    return message


@transaction.atomic
def changer_statut(conversation, statut, utilisateur):
    if statut not in (StatutConversation.OUVERTE, StatutConversation.RESOLUE, StatutConversation.FERMEE):
        raise MessagerieRefusee(_("État inconnu."))
    conversation = Conversation.objects.select_for_update().get(pk=conversation.pk)
    conversation.statut = statut
    conversation.echeance_reponse = echeance() if statut == StatutConversation.OUVERTE else None
    conversation.save(update_fields=["statut", "echeance_reponse", "maj_le"])
    journaliser(AuditEvent.Action.MESSAGERIE, acteur=utilisateur, cible=conversation, evenement=f"statut_{statut}")


def noter(conversation, note, commentaire=""):
    """Satisfaction : une seule note, seulement quand la conversation est résolue ou fermée."""
    if conversation.statut not in (StatutConversation.RESOLUE, StatutConversation.FERMEE):
        raise MessagerieRefusee(_("Vous pourrez noter la réponse une fois la demande résolue."))
    if not 1 <= note <= 5:
        raise MessagerieRefusee(_("La note va de 1 à 5."))
    try:
        with transaction.atomic():
            return Satisfaction.objects.create(
                conversation=conversation, note=note, commentaire=(commentaire or "").strip()[:500]
            )
    except IntegrityError as exc:
        raise MessagerieRefusee(_("Merci, vous avez déjà donné votre avis.")) from exc


def marquer_lue(conversation):
    conversation.messages.filter(auteur="equipe", interne=False, lu_client_le__isnull=True).update(
        lu_client_le=timezone.now()
    )


def non_lus(client):
    return Message.objects.filter(
        conversation__client=client, auteur="equipe", interne=False, lu_client_le__isnull=True
    ).count()


# --- Notifications internes ---


def _actif(type_):
    p = ParametresNotifications.charger()
    return {
        TypeNotification.COMMANDE: p.commandes_actives,
        TypeNotification.MESSAGERIE: p.messagerie_active,
        TypeNotification.MARKETING: p.marketing_actif,
    }[type_]


def notifier(client, type_, titre, texte="", lien="", cle=""):
    """Crée une notification interne (idempotente par clé). Jamais d'exception vers l'appelant."""
    if client is None or not _actif(type_):
        return None
    try:
        with transaction.atomic():
            return Notification.objects.create(
                client=client,
                type=type_,
                titre=titre[:120],
                texte=texte[:400],
                lien=lien[:200],
                cle=(cle or uuid.uuid4().hex)[:80],
            )
    except IntegrityError:
        return None


TITRES_COMMANDE = {
    "recu": (_("Paiement confirmé"), _("Nous préparons votre commande.")),
    "expedition": (_("Commande expédiée"), _("Elle est en route.")),
    "livraison": (_("Commande livrée"), _("Merci pour votre achat.")),
    "annulation": (_("Commande annulée"), ""),
    "accuse_sav": (_("Demande reçue"), _("Nous revenons vers vous.")),
}


def notifier_depuis_outbox(type_message, destinataire, cle_dedup):
    """Appelé à l'enregistrement d'un message sortant : le client reçoit aussi la notification dans son compte."""
    if type_message not in TITRES_COMMANDE:
        return None
    client = Client.objects.filter(email__iexact=destinataire, supprime_le__isnull=True).first()
    titre, texte = TITRES_COMMANDE[type_message]
    return notifier(
        client, TypeNotification.COMMANDE, str(titre), str(texte), "/compte/commandes/", cle=f"ob:{cle_dedup}"
    )


def envoyer_campagne(titre, texte, lien, utilisateur):
    """Notification interne d'actualités aux clients ayant consenti aux actualités. Aucun e-mail ni push."""
    from customers.models import ConsentementClient, TypeConsentement

    derniers = {}
    for c in ConsentementClient.objects.filter(type=TypeConsentement.ACTUALITES).order_by("cree_le", "id"):
        derniers[c.client_id] = c.accorde
    ids = [pk for pk, accorde in derniers.items() if accorde]
    clients = Client.objects.filter(pk__in=ids, supprime_le__isnull=True)
    campagne = CampagneNotification.objects.create(
        titre=titre[:120], texte=texte[:400], lien=lien[:200], envoyee_par=utilisateur
    )
    envoyes = 0
    for client in clients:
        if notifier(client, TypeNotification.MARKETING, titre, texte, lien, cle=f"camp:{campagne.pk}"):
            envoyes += 1
    campagne.destinataires = envoyes
    campagne.save(update_fields=["destinataires"])
    journaliser(
        AuditEvent.Action.MESSAGERIE, acteur=utilisateur, cible=campagne, evenement="campagne", destinataires=envoyes
    )
    return campagne
