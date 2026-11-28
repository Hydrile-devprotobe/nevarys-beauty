"""Supervision (D14), réservée à la Direction. Aucun état simulé : seules des mesures réelles, des enregistrements
écrits par les tâches de fond et des déclarations humaines (sauvegardes, incidents) sont affichés."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class PassageTache(models.Model):
    """Un passage de la boucle de tâches de fond (écrit par `nevarys_taches`)."""

    ok = models.BooleanField()
    duree_ms = models.PositiveIntegerField(default=0)
    bilan = models.JSONField(default=dict)
    erreur = models.CharField(max_length=200, blank=True)  # type d'exception seulement, jamais de contenu
    cree_le = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-cree_le", "-id"]

    def __str__(self):
        return f"passage {'ok' if self.ok else 'en échec'} {self.cree_le:%Y-%m-%d %H:%M}"


class SauvegardeDeclaree(models.Model):
    """Sauvegarde déclarée par la Direction (le dépôt ne fait pas de sauvegarde lui-même)."""

    effectuee_le = models.DateTimeField(_("effectuée le"))
    lieu = models.CharField(_("lieu de conservation"), max_length=200)
    taille_mo = models.PositiveIntegerField(_("taille (Mo)"), null=True, blank=True)
    integrite_verifiee = models.BooleanField(_("intégrité vérifiée"), default=False)
    restauration_testee = models.BooleanField(_("restauration testée"), default=False)
    note = models.CharField(_("note"), max_length=300, blank=True)
    declaree_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effectuee_le"]

    def __str__(self):
        return f"sauvegarde {self.effectuee_le:%Y-%m-%d}"


class Gravite(models.TextChoices):
    MINEURE = "mineure", _("Mineure")
    MAJEURE = "majeure", _("Majeure")
    CRITIQUE = "critique", _("Critique")


class StatutIncident(models.TextChoices):
    OUVERT = "ouvert", _("Ouvert")
    SURVEILLE = "surveille", _("Sous surveillance")
    RESOLU = "resolu", _("Résolu")


class Incident(models.Model):
    """Incident saisi à la main : rien n'est détecté ni créé automatiquement."""

    titre = models.CharField(_("titre"), max_length=140)
    gravite = models.CharField(max_length=8, choices=Gravite.choices, default=Gravite.MINEURE, db_index=True)
    statut = models.CharField(
        max_length=10, choices=StatutIncident.choices, default=StatutIncident.OUVERT, db_index=True
    )
    description = models.TextField(_("description"), max_length=2000)
    impact = models.CharField(_("impact"), max_length=300, blank=True)
    cause = models.CharField(_("cause (une fois connue)"), max_length=300, blank=True)
    ouvert_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    ouvert_le = models.DateTimeField(auto_now_add=True)
    resolu_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-ouvert_le", "-id"]

    def __str__(self):
        return self.titre


class MiseAJourIncident(models.Model):
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="mises_a_jour")
    texte = models.CharField(max_length=500)
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["cree_le", "id"]

    def __str__(self):
        return self.texte[:40]
