"""Cartes cadeaux numériques (D09). Valeurs de recette : montants 5 000 / 10 000 / 25 000 / 50 000 / 75 000 /
100 000 FCFA (configurables), validité 12 mois SOUS RÉSERVE de validation juridique. Le code n'est jamais stocké en
clair de façon durable : seule son empreinte HMAC sert à la recherche ; le clair n'existe que jusqu'à ce que le
propriétaire confirme l'avoir noté (ou 7 jours)."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Denomination(models.Model):
    montant = models.PositiveIntegerField(_("montant (FCFA)"), unique=True)
    actif = models.BooleanField(_("proposé"), default=True)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre", "montant"]
        constraints = [models.CheckConstraint(condition=models.Q(montant__gte=1000), name="denomination_minimum")]

    def __str__(self):
        return f"{self.montant} FCFA"


class StatutCarte(models.TextChoices):
    EN_ATTENTE = "en_attente", _("En attente de paiement")
    ACTIVE = "active", _("Active")
    BLOQUEE = "bloquee", _("Bloquée")
    EXPIREE = "expiree", _("Expirée")
    ANNULEE = "annulee", _("Annulée")


class Origine(models.TextChoices):
    ACHAT = "achat", _("Achat en ligne")
    DIRECTION = "direction", _("Offerte par la Direction")


class CarteCadeau(models.Model):
    reference = models.CharField(max_length=14, unique=True)
    empreinte = models.CharField(max_length=64, unique=True, editable=False)
    code_fin = models.CharField(max_length=4)
    code_clair = models.CharField(max_length=19, blank=True, editable=False)
    montant_initial = models.PositiveIntegerField(_("montant initial"))
    solde = models.PositiveIntegerField(_("solde"))
    statut = models.CharField(max_length=12, choices=StatutCarte.choices, default=StatutCarte.EN_ATTENTE, db_index=True)
    origine = models.CharField(max_length=10, choices=Origine.choices, default=Origine.ACHAT)
    acheteur = models.ForeignKey(
        "customers.Client", null=True, blank=True, on_delete=models.SET_NULL, related_name="cartes_achetees"
    )
    acheteur_email = models.EmailField(max_length=120, blank=True)
    proprietaire = models.ForeignKey(
        "customers.Client", null=True, blank=True, on_delete=models.SET_NULL, related_name="cartes_cadeaux"
    )
    destinataire_nom = models.CharField(max_length=80, blank=True)
    destinataire_email = models.EmailField(max_length=120, blank=True)
    message = models.CharField(max_length=300, blank=True)
    commande = models.ForeignKey(
        "orders.Commande", null=True, blank=True, on_delete=models.PROTECT, related_name="cartes_vendues"
    )
    motif = models.CharField(max_length=200, blank=True)
    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cree_le = models.DateTimeField(auto_now_add=True)
    activee_le = models.DateTimeField(null=True, blank=True)
    expire_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(solde__lte=models.F("montant_initial")), name="carte_solde_borne"
            ),
            models.CheckConstraint(condition=models.Q(montant_initial__gte=1000), name="carte_montant_minimum"),
        ]

    def __str__(self):
        return self.reference

    @property
    def code_masque(self):
        return f"••••-••••-••••-{self.code_fin}"


class TypeMouvementCarte(models.TextChoices):
    ACTIVATION = "activation", _("Activation")
    UTILISATION = "utilisation", _("Utilisation")
    RESTITUTION = "restitution", _("Restitution")
    AJUSTEMENT = "ajustement", _("Ajustement")
    ANNULATION = "annulation", _("Annulation")


class MouvementCarte(models.Model):
    carte = models.ForeignKey(CarteCadeau, on_delete=models.PROTECT, related_name="mouvements")
    type = models.CharField(max_length=12, choices=TypeMouvementCarte.choices, db_index=True)
    montant = models.IntegerField(_("montant (signé)"))
    solde_apres = models.PositiveIntegerField()
    commande = models.ForeignKey("orders.Commande", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    motif = models.CharField(max_length=200, blank=True)
    acteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le", "-id"]
        constraints = [
            # Une seule utilisation par commande et par carte : le rejeu ne débite pas deux fois.
            models.UniqueConstraint(
                fields=["carte", "commande"],
                condition=models.Q(type="utilisation"),
                name="carte_une_utilisation_par_commande",
            ),
        ]

    def __str__(self):
        return f"{self.carte_id} {self.type} {self.montant:+d}"
