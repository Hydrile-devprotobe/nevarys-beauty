"""Messagerie client, tickets SAV, notifications internes et satisfaction (D10).

Réponse cible : 24 heures ouvrées (un jour ouvré, lundi–vendredi, heure de Douala). Pièces jointes : JPEG, PNG ou PDF,
5 Mo maximum, validées côté serveur, stockées hors de l'espace public et servies à des personnes autorisées.
Aucun prestataire externe (e-mail, push) n'est activé : les notifications sont internes à BEAUTY."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Categorie(models.TextChoices):
    MESSAGE = "message", _("Question")
    TICKET = "ticket", _("Problème de commande (ticket)")


class StatutConversation(models.TextChoices):
    OUVERTE = "ouverte", _("Ouverte")
    ATTENTE_CLIENT = "attente_client", _("En attente du client")
    RESOLUE = "resolue", _("Résolue")
    FERMEE = "fermee", _("Fermée")


class Conversation(models.Model):
    client = models.ForeignKey(
        "customers.Client", null=True, blank=True, on_delete=models.SET_NULL, related_name="conversations"
    )
    email = models.EmailField(max_length=120)
    nom = models.CharField(max_length=96)
    jeton_empreinte = models.CharField(max_length=64, unique=True, null=True, blank=True, editable=False)
    categorie = models.CharField(max_length=8, choices=Categorie.choices, default=Categorie.MESSAGE, db_index=True)
    sujet = models.CharField(_("sujet"), max_length=120)
    commande = models.ForeignKey("orders.Commande", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    statut = models.CharField(
        max_length=14, choices=StatutConversation.choices, default=StatutConversation.OUVERTE, db_index=True
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    echeance_reponse = models.DateTimeField(null=True, blank=True, db_index=True)
    premiere_reponse_le = models.DateTimeField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-maj_le", "-id"]

    def __str__(self):
        return f"#{self.pk} {self.sujet[:40]}"


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    auteur = models.CharField(max_length=6, choices=[("client", "client"), ("equipe", "équipe")])
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    texte = models.TextField(max_length=2000)
    interne = models.BooleanField(default=False)  # note interne : jamais montrée au client
    cree_le = models.DateTimeField(auto_now_add=True)
    lu_client_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["cree_le", "id"]

    def __str__(self):
        return f"{self.auteur} #{self.conversation_id}"


class PieceJointe(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="pieces")
    cle = models.CharField(max_length=40, unique=True)  # nom opaque sur le disque
    nom_original = models.CharField(max_length=120)
    type_mime = models.CharField(max_length=20)
    taille = models.PositiveIntegerField()
    cree_le = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nom_original


class Satisfaction(models.Model):
    conversation = models.OneToOneField(Conversation, on_delete=models.CASCADE, related_name="satisfaction")
    note = models.PositiveSmallIntegerField()
    commentaire = models.CharField(max_length=500, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(note__gte=1, note__lte=5), name="satisfaction_note_1_5")
        ]

    def __str__(self):
        return f"{self.note}/5"


class TypeNotification(models.TextChoices):
    COMMANDE = "commande", _("Commande")
    MESSAGERIE = "messagerie", _("Messagerie")
    MARKETING = "marketing", _("Actualités et offres")


class Notification(models.Model):
    client = models.ForeignKey("customers.Client", on_delete=models.CASCADE, related_name="notifications")
    type = models.CharField(max_length=10, choices=TypeNotification.choices, db_index=True)
    titre = models.CharField(max_length=120)
    texte = models.CharField(max_length=400, blank=True)
    lien = models.CharField(max_length=200, blank=True)
    cle = models.CharField(max_length=80)  # déduplication : une notification par événement
    cree_le = models.DateTimeField(auto_now_add=True)
    lue_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le", "-id"]
        constraints = [models.UniqueConstraint(fields=["client", "cle"], name="notification_unique_par_evenement")]

    def __str__(self):
        return self.titre


class ParametresNotifications(models.Model):
    """Ligne unique (pk=1). Réglages internes ; les canaux externes (e-mail, push) restent désactivés."""

    commandes_actives = models.BooleanField(_("notifications de commande"), default=True)
    messagerie_active = models.BooleanField(_("notifications de messagerie"), default=True)
    marketing_actif = models.BooleanField(_("notifications d'actualités et d'offres"), default=True)
    maj_le = models.DateTimeField(auto_now=True)

    def __str__(self):
        return "Paramètres de notifications"

    @classmethod
    def charger(cls):
        return cls.objects.get_or_create(pk=1)[0]


class CampagneNotification(models.Model):
    titre = models.CharField(max_length=120)
    texte = models.CharField(max_length=400)
    lien = models.CharField(max_length=200, blank=True)
    destinataires = models.PositiveIntegerField(default=0)
    envoyee_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    envoyee_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-envoyee_le"]

    def __str__(self):
        return self.titre


class PlateformeAppareil(models.TextChoices):
    ANDROID = "android", "Android"
    IOS = "ios", "iOS"


class AppareilPush(models.Model):
    """Appareil mobile enregistré pour de futures notifications push (PRÉPARATION).

    Aucun envoi n'est réalisé : tant qu'aucun prestataire push n'est autorisé, ce modèle ne fait que mémoriser le jeton
    de l'appareil et les catégories que le client accepte de recevoir. Le jeton est révocable (désinscription,
    suppression du compte) et n'est jamais exposé à un autre client."""

    client = models.ForeignKey("customers.Client", on_delete=models.CASCADE, related_name="appareils_push")
    jeton = models.CharField("jeton de l'appareil", max_length=300, unique=True)
    plateforme = models.CharField(max_length=8, choices=PlateformeAppareil.choices)
    version_app = models.CharField(max_length=20, blank=True)
    langue = models.CharField(max_length=10, blank=True)
    categories = models.JSONField("catégories acceptées", default=list, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    vu_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-vu_le"]

    def __str__(self):
        return f"{self.get_plateforme_display()} · {self.client_id}"
