"""Rapports (D12) : modèles de rapports planifiés et historique des exports générés (fichiers privés)."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class FormatRapport(models.TextChoices):
    CSV = "csv", "CSV"
    PDF = "pdf", "PDF"


class Frequence(models.TextChoices):
    HEBDOMADAIRE = "hebdo", _("Chaque semaine")
    MENSUELLE = "mensuel", _("Chaque mois")


class RapportPlanifie(models.Model):
    vue = models.CharField(_("indicateurs"), max_length=20)
    format = models.CharField(max_length=3, choices=FormatRapport.choices, default=FormatRapport.CSV)
    frequence = models.CharField(max_length=8, choices=Frequence.choices, default=Frequence.HEBDOMADAIRE)
    jours = models.PositiveSmallIntegerField(_("période couverte (jours)"), default=7)
    actif = models.BooleanField(_("actif"), default=True)
    prochain_le = models.DateTimeField(_("prochaine génération"))
    dernier_le = models.DateTimeField(null=True, blank=True)
    cree_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["prochain_le"]
        constraints = [
            models.CheckConstraint(condition=models.Q(jours__gte=1, jours__lte=366), name="rapport_jours_1_366")
        ]

    def __str__(self):
        return f"{self.vue} ({self.frequence})"


class ExportRapport(models.Model):
    vue = models.CharField(max_length=20)
    format = models.CharField(max_length=3, choices=FormatRapport.choices)
    debut = models.DateField()
    fin = models.DateField()
    cle = models.CharField(max_length=40, unique=True)  # nom opaque du fichier sur le disque
    lignes = models.PositiveIntegerField(default=0)
    taille = models.PositiveIntegerField(default=0)
    genere_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    planifie = models.ForeignKey(
        RapportPlanifie, null=True, blank=True, on_delete=models.SET_NULL, related_name="exports"
    )
    genere_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-genere_le", "-id"]

    def __str__(self):
        return f"{self.vue} {self.debut}→{self.fin}"
