"""Promotions (D06) : codes, remises automatiques, ventes flash, bannières.

Règles validées : cumul interdit par défaut ; validation Direction au-delà du seuil de remise (20 %, configurable) ;
prix de référence et comptes à rebours réels (le serveur reste seul juge de la période). Aucune promotion n'est créée
par le système : tout est saisi et validé par l'équipe. Paramètres de recette uniquement.
"""

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class TypePromotion(models.TextChoices):
    CODE = "code", _("Code promotionnel")
    AUTOMATIQUE = "automatique", _("Remise automatique")
    FLASH = "flash", _("Vente flash")


class TypeRemise(models.TextChoices):
    POURCENTAGE = "pourcentage", _("Pourcentage")
    MONTANT = "montant", _("Montant en FCFA")


class StatutPromotion(models.TextChoices):
    BROUILLON = "brouillon", _("Brouillon")
    A_VALIDER = "a_valider", _("En attente de validation Direction")
    ACTIVE = "active", _("Active")
    SUSPENDUE = "suspendue", _("Suspendue")


class Promotion(models.Model):
    nom = models.CharField(_("nom"), max_length=120)
    slug = models.SlugField(_("identifiant"), max_length=140, unique=True)
    description = models.CharField(_("description publique"), max_length=400, blank=True)
    type = models.CharField(_("type"), max_length=12, choices=TypePromotion.choices)
    code = models.CharField(_("code"), max_length=30, blank=True, default="")
    type_remise = models.CharField(_("remise"), max_length=12, choices=TypeRemise.choices)
    valeur = models.PositiveIntegerField(_("valeur (% ou FCFA)"))
    plafond = models.PositiveIntegerField(_("plafond de remise (FCFA)"), null=True, blank=True)
    minimum_panier = models.PositiveIntegerField(_("panier minimum (FCFA)"), default=0)
    categories = models.ManyToManyField("catalog.Categorie", blank=True, related_name="promotions")
    produits = models.ManyToManyField("catalog.Produit", blank=True, related_name="promotions")
    debut = models.DateTimeField(_("début"), null=True, blank=True)
    fin = models.DateTimeField(_("fin"), null=True, blank=True)
    limite_globale = models.PositiveIntegerField(_("utilisations maximum (toutes)"), null=True, blank=True)
    limite_par_client = models.PositiveIntegerField(_("utilisations maximum par client"), null=True, blank=True)
    niveau_minimum = models.CharField(
        _("niveau PRIVILÈGE minimum"),
        max_length=10,
        blank=True,
        default="",
        choices=[("silver", "Silver"), ("gold", "Gold"), ("platinum", "Platinum")],
    )
    reserve_a = models.EmailField(_("réservée à (e-mail)"), max_length=120, blank=True, default="")
    cumulable = models.BooleanField(_("cumulable avec d'autres promotions"), default=False)
    public = models.BooleanField(_("affichée sur /promotions/"), default=True)
    afficher_code = models.BooleanField(_("afficher le code au public"), default=False)
    statut = models.CharField(
        max_length=10, choices=StatutPromotion.choices, default=StatutPromotion.BROUILLON, db_index=True
    )
    valide_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    valide_le = models.DateTimeField(null=True, blank=True)
    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-cree_le", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["code"], name="promotion_code_unique", condition=~models.Q(code="")),
            models.CheckConstraint(condition=models.Q(valeur__gte=1), name="promotion_valeur_positive"),
            models.CheckConstraint(
                condition=~models.Q(type_remise="pourcentage") | models.Q(valeur__lte=100),
                name="promotion_pourcentage_max_100",
            ),
        ]

    def __str__(self):
        return self.nom

    def save(self, *args, **kwargs):
        self.code = (self.code or "").strip().upper()
        super().save(*args, **kwargs)

    @property
    def necessite_validation(self):
        """Au-delà du seuil de remise (configurable), la Direction doit valider avant l'activation."""
        seuil = settings.NEVARYS_PROMO_SEUIL_VALIDATION
        if self.type_remise == TypeRemise.POURCENTAGE:
            return self.valeur > seuil
        if not self.minimum_panier:
            return True  # montant fixe sans plancher : part relative inconnue, la Direction tranche
        return self.valeur * 100 / self.minimum_panier > seuil

    def periode(self, maintenant=None):
        """'avenir' | 'en_cours' | 'terminee'."""
        maintenant = maintenant or timezone.now()
        if self.debut and maintenant < self.debut:
            return "avenir"
        if self.fin and maintenant >= self.fin:
            return "terminee"
        return "en_cours"

    @property
    def libelle_remise(self):
        return f"{self.valeur} %" if self.type_remise == TypeRemise.POURCENTAGE else f"{self.valeur} FCFA"


class UtilisationPromotion(models.Model):
    """Remise accordée sur une commande. Seules comptent les commandes non échouées ni annulées."""

    commande = models.ForeignKey("orders.Commande", on_delete=models.CASCADE, related_name="utilisations_promo")
    promotion = models.ForeignKey(Promotion, on_delete=models.PROTECT, related_name="utilisations")
    montant = models.PositiveIntegerField()
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["commande", "promotion"], name="utilisation_unique")]

    def __str__(self):
        return f"{self.promotion_id} → {self.commande_id} ({self.montant})"


class Banniere(models.Model):
    """Bandeau d'annonce BEAUTY (une seule bannière active à la fois : la plus prioritaire, dans sa période)."""

    texte = models.CharField(_("texte"), max_length=120)
    lien = models.CharField(_("lien (interne /… ou https://…)"), max_length=200, blank=True)
    promotion = models.ForeignKey(Promotion, null=True, blank=True, on_delete=models.SET_NULL, related_name="bannieres")
    debut = models.DateTimeField(_("début"), null=True, blank=True)
    fin = models.DateTimeField(_("fin"), null=True, blank=True)
    priorite = models.PositiveSmallIntegerField(_("priorité (plus grand = prioritaire)"), default=0)
    actif = models.BooleanField(_("active"), default=False)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-priorite", "-id"]

    def __str__(self):
        return self.texte[:40]
