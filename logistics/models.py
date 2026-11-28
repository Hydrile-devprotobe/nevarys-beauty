"""Logistique avancée (D15) : checklist de préparation, inventaire physique avec écarts motivés, suggestions de
réapprovisionnement, import catalogue contrôlé. Aucun écrasement direct du stock : tout passe par des mouvements
motivés ; aucune commande fournisseur automatique ; le retrait en point reste désactivé tant qu'aucun point réel
n'est validé."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class ParametresLogistique(models.Model):
    """Ligne unique (pk=1) : valeurs de recette modifiables par la Direction."""

    checklist_obligatoire = models.BooleanField(_("checklist obligatoire avant expédition"), default=False)
    seuil_ecart_validation = models.PositiveIntegerField(
        _("écart d'inventaire nécessitant la Direction (unités)"), default=5
    )
    jours_couverture = models.PositiveSmallIntegerField(
        _("jours de couverture visés au réapprovisionnement"), default=30
    )
    retrait_actif = models.BooleanField(_("retrait en point proposé aux clients"), default=False)

    def __str__(self):
        return "Paramètres logistiques"

    @classmethod
    def charger(cls):
        return cls.objects.get_or_create(pk=1)[0]


ITEMS_CHECKLIST = (
    ("articles", _("Articles prélevés conformes à la commande")),
    ("qualite", _("État et qualité vérifiés (aucun défaut, emballage d'origine intact)")),
    ("emballage", _("Colis protégé et scellé")),
    ("etiquette", _("Étiquette de livraison apposée et lisible")),
    ("document", _("Justificatif joint")),
)


class ChecklistPreparation(models.Model):
    commande = models.OneToOneField("orders.Commande", on_delete=models.CASCADE, related_name="checklist")
    items = models.JSONField(default=dict)  # {cle: {"fait": bool, "par": "...", "le": "iso"}}
    maj_le = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"checklist {self.commande_id}"


class StatutInventaire(models.TextChoices):
    OUVERT = "ouvert", _("En cours")
    CLOS = "clos", _("Clos")


class Inventaire(models.Model):
    statut = models.CharField(
        max_length=6, choices=StatutInventaire.choices, default=StatutInventaire.OUVERT, db_index=True
    )
    note = models.CharField(_("périmètre ou note"), max_length=200, blank=True)
    cree_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)
    clos_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    clos_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le", "-id"]

    def __str__(self):
        return f"inventaire {self.pk}"


class LigneInventaire(models.Model):
    inventaire = models.ForeignKey(Inventaire, on_delete=models.CASCADE, related_name="lignes")
    variante = models.ForeignKey("catalog.Variante", on_delete=models.PROTECT, related_name="+")
    theorique = models.IntegerField(_("stock théorique à l'ouverture"))
    compte = models.IntegerField(_("quantité comptée"), null=True, blank=True)
    motif = models.CharField(_("motif de l'écart"), max_length=200, blank=True)

    class Meta:
        ordering = ["variante__sku"]
        constraints = [
            models.UniqueConstraint(fields=["inventaire", "variante"], name="ligne_inventaire_unique"),
            models.CheckConstraint(
                condition=models.Q(compte__isnull=True) | models.Q(compte__gte=0), name="compte_positif"
            ),
        ]

    def __str__(self):
        return f"{self.variante_id}: {self.compte}/{self.theorique}"

    @property
    def ecart(self):
        return None if self.compte is None else self.compte - self.theorique


class StatutDemande(models.TextChoices):
    PROPOSEE = "proposee", _("Proposée")
    COMMANDEE = "commandee", _("Commandée (hors plateforme)")
    RECUE = "recue", _("Reçue")
    ANNULEE = "annulee", _("Annulée")


class DemandeReappro(models.Model):
    """Suivi manuel : la plateforme ne passe aucune commande fournisseur."""

    variante = models.ForeignKey("catalog.Variante", on_delete=models.PROTECT, related_name="+")
    quantite = models.PositiveIntegerField()
    statut = models.CharField(
        max_length=10, choices=StatutDemande.choices, default=StatutDemande.PROPOSEE, db_index=True
    )
    note = models.CharField(max_length=200, blank=True)
    cree_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-cree_le"]
        constraints = [models.CheckConstraint(condition=models.Q(quantite__gte=1), name="demande_quantite_positive")]

    def __str__(self):
        return f"{self.variante_id} × {self.quantite}"


class ImportProduits(models.Model):
    """Journal d'un import contrôlé : analysé (aperçu), appliqué ou abandonné."""

    nom_fichier = models.CharField(max_length=120)
    lignes = models.JSONField(default=list)  # lignes validées (fichier analysé)
    erreurs = models.JSONField(default=list)
    statut = models.CharField(max_length=10, default="analyse")  # analyse | applique | abandonne
    produits_crees = models.PositiveIntegerField(default=0)
    variantes_creees = models.PositiveIntegerField(default=0)
    par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)
    applique_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le"]

    def __str__(self):
        return self.nom_fichier
