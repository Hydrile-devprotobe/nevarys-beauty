"""NÉVARYS PRIVILÈGE (D07). Valeurs de recette (paramétrables par la Direction, modifications auditées) :
100 FCFA éligibles = 1 point ; 1 point = 5 FCFA ; validité 12 mois ; crédit après livraison ; retrait proportionnel
au remboursement. L'activation commerciale reste une décision de la Direction après validation des marges."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class Niveau(models.TextChoices):
    ESSENTIEL = "essentiel", _("Essentiel")
    SILVER = "silver", _("Silver")
    GOLD = "gold", _("Gold")
    PLATINUM = "platinum", _("Platinum")


RANG = {Niveau.ESSENTIEL: 0, Niveau.SILVER: 1, Niveau.GOLD: 2, Niveau.PLATINUM: 3}


class ParametresFidelite(models.Model):
    """Ligne unique (pk=1). Rien de commercial n'est écrit en dur ailleurs."""

    actif = models.BooleanField(_("programme ouvert commercialement"), default=False)
    fcfa_par_point = models.PositiveIntegerField(_("FCFA éligibles pour 1 point"), default=100)
    valeur_point = models.PositiveIntegerField(_("valeur d'un point (FCFA)"), default=5)
    validite_mois = models.PositiveSmallIntegerField(_("validité des points (mois)"), default=12)
    seuil_silver = models.PositiveIntegerField(_("seuil Silver (FCFA sur 12 mois)"), default=100000)
    seuil_gold = models.PositiveIntegerField(_("seuil Gold (FCFA sur 12 mois)"), default=250000)
    seuil_platinum = models.PositiveIntegerField(_("seuil Platinum (FCFA sur 12 mois)"), default=500000)
    parrainage_actif = models.BooleanField(_("parrainage ouvert"), default=False)
    points_parrain = models.PositiveIntegerField(_("points pour le parrain"), default=200)
    points_filleul = models.PositiveIntegerField(_("points pour le filleul"), default=200)
    parrainage_max_an = models.PositiveSmallIntegerField(_("récompenses maximum par parrain et par an"), default=10)
    conversion_minimum = models.PositiveIntegerField(_("points minimum par bon"), default=200)
    bon_validite_jours = models.PositiveSmallIntegerField(_("validité d'un bon (jours)"), default=90)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(fcfa_par_point__gte=1), name="fidelite_base_positive"),
            models.CheckConstraint(condition=models.Q(valeur_point__gte=1), name="fidelite_valeur_positive"),
            models.CheckConstraint(condition=models.Q(validite_mois__gte=1), name="fidelite_validite_positive"),
        ]

    def __str__(self):
        return "NÉVARYS PRIVILÈGE"

    def clean(self):
        if not (0 < self.seuil_silver < self.seuil_gold < self.seuil_platinum):
            raise ValidationError(_("Les seuils doivent être strictement croissants : Silver < Gold < Platinum."))

    def seuil(self, niveau):
        return {
            Niveau.ESSENTIEL: 0,
            Niveau.SILVER: self.seuil_silver,
            Niveau.GOLD: self.seuil_gold,
            Niveau.PLATINUM: self.seuil_platinum,
        }[niveau]

    @classmethod
    def charger(cls):
        return cls.objects.get_or_create(pk=1)[0]


class TypeTransaction(models.TextChoices):
    GAIN = "gain", _("Points gagnés")
    UTILISATION = "utilisation", _("Points utilisés")
    EXPIRATION = "expiration", _("Points expirés")
    RETRAIT = "retrait", _("Retrait (remboursement)")
    AJUSTEMENT = "ajustement", _("Ajustement de la Direction")
    PARRAINAGE = "parrainage", _("Récompense de parrainage")


class Recompense(models.Model):
    nom = models.CharField(_("nom"), max_length=100)
    description = models.CharField(_("description"), max_length=300, blank=True)
    cout_points = models.PositiveIntegerField(_("coût en points"))
    valeur_fcfa = models.PositiveIntegerField(_("valeur du bon (FCFA)"))
    niveau_minimum = models.CharField(
        _("niveau minimum"), max_length=10, choices=Niveau.choices, default=Niveau.ESSENTIEL
    )
    actif = models.BooleanField(_("proposée"), default=True)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre", "cout_points", "pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(cout_points__gte=1), name="recompense_cout_positif"),
            models.CheckConstraint(condition=models.Q(valeur_fcfa__gte=1), name="recompense_valeur_positive"),
        ]

    def __str__(self):
        return self.nom


class TransactionPoints(models.Model):
    """Registre append-only. Un gain est un « lot » : `restant` décroît à l'usage, tombe à 0 à l'expiration."""

    client = models.ForeignKey("customers.Client", on_delete=models.PROTECT, related_name="transactions_points")
    type = models.CharField(max_length=12, choices=TypeTransaction.choices, db_index=True)
    points = models.IntegerField(_("points (signés)"))
    restant = models.PositiveIntegerField(default=0)  # lots de gain uniquement
    dette = models.PositiveIntegerField(default=0)  # retrait non couvert par le solde, absorbé par les gains suivants
    expire_le = models.DateTimeField(null=True, blank=True)
    commande = models.ForeignKey("orders.Commande", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    parrainage = models.ForeignKey(
        "loyalty.Parrainage", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    recompense = models.ForeignKey(Recompense, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    promotion = models.ForeignKey(
        "promotions.Promotion", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    motif = models.CharField(max_length=200, blank=True)
    acteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le", "-id"]
        indexes = [models.Index(fields=["client", "type", "expire_le"])]
        constraints = [
            # Une seule attribution par commande : la livraison peut être rejouée sans doubler les points.
            models.UniqueConstraint(
                fields=["commande"], condition=models.Q(type="gain"), name="fidelite_un_gain_par_commande"
            ),
            models.CheckConstraint(
                condition=~models.Q(type="gain") | models.Q(points__gt=0), name="fidelite_gain_positif"
            ),
            # Une seule récompense par parrainage et par bénéficiaire (rejeu de la livraison sans doublon).
            models.UniqueConstraint(
                fields=["parrainage", "client"],
                condition=models.Q(type="parrainage"),
                name="fidelite_une_recompense_par_parrainage",
            ),
        ]

    def __str__(self):
        return f"{self.client_id} {self.type} {self.points:+d}"


class CodeParrainage(models.Model):
    client = models.OneToOneField("customers.Client", on_delete=models.CASCADE, related_name="code_parrainage")
    code = models.CharField(max_length=12, unique=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.code


class StatutParrainage(models.TextChoices):
    EN_ATTENTE = "en_attente", _("En attente de première commande")
    CONVERTI = "converti", _("Converti")
    SUSPECT = "suspect", _("À examiner")
    REFUSE = "refuse", _("Refusé")
    ANNULE = "annule", _("Annulé (remboursement)")


class Parrainage(models.Model):
    parrain = models.ForeignKey("customers.Client", on_delete=models.PROTECT, related_name="parrainages")
    filleul = models.OneToOneField("customers.Client", on_delete=models.PROTECT, related_name="parrainage_recu")
    statut = models.CharField(max_length=12, choices=StatutParrainage.choices, default=StatutParrainage.EN_ATTENTE)
    commande = models.ForeignKey("orders.Commande", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    points_parrain = models.PositiveIntegerField(default=0)
    points_filleul = models.PositiveIntegerField(default=0)
    plafond_atteint = models.BooleanField(default=False)
    motif = models.CharField(max_length=200, blank=True)
    decide_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cree_le = models.DateTimeField(auto_now_add=True)
    converti_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le", "-id"]
        constraints = [
            models.CheckConstraint(condition=~models.Q(parrain=models.F("filleul")), name="parrainage_pas_auto"),
        ]

    def __str__(self):
        return f"{self.parrain_id} → {self.filleul_id} ({self.statut})"
