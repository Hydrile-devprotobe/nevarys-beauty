"""Avis clients (D03) : preuve d'achat, commande livrée, un avis par ligne, modération avant publication."""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


class StatutAvis(models.TextChoices):
    EN_ATTENTE = "en_attente", _("En attente de modération")
    PUBLIE = "publie", _("Publié")
    REFUSE = "refuse", _("Refusé")
    RETIRE = "retire", _("Retiré")


class Avis(models.Model):
    ligne = models.OneToOneField("orders.LigneCommande", on_delete=models.PROTECT, related_name="avis")
    produit = models.ForeignKey("catalog.Produit", on_delete=models.PROTECT, related_name="avis")
    client = models.ForeignKey(
        "customers.Client", null=True, blank=True, on_delete=models.SET_NULL, related_name="avis"
    )
    auteur = models.CharField(_("nom affiché"), max_length=60)
    note = models.PositiveSmallIntegerField(_("note"), validators=[MinValueValidator(1), MaxValueValidator(5)])
    titre = models.CharField(_("titre"), max_length=80, blank=True)
    texte = models.TextField(_("avis"), max_length=1500, blank=True)
    statut = models.CharField(max_length=12, choices=StatutAvis.choices, default=StatutAvis.EN_ATTENTE, db_index=True)
    motif = models.CharField(_("motif du refus ou du retrait"), max_length=200, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modere_le = models.DateTimeField(null=True, blank=True)
    modere_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reponse = models.TextField(_("réponse officielle"), max_length=800, blank=True)
    reponse_le = models.DateTimeField(null=True, blank=True)
    reponse_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = _("avis")
        verbose_name_plural = _("avis")
        ordering = ["-cree_le", "-id"]
        constraints = [models.CheckConstraint(condition=models.Q(note__gte=1, note__lte=5), name="avis_note_1_5")]

    def __str__(self):
        return f"Avis #{self.pk}"
