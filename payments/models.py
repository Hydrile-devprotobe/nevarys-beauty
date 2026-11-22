"""Paiements Mobile Money : tentatives, notifications, versements, remboursements."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class StatutTentative(models.TextChoices):
    CREEE = "creee", _("Créée (avant appel au prestataire)")
    EN_ATTENTE = "en_attente", _("En attente d'autorisation")
    REUSSIE = "reussie", _("Réussie (vérifiée)")
    ECHOUEE = "echouee", _("Échouée")
    EXPIREE = "expiree", _("Expirée")
    ANNULEE = "annulee", _("Annulée")
    INDETERMINEE = "indeterminee", _("Indéterminée — à rapprocher")
    INCOHERENTE = "incoherente", _("Incohérente — à rapprocher")


STATUTS_ACTIFS = (StatutTentative.CREEE, StatutTentative.EN_ATTENTE, StatutTentative.INDETERMINEE)


class TentativePaiement(models.Model):
    commande = models.ForeignKey("orders.Commande", on_delete=models.PROTECT, related_name="tentatives")
    reference_marchande = models.CharField(_("référence marchande"), max_length=40, unique=True)
    fournisseur = models.CharField(_("prestataire"), max_length=20)
    reference_fournisseur = models.CharField(_("référence prestataire"), max_length=80, blank=True, db_index=True)
    operateur = models.CharField(_("opérateur"), max_length=8)
    montant = models.PositiveIntegerField(_("montant (XAF)"))
    devise = models.CharField(max_length=3, default="XAF")
    statut = models.CharField(max_length=14, choices=StatutTentative.choices, default=StatutTentative.CREEE)
    active = models.BooleanField(default=True)
    url_paiement = models.URLField(max_length=500, blank=True)
    montant_constate = models.IntegerField(_("montant constaté chez le prestataire"), null=True, blank=True)
    devise_constatee = models.CharField(max_length=3, blank=True)
    relances_initiation = models.PositiveSmallIntegerField(default=0)
    erreur = models.CharField(max_length=200, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)
    verifie_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("tentative de paiement")
        verbose_name_plural = _("tentatives de paiement")
        ordering = ["cree_le"]
        constraints = [
            models.UniqueConstraint(
                fields=["commande"], condition=models.Q(active=True), name="une_tentative_active_par_commande"
            ),
        ]

    def __str__(self):
        return self.reference_marchande


class EvenementPaiement(models.Model):
    """Notification reçue (webhook), dédupliquée par une clé stable.

    Seules des données de rapprochement sont conservées : aucune coordonnée.
    """

    fournisseur = models.CharField(max_length=20)
    cle_dedup = models.CharField(max_length=120, unique=True)
    type = models.CharField(max_length=60, blank=True)
    reference_fournisseur = models.CharField(max_length=80, blank=True)
    reference_marchande = models.CharField(max_length=40, blank=True, db_index=True)
    tentative = models.ForeignKey(
        TentativePaiement, null=True, blank=True, on_delete=models.PROTECT, related_name="evenements"
    )
    donnees = models.JSONField(default=dict, blank=True)
    recu_le = models.DateTimeField(auto_now_add=True)
    traite_le = models.DateTimeField(null=True, blank=True)
    resultat = models.CharField(max_length=60, blank=True)

    class Meta:
        verbose_name = _("notification de paiement")
        verbose_name_plural = _("notifications de paiement")
        ordering = ["-recu_le"]

    def __str__(self):
        return f"{self.fournisseur} {self.type} {self.reference_marchande}"


class PaiementSimule(models.Model):
    """État tenu par le prestataire simulé (recette et tests uniquement)."""

    reference_fournisseur = models.CharField(max_length=40, unique=True)
    reference_marchande = models.CharField(max_length=40, unique=True)
    montant = models.PositiveIntegerField()
    devise = models.CharField(max_length=3, default="XAF")
    operateur = models.CharField(max_length=8)
    statut = models.CharField(max_length=12, default="pending")
    montant_rapporte = models.IntegerField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.reference_fournisseur


class Versement(models.Model):
    """Versement du prestataire sur le compte de l'entreprise (relevé importé)."""

    fournisseur = models.CharField(max_length=20)
    reference = models.CharField(_("référence du versement"), max_length=80, unique=True)
    date = models.DateField()
    montant_brut = models.PositiveIntegerField(_("encaissements"))
    commissions = models.PositiveIntegerField(_("commissions"))
    montant_net = models.PositiveIntegerField(_("montant versé"))
    importe_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    importe_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("versement")
        ordering = ["-date"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(montant_net=models.F("montant_brut") - models.F("commissions")), name="versement_net"
            )
        ]

    def __str__(self):
        return self.reference


class LigneVersement(models.Model):
    versement = models.ForeignKey(Versement, on_delete=models.CASCADE, related_name="lignes")
    tentative = models.ForeignKey(
        TentativePaiement, null=True, blank=True, on_delete=models.PROTECT, related_name="lignes_versement"
    )
    reference = models.CharField(max_length=80)
    montant = models.PositiveIntegerField()
    commission = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["versement", "reference"], name="ligne_versement_unique")]

    def __str__(self):
        return f"{self.versement} · {self.reference}"


class ModeRemboursement(models.TextChoices):
    API = "api", _("API du prestataire, rattaché au débit")
    MANUEL = "manuel", _("Procédure manuelle approuvée")


class StatutRemboursement(models.TextChoices):
    DEMANDE = "demande", _("Demandé au prestataire")
    EXECUTE = "execute", _("Exécuté, preuve consignée")
    VERIFIE = "verifie", _("Vérifié (rapproché)")
    ECHOUE = "echoue", _("Échoué")


class Remboursement(models.Model):
    commande = models.ForeignKey("orders.Commande", on_delete=models.PROTECT, related_name="remboursements")
    tentative = models.ForeignKey(TentativePaiement, on_delete=models.PROTECT, related_name="remboursements")
    montant = models.PositiveIntegerField()
    mode = models.CharField(max_length=8, choices=ModeRemboursement.choices)
    statut = models.CharField(max_length=10, choices=StatutRemboursement.choices)
    motif = models.CharField(max_length=200)
    moyen = models.CharField(_("moyen utilisé"), max_length=120, blank=True)
    preuve = models.CharField(_("référence de la preuve"), max_length=200, blank=True)
    reference_fournisseur = models.CharField(max_length=80, blank=True)
    cree_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)
    verifie_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    verifie_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("remboursement")
        ordering = ["-cree_le"]
        constraints = [models.CheckConstraint(condition=models.Q(montant__gt=0), name="remboursement_positif")]

    def __str__(self):
        return f"{self.commande} · {self.montant} XAF ({self.get_statut_display()})"
