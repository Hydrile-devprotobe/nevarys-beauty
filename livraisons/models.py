"""Livraison et encaissement à la livraison (LOT 03, phase E).

Trois axes indépendants, jamais confondus :
- logistique de la commande (orders.Commande.statut_logistique, historique) ;
- déroulé de la livraison (Livraison : vérification, emballage, livreur, tentatives, retour) ;
- encaissement à la livraison SIMULÉ (Encaissement : dû, déclaré, vérifié, rapproché, écart, refus, retour).

L'encaissement ne modifie jamais `Commande.statut_paiement` : rien n'est marqué payé sur une expédition, une
livraison ou une déclaration. Montants en XAF entiers. Aucune dette client, aucun remboursement automatique, aucun
prestataire, aucun code PIN. Ordre des verrous : Commande → Livraison → Encaissement → CorrectionEncaissement
(→ Variante pour une remise en stock après retour, par inventory.services.ajuster).
"""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Coursier(models.Model):
    """Livreur ou partenaire de livraison, désigné par un libellé interne (aucune donnée personnelle exigée)."""

    libelle = models.CharField(_("libellé interne"), max_length=60, unique=True)
    actif = models.BooleanField(_("actif"), default=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("livreur")
        verbose_name_plural = _("livreurs")
        ordering = ["-actif", "libelle"]

    def __str__(self):
        return self.libelle


class StatutLivraison(models.TextChoices):
    PREPARATION = "preparation", _("En préparation")
    EN_COURS = "en_cours", _("En cours de livraison")
    LIVREE = "livree", _("Livrée")
    ECHEC = "echec", _("Échec, nouvelle tentative possible")
    RETOUR = "retour", _("Retour en cours vers le dépôt")
    RETOURNEE = "retournee", _("Colis revenu au dépôt")


class Livraison(models.Model):
    commande = models.OneToOneField("orders.Commande", on_delete=models.PROTECT, related_name="livraison")
    statut = models.CharField(
        _("statut"), max_length=12, choices=StatutLivraison.choices, default=StatutLivraison.PREPARATION
    )
    articles_verifies_le = models.DateTimeField(null=True, blank=True)
    articles_verifies_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    emballee_le = models.DateTimeField(null=True, blank=True)
    emballee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    coursier = models.ForeignKey(Coursier, null=True, blank=True, on_delete=models.PROTECT, related_name="livraisons")
    affectee_le = models.DateTimeField(null=True, blank=True)
    retour_recu_le = models.DateTimeField(null=True, blank=True)
    retour_recu_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    retour_remis_en_stock = models.BooleanField(default=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("livraison")
        verbose_name_plural = _("livraisons")
        ordering = ["-maj_le"]

    def __str__(self):
        return f"livraison {self.commande_id}"


class Resultat(models.TextChoices):
    LIVREE = "livree", _("Remise au client")
    ABSENT = "absent", _("Client absent ou injoignable")
    ADRESSE = "adresse", _("Adresse introuvable")
    REPORTEE = "reportee", _("Reportée à la demande du client")
    REFUS = "refus", _("Refus du colis par le client")


ECHECS = (Resultat.ABSENT, Resultat.ADRESSE, Resultat.REPORTEE, Resultat.REFUS)


class Preuve(models.TextChoices):
    """Preuve minimale de livraison : aucune photo, signature ni pièce d'identité conservée."""

    MAIN_PROPRE = "main_propre", _("Remise en main propre confirmée par le livreur")
    TIERS = "tiers", _("Remise à une personne désignée par le client (au téléphone)")


class TentativeLivraison(models.Model):
    livraison = models.ForeignKey(Livraison, on_delete=models.PROTECT, related_name="tentatives")
    numero = models.PositiveSmallIntegerField()
    resultat = models.CharField(_("résultat"), max_length=10, choices=Resultat.choices)
    preuve = models.CharField(_("preuve"), max_length=12, choices=Preuve.choices, blank=True)
    commentaire = models.CharField(_("commentaire (sans donnée personnelle)"), max_length=120, blank=True)
    par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    le = models.DateTimeField(auto_now_add=True)
    cle_idempotence = models.CharField(max_length=64, unique=True)

    class Meta:
        ordering = ["livraison", "numero"]
        constraints = [models.UniqueConstraint(fields=["livraison", "numero"], name="tentative_numero_unique")]

    def __str__(self):
        return f"tentative {self.numero} ({self.resultat})"


class StatutEncaissement(models.TextChoices):
    DU = "du", _("Montant dû à la livraison")
    DECLARE = "declare", _("Encaissement déclaré par le livreur (non vérifié)")
    VERIFIE = "verifie", _("Fonds reçus et vérifiés par la Finance")
    RAPPROCHE = "rapproche", _("Rapproché")
    ECART = "ecart", _("Écart à traiter")
    REFUSE = "refuse", _("Refus du client : rien n'est dû")
    RETOURNE = "retourne", _("Colis retourné : rien n'est dû")
    # LOT 04 (R-48) : écart résolu par décision motivée à double validation ; l'historique reste intact.
    ECART_CLOS = "ecart_clos", _("Écart résolu (décision motivée)")


class ModeDeclare(models.TextChoices):
    ESPECES = "especes", _("Espèces remises au livreur")
    MOBILE_HORS_PLATEFORME = "mobile_hors", _("Mobile Money hors plateforme (déclaratif, non vérifié)")


class Encaissement(models.Model):
    commande = models.OneToOneField("orders.Commande", on_delete=models.PROTECT, related_name="encaissement")
    montant_du = models.PositiveIntegerField(_("montant dû (XAF)"))
    statut = models.CharField(
        _("statut"), max_length=10, choices=StatutEncaissement.choices, default=StatutEncaissement.DU
    )
    montant_declare = models.PositiveIntegerField(_("montant déclaré (XAF)"), null=True, blank=True)
    mode_declare = models.CharField(_("mode déclaré"), max_length=12, choices=ModeDeclare.choices, blank=True)
    reference_declaree = models.CharField(_("référence déclarée"), max_length=60, blank=True)
    declare_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    declare_le = models.DateTimeField(null=True, blank=True)
    cle_declaration = models.CharField(max_length=64, unique=True, null=True, blank=True)
    montant_recu = models.PositiveIntegerField(_("montant reçu en caisse (XAF)"), null=True, blank=True)
    verifie_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    verifie_le = models.DateTimeField(null=True, blank=True)
    rapproche_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    rapproche_le = models.DateTimeField(null=True, blank=True)
    reference_rapprochement = models.CharField(_("référence de rapprochement"), max_length=60, blank=True)
    simulation = models.BooleanField(default=True, editable=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("encaissement à la livraison")
        verbose_name_plural = _("encaissements à la livraison")
        ordering = ["-maj_le"]
        constraints = [
            models.CheckConstraint(condition=models.Q(montant_du__gt=0), name="encaissement_montant_du_positif"),
            models.CheckConstraint(condition=models.Q(simulation=True), name="encaissement_simulation_seulement"),
        ]

    def __str__(self):
        return f"encaissement {self.commande_id} ({self.statut})"

    @property
    def ecart(self):
        reference = self.montant_recu if self.montant_recu is not None else self.montant_declare
        return None if reference is None else reference - self.montant_du


class StatutCorrection(models.TextChoices):
    DEMANDEE = "demandee", _("Demandée")
    APPROUVEE = "approuvee", _("Approuvée et appliquée")
    REFUSEE = "refusee", _("Refusée")


class CorrectionEncaissement(models.Model):
    """Correction financière motivée : demandeur ≠ approbateur, avant/après conservés, jamais supprimée."""

    encaissement = models.ForeignKey(Encaissement, on_delete=models.PROTECT, related_name="corrections")
    avant = models.PositiveIntegerField(_("montant reçu avant (XAF)"), null=True, blank=True)
    apres = models.PositiveIntegerField(_("montant reçu après (XAF)"))
    motif = models.CharField(_("motif"), max_length=200)
    statut = models.CharField(max_length=10, choices=StatutCorrection.choices, default=StatutCorrection.DEMANDEE)
    demandee_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    demandee_le = models.DateTimeField(auto_now_add=True)
    decidee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decidee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-demandee_le"]
        constraints = [
            models.UniqueConstraint(
                fields=["encaissement"],
                condition=models.Q(statut="demandee"),
                name="une_correction_en_attente_par_encaissement",
            )
        ]

    def __str__(self):
        return f"correction {self.pk} ({self.statut})"


class NatureEcart(models.TextChoices):
    """Décision de clôture d'un écart simulé. Aucune de ces natures ne marque la commande payée, ne crée de dette
    automatique ni de remboursement automatique : la décision est un constat motivé, la suite est manuelle."""

    MANQUANT_ACCEPTE = "manquant_accepte", _("Manquant constaté et pris en charge par l'entreprise")
    A_RECOUVRER = "a_recouvrer", _("Manquant à recouvrer hors plateforme")
    EXCEDENT_A_RENDRE = "excedent_a_rendre", _("Excédent à restituer manuellement")


class ResolutionEcart(models.Model):
    """R-48 : résolution motivée d'un écart d'encaissement (simulé). Demandeur ≠ approbateur ≠ déclarant ≠ vérificateur,
    écart conservé en entier (signé), jamais supprimée, une seule en attente par encaissement."""

    encaissement = models.ForeignKey(Encaissement, on_delete=models.PROTECT, related_name="resolutions")
    nature = models.CharField(_("nature"), max_length=20, choices=NatureEcart.choices)
    ecart = models.IntegerField(_("écart constaté (XAF, reçu − dû, signé)"))
    motif = models.CharField(_("motif"), max_length=200)
    statut = models.CharField(max_length=10, choices=StatutCorrection.choices, default=StatutCorrection.DEMANDEE)
    demandee_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    demandee_le = models.DateTimeField(auto_now_add=True)
    decidee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decidee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-demandee_le"]
        constraints = [
            models.UniqueConstraint(
                fields=["encaissement"],
                condition=models.Q(statut="demandee"),
                name="une_resolution_en_attente_par_encaissement",
            ),
            models.CheckConstraint(condition=~models.Q(ecart=0), name="resolution_ecart_non_nul"),
        ]

    def __str__(self):
        return f"résolution {self.pk} ({self.statut})"
