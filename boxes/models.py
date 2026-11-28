"""Abonnements à renouvellement MANUEL (D05) : formules, abonnements, échéances.

Aucun prélèvement automatique : chaque échéance est une commande ordinaire que le client règle via le paiement
hébergé. Un prélèvement automatique ne pourrait exister qu'après confirmation contractuelle de Notch Pay.
"""

from datetime import date

from django.db import models
from django.utils.translation import gettext_lazy as _


class Periodicite(models.TextChoices):
    MENSUELLE = "mensuelle", _("Mensuelle")
    BIMESTRIELLE = "bimestrielle", _("Bimestrielle")
    TRIMESTRIELLE = "trimestrielle", _("Trimestrielle")


MOIS = {Periodicite.MENSUELLE: 1, Periodicite.BIMESTRIELLE: 2, Periodicite.TRIMESTRIELLE: 3}


def ajouter_mois(depart: date, mois: int) -> date:
    annee, m = divmod(depart.month - 1 + mois, 12)
    annee, m = depart.year + annee, m + 1
    for jour in (depart.day, 30, 29, 28):
        try:
            return date(annee, m, jour)
        except ValueError:
            continue
    return date(annee, m, 28)


class FormuleAbonnement(models.Model):
    box = models.ForeignKey("catalog.Produit", on_delete=models.PROTECT, related_name="formules")
    libelle = models.CharField(_("libellé"), max_length=80)
    periodicite = models.CharField(_("périodicité"), max_length=14, choices=Periodicite.choices)
    actif = models.BooleanField(_("proposée aux clients"), default=True)
    rappel_jours = models.PositiveSmallIntegerField(_("rappel avant l'échéance (jours)"), default=5)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["box_id", "ordre", "id"]
        constraints = [
            models.UniqueConstraint(fields=["box", "periodicite"], name="formule_unique_par_periodicite"),
            models.CheckConstraint(condition=models.Q(rappel_jours__lte=30), name="formule_rappel_borne"),
        ]

    def __str__(self):
        return f"{self.libelle} ({self.get_periodicite_display()})"

    @property
    def mois(self):
        return MOIS[self.periodicite]


class StatutAbonnement(models.TextChoices):
    EN_ATTENTE = "en_attente", _("En attente du premier paiement")
    ACTIF = "actif", _("Actif")
    SUSPENDU = "suspendu", _("Suspendu")
    RESILIE = "resilie", _("Résilié")


class Abonnement(models.Model):
    client = models.ForeignKey("customers.Client", on_delete=models.CASCADE, related_name="abonnements")
    formule = models.ForeignKey(FormuleAbonnement, on_delete=models.PROTECT, related_name="abonnements")
    statut = models.CharField(
        max_length=12, choices=StatutAbonnement.choices, default=StatutAbonnement.EN_ATTENTE, db_index=True
    )
    selection = models.JSONField(default=list, blank=True)
    personnalisation = models.JSONField(default=dict, blank=True)
    # Livraison figée (modifiable par le client pour les échéances suivantes)
    nom = models.CharField(max_length=96)
    telephone = models.CharField(max_length=16)
    zone = models.ForeignKey("catalog.ZoneLivraison", on_delete=models.PROTECT, related_name="+")
    quartier = models.CharField(max_length=80)
    repere = models.CharField(max_length=96, blank=True)
    operateur = models.CharField(max_length=8)
    prochaine_echeance = models.DateField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    suspendu_le = models.DateTimeField(null=True, blank=True)
    resilie_le = models.DateTimeField(null=True, blank=True)
    motif_fin = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["-cree_le", "-id"]

    def __str__(self):
        return f"Abonnement #{self.pk}"

    @property
    def ouvert(self):
        return self.statut in (StatutAbonnement.EN_ATTENTE, StatutAbonnement.ACTIF, StatutAbonnement.SUSPENDU)


class Echeance(models.Model):
    abonnement = models.ForeignKey(Abonnement, on_delete=models.CASCADE, related_name="echeances")
    numero = models.PositiveSmallIntegerField()
    date_echeance = models.DateField()
    commande = models.ForeignKey(
        "orders.Commande", null=True, blank=True, on_delete=models.SET_NULL, related_name="echeances"
    )
    rappel_envoye_le = models.DateTimeField(null=True, blank=True)
    payee_le = models.DateTimeField(null=True, blank=True)  # traitée : l'abonnement a avancé
    annulee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-numero"]
        constraints = [models.UniqueConstraint(fields=["abonnement", "numero"], name="echeance_unique")]

    def __str__(self):
        return f"Échéance {self.abonnement_id}/{self.numero}"

    @property
    def statut(self):
        """Dérivé de la commande liée : jamais saisi à la main."""
        from django.utils import timezone

        return self.statut_au(timezone.localdate())

    def statut_au(self, jour):
        if self.annulee_le:
            return "annulee"
        c = self.commande
        if c is not None:
            if c.annulee_le:
                return "annulee"
            if c.statut_paiement == "paye":
                return "payee"
            if c.statut_paiement in ("echoue", "expire"):
                return "impayee"
            return "en_cours"
        return "en_retard" if self.date_echeance < jour else "a_venir"
