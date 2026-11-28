from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class LotFournisseur(models.Model):
    """Lot reçu d'un fournisseur (traçabilité cosmétique : numéro, péremption).

    Le lot 3 rattachera chaque ligne de commande préparée aux lots prélevés.
    """

    variante = models.ForeignKey("catalog.Variante", on_delete=models.PROTECT, related_name="lots")
    numero = models.CharField(_("numéro de lot"), max_length=60)
    fournisseur = models.CharField(_("fournisseur"), max_length=120)
    quantite_recue = models.PositiveIntegerField(_("quantité reçue"))
    quantite_restante = models.PositiveIntegerField(_("quantité restante"))
    peremption = models.DateField(_("date de péremption"), null=True, blank=True)
    recu_le = models.DateTimeField(_("reçu le"), auto_now_add=True)

    class Meta:
        verbose_name = _("lot fournisseur")
        verbose_name_plural = _("lots fournisseurs")
        ordering = ["peremption", "recu_le"]
        constraints = [
            models.UniqueConstraint(fields=["variante", "numero"], name="lot_unique_par_variante"),
            models.CheckConstraint(
                condition=models.Q(quantite_restante__lte=models.F("quantite_recue")), name="lot_restant_inferieur_recu"
            ),
        ]

    def __str__(self):
        return f"{self.variante.sku} · lot {self.numero}"


class TypeMouvement(models.TextChoices):
    RECEPTION = "reception", _("Réception fournisseur")
    CORRECTION = "correction", _("Correction d'inventaire")
    CASSE = "casse", _("Casse ou perte")
    RETOUR_INSPECTE = "retour_inspecte", _("Retour inspecté, remis en stock")
    INITIAL_DEMO = "initial_demo", _("Stock initial de démonstration")
    VENTE = "vente", _("Vente (paiement confirmé)")
    ANNULATION = "annulation", _("Annulation avant préparation, remise en stock")


class MouvementStock(models.Model):
    """Journal append-only : chaque variation du stock physique."""

    variante = models.ForeignKey("catalog.Variante", on_delete=models.PROTECT, related_name="mouvements")
    type = models.CharField(_("type"), max_length=20, choices=TypeMouvement.choices)
    quantite = models.IntegerField(_("quantité (+/−)"))
    stock_apres = models.PositiveIntegerField(_("stock physique après"))
    motif = models.CharField(_("motif ou référence"), max_length=200)
    lot = models.ForeignKey(LotFournisseur, null=True, blank=True, on_delete=models.PROTECT, related_name="mouvements")
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    auteur_libelle = models.CharField(max_length=254, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = _("mouvement de stock")
        verbose_name_plural = _("mouvements de stock")
        ordering = ["-cree_le", "-id"]
        constraints = [models.CheckConstraint(condition=~models.Q(quantite=0), name="mouvement_non_nul")]

    def __str__(self):
        return f"{self.variante.sku} {self.quantite:+d} ({self.get_type_display()})"
