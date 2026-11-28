"""Contenus éditoriaux (D11) : articles, conseils, tutoriels, vidéos, pages et FAQ. Hébergement NÉVARYS (vidéos
téléversées, jamais d'iframe externe), médiathèque réutilisée, **aucun contenu publié sans droits vérifiés**."""

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class TypeContenu(models.TextChoices):
    ARTICLE = "article", _("Article")
    TUTORIEL = "tutoriel", _("Tutoriel")
    VIDEO = "video", _("Tutoriel vidéo")
    PAGE = "page", _("Page")


class StatutContenu(models.TextChoices):
    BROUILLON = "brouillon", _("Brouillon")
    PLANIFIE = "planifie", _("Planifié")
    PUBLIE = "publie", _("Publié")
    ARCHIVE = "archive", _("Archivé")


class Contenu(models.Model):
    type = models.CharField(_("type"), max_length=8, choices=TypeContenu.choices, db_index=True)
    slug = models.SlugField(max_length=140, unique=True)
    titre = models.CharField(_("titre"), max_length=140)
    chapo = models.CharField(_("chapeau"), max_length=300, blank=True)
    corps = models.TextField(_("texte"), blank=True)
    visuel = models.ForeignKey("medias.Media", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    video_cle = models.CharField(max_length=40, blank=True)  # nom opaque du fichier vidéo hébergé par NÉVARYS
    video_type = models.CharField(max_length=10, blank=True)
    video_taille = models.PositiveBigIntegerField(default=0)
    statut = models.CharField(
        max_length=10, choices=StatutContenu.choices, default=StatutContenu.BROUILLON, db_index=True
    )
    publie_le = models.DateTimeField(_("publié ou planifié le"), null=True, blank=True)
    droits_verifies = models.BooleanField(_("droits vérifiés"), default=False)
    droits_note = models.CharField(_("origine et droits (auteur, licence, autorisation)"), max_length=300, blank=True)
    vues = models.PositiveIntegerField(default=0)
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-publie_le", "-cree_le"]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(statut__in=["planifie", "publie"]) | models.Q(droits_verifies=True),
                name="contenu_publie_droits_verifies",
            ),
        ]

    def __str__(self):
        return self.titre

    @property
    def visible(self):
        return self.statut in (StatutContenu.PUBLIE, StatutContenu.PLANIFIE) and bool(
            self.publie_le and self.publie_le <= timezone.now()
        )


class CategorieFAQ(models.TextChoices):
    COMMANDE = "commande", _("Commande et paiement")
    LIVRAISON = "livraison", _("Livraison")
    RETOURS = "retours", _("Retours et remboursements")
    COMPTE = "compte", _("Compte et fidélité")
    PRODUITS = "produits", _("Produits")


class QuestionFAQ(models.Model):
    categorie = models.CharField(max_length=10, choices=CategorieFAQ.choices)
    question = models.CharField(_("question"), max_length=200)
    reponse = models.TextField(_("réponse"), max_length=2000)
    ordre = models.PositiveSmallIntegerField(default=0)
    publiee = models.BooleanField(_("publiée"), default=False)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["categorie", "ordre", "pk"]

    def __str__(self):
        return self.question
