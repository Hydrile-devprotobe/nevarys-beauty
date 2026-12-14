"""Commissions d'affiliation : règles versionnées, sous-ledger en partie double (append-only), projections métier.

PÉRIMÈTRE LOT 05 : SIMULATION. Aucun argent réel, aucun retrait, aucun fournisseur Mobile Money, aucune promesse de
gain. Les paramètres (taux, délai, arrondi, plafond, base) sont des HYPOTHÈSES configurables, pas des décisions
commerciales ; sans règle approuvée ET interrupteur activé, rien n'est calculé.

Sous-ledger OPÉRATIONNEL, distinct de la comptabilité statutaire (SYSCOHADA) : il trace ce que la plateforme
devrait à un affilié selon une règle simulée ; il ne produit ni pièce comptable, ni déclaration fiscale.
Montants : entiers XAF (aucun float, aucune décimale).
"""

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

DEVISE = "XAF"


class ParametresCommission(models.Model):
    """Interrupteurs globaux (une seule ligne). Tout est désactivé par défaut."""

    programme_actif = models.BooleanField(_("calcul des commissions activé (simulation)"), default=False)
    bloque_par_rapprochement = models.BooleanField(_("arrêt sûr : validations suspendues"), default=False)
    motif_blocage = models.CharField(max_length=200, blank=True)
    seuil_velocite_24h = models.PositiveSmallIntegerField(
        _("signal : attributions par affilié en 24 h au-delà de"), default=20
    )
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("paramètres des commissions")
        constraints = [models.CheckConstraint(condition=Q(pk=1), name="parametres_commission_singleton")]

    def __str__(self):
        return "Paramètres des commissions"

    @classmethod
    def courants(cls):
        obj, _cree = cls.objects.get_or_create(pk=1)
        return obj


class StatutRegle(models.TextChoices):
    BROUILLON = "brouillon", _("Proposée (non approuvée)")
    APPROUVEE = "approuvee", _("Approuvée (hypothèse de simulation)")
    RETIREE = "retiree", _("Retirée")


class Arrondi(models.TextChoices):
    INFERIEUR = "inferieur", _("À l'unité inférieure (jamais au-delà du calcul exact)")
    PLUS_PROCHE = "plus_proche", _("À l'unité la plus proche (0,5 vers le haut)")


class RegleCommission(models.Model):
    """Version de règle : immuable après approbation (trigger PostgreSQL), jamais rétroactive (effet ≥ approbation)."""

    version = models.CharField(_("version"), max_length=24, unique=True)
    taux_pour_dix_mille = models.PositiveIntegerField(_("taux (pour dix mille)"))
    inclure_livraison = models.BooleanField(_("frais de livraison inclus dans la base"), default=False)
    base_hors_taxes = models.BooleanField(_("base hors taxes incluses"), default=True)
    exclure_carte_cadeau = models.BooleanField(_("part réglée par carte cadeau exclue"), default=True)
    plafond_par_vente = models.PositiveIntegerField(_("plafond par vente (XAF)"), null=True, blank=True)
    delai_validation_jours = models.PositiveSmallIntegerField(_("délai de validation (jours)"))
    arrondi = models.CharField(_("arrondi"), max_length=12, choices=Arrondi.choices, default=Arrondi.INFERIEUR)
    effet_le = models.DateTimeField(_("s'applique aux ventes éligibles à partir du"))
    statut = models.CharField(max_length=10, choices=StatutRegle.choices, default=StatutRegle.BROUILLON)
    motif = models.CharField(_("justification de la proposition"), max_length=300)
    proposee_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    proposee_le = models.DateTimeField(default=timezone.now)
    approuvee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    approuvee_le = models.DateTimeField(null=True, blank=True)
    retiree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    retiree_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("règle de commission")
        ordering = ["-effet_le", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(taux_pour_dix_mille__gt=0) & Q(taux_pour_dix_mille__lte=3000), name="regle_taux_borne"
            ),
            models.CheckConstraint(condition=Q(delai_validation_jours__lte=365), name="regle_delai_borne"),
            models.CheckConstraint(
                condition=Q(plafond_par_vente__isnull=True) | Q(plafond_par_vente__gt=0), name="regle_plafond_positif"
            ),
            models.CheckConstraint(
                condition=Q(approuvee_par__isnull=True) | ~Q(approuvee_par=F("proposee_par")),
                name="regle_quatre_yeux",
            ),
            models.CheckConstraint(
                condition=~Q(statut="approuvee") | (Q(approuvee_par__isnull=False) & Q(approuvee_le__isnull=False)),
                name="regle_approuvee_tracee",
            ),
        ]

    def __str__(self):
        return f"Règle {self.version} ({self.get_statut_display()})"

    @property
    def taux_affiche(self):
        entier, reste = divmod(self.taux_pour_dix_mille, 100)
        return f"{entier},{reste:02d} %" if reste else f"{entier} %"


# --- Sous-ledger en partie double ---------------------------------------------------------------------------


class NatureCompte(models.TextChoices):
    CHARGE = "charge", _("Charge de commissions (simulée)")
    ATTENTE = "attente", _("Commissions en attente de validation (dû simulé)")
    DISPONIBLE = "disponible", _("Commissions validées, disponibles (dû simulé, non retirable)")
    CREANCE = "creance", _("Créance sur l'affilié (dette à arbitrer)")
    # LOT 06 (retraits SIMULÉS) : fonds réservés à un retrait, total versé (net), frais retenus (compte global).
    RESERVE = "reserve", _("Réservé à un retrait (dû simulé, en cours de décaissement)")
    VERSE = "verse", _("Total versé à l'affilié (net, simulé)")
    FRAIS = "frais", _("Frais de retrait retenus (simulés)")


# Sens normal du solde : débiteur pour la charge et la créance, créditeur pour les dettes envers l'affilié.
SENS_NORMAL = {
    NatureCompte.CHARGE: "debit",
    NatureCompte.CREANCE: "debit",
    NatureCompte.ATTENTE: "credit",
    NatureCompte.DISPONIBLE: "credit",
    NatureCompte.RESERVE: "credit",
    NatureCompte.VERSE: "credit",
    NatureCompte.FRAIS: "credit",
}

NATURES_GLOBALES = (NatureCompte.CHARGE, NatureCompte.FRAIS)


class Compte(models.Model):
    code = models.CharField(max_length=40, unique=True)
    nature = models.CharField(max_length=10, choices=NatureCompte.choices)
    affilie = models.ForeignKey(
        "affiliation.Affilie", null=True, blank=True, on_delete=models.PROTECT, related_name="comptes_commission"
    )
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("compte du sous-ledger")
        constraints = [
            models.CheckConstraint(
                condition=(Q(nature__in=["charge", "frais"]) & Q(affilie__isnull=True))
                | (~Q(nature__in=["charge", "frais"]) & Q(affilie__isnull=False)),
                name="compte_affilie_selon_nature",
            ),
            models.UniqueConstraint(fields=["nature", "affilie"], name="un_compte_par_nature_et_affilie"),
            models.UniqueConstraint(fields=["nature"], condition=Q(affilie__isnull=True), name="un_compte_de_charge"),
        ]

    def __str__(self):
        return self.code


class TypeEcriture(models.TextChoices):
    CALCUL = "calcul", _("Commission calculée (en attente)")
    VALIDATION = "validation", _("Commission validée (disponible)")
    REDUCTION = "reduction", _("Réduction (remboursement partiel, retour)")
    REPRISE = "reprise", _("Reprise (réduction devenue sans objet)")
    ANNULATION = "annulation", _("Annulation compensatoire")
    # LOT 06 : mouvements d'un retrait SIMULÉ (jamais rattachés à une commission).
    RETRAIT_RESERVE = "ret_reserve", _("Retrait : fonds réservés")
    RETRAIT_LIBERE = "ret_libere", _("Retrait : fonds libérés (rejet, annulation ou échec définitif)")
    RETRAIT_REGLE = "ret_regle", _("Retrait : réglé (succès vérifié)")
    RETRAIT_REGULARISE = "ret_regularise", _("Retrait : succès tardif régularisé (décision à quatre yeux)")


class Ecriture(models.Model):
    """Écriture du journal : APPEND-ONLY (triggers), équilibrée par devise (contrainte différée), idempotente
    (clé d'événement unique). Une correction est toujours une nouvelle écriture qui référence la précédente."""

    cle_evenement = models.CharField(max_length=160, unique=True)
    type = models.CharField(max_length=16, choices=TypeEcriture.choices)
    commission = models.ForeignKey(
        "Commission", null=True, blank=True, on_delete=models.PROTECT, related_name="ecritures"
    )
    commande = models.ForeignKey("orders.Commande", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    attribution = models.ForeignKey(
        "affiliation.AttributionVente", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    regle = models.ForeignKey(RegleCommission, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    compensee = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="compensations")
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    auteur_libelle = models.CharField(max_length=40, blank=True)
    motif = models.CharField(max_length=200)
    # Revue comptable C4 : pièce(s) source de l'écriture (ex. remboursements pris en compte), sans donnée personnelle.
    reference_source = models.CharField(max_length=120, blank=True)
    retrait_ref = models.CharField(_("référence du retrait (LOT 06)"), max_length=40, blank=True, db_index=True)
    empreinte = models.CharField(max_length=64)
    simulation = models.BooleanField(default=True, editable=False)
    transaction_id = models.BigIntegerField(null=True, editable=False)  # posé par trigger (lignes même transaction)
    cree_le = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        verbose_name = _("écriture du sous-ledger")
        ordering = ["cree_le", "id"]
        constraints = [models.CheckConstraint(condition=Q(simulation=True), name="ecriture_simulation_seulement")]

    def __str__(self):
        return f"Écriture {self.pk} ({self.type})"


class Sens(models.TextChoices):
    DEBIT = "debit", _("Débit")
    CREDIT = "credit", _("Crédit")


class LigneEcriture(models.Model):
    ecriture = models.ForeignKey(Ecriture, on_delete=models.PROTECT, related_name="lignes")
    compte = models.ForeignKey(Compte, on_delete=models.PROTECT, related_name="lignes")
    sens = models.CharField(max_length=6, choices=Sens.choices)
    montant = models.PositiveBigIntegerField()
    devise = models.CharField(max_length=3, default=DEVISE)

    class Meta:
        verbose_name = _("ligne d'écriture")
        constraints = [
            models.CheckConstraint(condition=Q(montant__gt=0), name="ligne_montant_positif"),
            models.CheckConstraint(condition=Q(devise="XAF"), name="ligne_devise_xaf"),
            models.CheckConstraint(condition=Q(sens__in=["debit", "credit"]), name="ligne_sens_valide"),
        ]
        indexes = [models.Index(fields=["compte", "sens"])]

    def __str__(self):
        return f"{self.sens} {self.montant} {self.devise} · {self.compte}"


# --- Projections métier --------------------------------------------------------------------------------------


class StatutCommission(models.TextChoices):
    EN_ATTENTE = "en_attente", _("Calculée, en attente de validation")
    DISPONIBLE = "disponible", _("Validée (simulée, non retirable)")
    ANNULEE = "annulee", _("Annulée (compensée)")


class Commission(models.Model):
    """Projection d'une commission. Les MONTANTS font foi dans le ledger ; `montant_net` en est une copie
    contrôlée par le rapprochement. Une génération par affilié effectif : une correction d'attribution annule la
    commission précédente (écritures compensatoires) et en crée une nouvelle (génération suivante)."""

    cle = models.CharField(max_length=80, unique=True)  # commande:affilié:génération
    commande = models.ForeignKey("orders.Commande", on_delete=models.PROTECT, related_name="commissions_affilie")
    attribution = models.ForeignKey("affiliation.AttributionVente", on_delete=models.PROTECT, related_name="+")
    affilie = models.ForeignKey("affiliation.Affilie", on_delete=models.PROTECT, related_name="commissions")
    regle = models.ForeignKey(RegleCommission, on_delete=models.PROTECT, related_name="commissions")
    generation = models.PositiveSmallIntegerField(default=1)
    base_initiale = models.PositiveIntegerField()
    montant_initial = models.PositiveIntegerField()
    montant_net = models.PositiveIntegerField()
    statut = models.CharField(max_length=10, choices=StatutCommission.choices, default=StatutCommission.EN_ATTENTE)
    eligible_le = models.DateTimeField()
    disponible_a_partir_du = models.DateTimeField()
    validation_bloquee = models.CharField(_("validation suspendue (motif)"), max_length=120, blank=True)
    # Revue fraude n° 6 : gel HUMAIN d'une commission (signal de fraude), levé par une AUTRE personne habilitée.
    gelee_le = models.DateTimeField(null=True, blank=True)
    gelee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    motif_gel = models.CharField(max_length=200, blank=True)
    validee_le = models.DateTimeField(null=True, blank=True)
    annulee_le = models.DateTimeField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("commission (simulation)")
        ordering = ["-cree_le", "-id"]
        permissions = [
            ("voir_commissions", _("Voir les commissions, le ledger et le rapprochement (simulation)")),
            ("traiter_commissions", _("Lancer le traitement idempotent des événements de commission")),
            ("proposer_regles_commission", _("Proposer une version de règle de commission")),
            ("approuver_regles_commission", _("Approuver ou retirer une règle (jamais la sienne)")),
            ("demander_correction_attribution", _("Demander une correction d'attribution motivée")),
            ("approuver_correction_attribution", _("Décider une correction d'attribution (jamais la sienne)")),
            ("rapprocher_commissions", _("Lancer et consigner un rapprochement, lever un arrêt sûr")),
            ("gerer_dossiers_apres_vente", _("Suivre les écarts clos et les dossiers de remboursement simulés")),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["commande"], condition=~Q(statut="annulee"), name="une_commission_active_par_commande"
            ),
            models.CheckConstraint(condition=Q(montant_net__lte=F("montant_initial")), name="commission_net_borne"),
            models.CheckConstraint(condition=~Q(statut="annulee") | Q(montant_net=0), name="commission_annulee_a_zero"),
        ]

    def __str__(self):
        return f"Commission {self.cle} ({self.get_statut_display()})"


class HistoriqueCommission(models.Model):
    """Journal append-only des changements d'état d'une commission (trigger)."""

    commission = models.ForeignKey(Commission, on_delete=models.PROTECT, related_name="historique")
    de = models.CharField(max_length=10, blank=True)
    vers = models.CharField(max_length=10)
    net_avant = models.PositiveIntegerField(default=0)
    net_apres = models.PositiveIntegerField(default=0)
    ecriture = models.ForeignKey(Ecriture, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    motif = models.CharField(max_length=200)
    par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    cree_le = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["cree_le", "id"]

    def __str__(self):
        return f"{self.commission_id} : {self.de} → {self.vers}"


class StatutDecision(models.TextChoices):
    DEMANDEE = "demandee", _("Demandée")
    APPROUVEE = "approuvee", _("Approuvée")
    REFUSEE = "refusee", _("Refusée")


class CorrectionAttribution(models.Model):
    """R-55 : correction COMPENSATOIRE d'une attribution, jamais une réécriture. L'attribution d'origine reste
    intacte ; la décision désigne l'affilié EFFECTIF (ou aucun, pour un retrait). Quatre yeux, motif et preuve."""

    attribution = models.ForeignKey(
        "affiliation.AttributionVente", on_delete=models.PROTECT, related_name="corrections"
    )
    ancien_affilie = models.ForeignKey("affiliation.Affilie", on_delete=models.PROTECT, related_name="+")
    nouvel_affilie = models.ForeignKey(
        "affiliation.Affilie", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    motif = models.CharField(max_length=300)
    preuve = models.CharField(_("référence de la preuve"), max_length=200)
    statut = models.CharField(max_length=10, choices=StatutDecision.choices, default=StatutDecision.DEMANDEE)
    demandee_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    demandee_le = models.DateTimeField(default=timezone.now)
    decidee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decidee_le = models.DateTimeField(null=True, blank=True)
    motif_decision = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-demandee_le", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["attribution"], condition=Q(statut="demandee"), name="une_correction_en_attente_par_attribution"
            ),
            models.CheckConstraint(
                condition=Q(decidee_par__isnull=True) | ~Q(decidee_par=F("demandee_par")), name="correction_quatre_yeux"
            ),
            models.CheckConstraint(
                condition=Q(nouvel_affilie__isnull=True) | ~Q(nouvel_affilie=F("ancien_affilie")),
                name="correction_change_d_affilie",
            ),
        ]

    def __str__(self):
        return f"Correction {self.pk} ({self.statut})"


class ControleRapprochement(models.Model):
    """Trace d'un rapprochement consigné (le rapprochement lui-même est en lecture seule)."""

    lance_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    lance_le = models.DateTimeField(default=timezone.now)
    critiques = models.PositiveIntegerField(default=0)
    avertissements = models.PositiveIntegerField(default=0)
    resume = models.JSONField(default=list)
    arret_sur = models.BooleanField(default=False)

    class Meta:
        ordering = ["-lance_le", "-id"]

    def __str__(self):
        return f"Rapprochement {self.pk} ({self.critiques} critique(s))"


# --- R-57 / R-58 : suivi après-vente simulé ------------------------------------------------------------------


class SuiviEcartClos(models.Model):
    """R-57 : suivi d'un écart clos « à recouvrer » ou « à restituer » (aucune action réelle dans l'outil)."""

    resolution = models.OneToOneField("livraisons.ResolutionEcart", on_delete=models.PROTECT, related_name="suivi")
    statut = models.CharField(
        max_length=10, choices=[("ouvert", _("À suivre")), ("solde", _("Soldé hors plateforme"))], default="ouvert"
    )
    note = models.CharField(max_length=200, blank=True)
    solde_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    solde_le = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Suivi {self.resolution_id} ({self.statut})"


class DossierRemboursementSimule(models.Model):
    """R-58 / R-49 : dossier de remboursement ou d'ajustement d'une commande payée puis retournée. SIMULÉ : la
    décision ne rembourse rien ; l'exécution reste la procédure manuelle existante (paiements), hors de ce lot."""

    commande = models.ForeignKey("orders.Commande", on_delete=models.PROTECT, related_name="dossiers_simules")
    action = models.CharField(
        max_length=14,
        choices=[
            ("remboursement", _("Remboursement à exécuter manuellement")),
            ("nouvel_envoi", _("Nouvel envoi (nouvelle commande)")),
            ("avoir", _("Avoir à proposer au client")),
        ],
    )
    montant_propose = models.PositiveIntegerField()
    motif = models.CharField(max_length=300)
    statut = models.CharField(max_length=10, choices=StatutDecision.choices, default=StatutDecision.DEMANDEE)
    demande_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    demande_le = models.DateTimeField(default=timezone.now)
    decide_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decide_le = models.DateTimeField(null=True, blank=True)
    simulation = models.BooleanField(default=True, editable=False)

    class Meta:
        ordering = ["-demande_le", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["commande"], condition=Q(statut="demandee"), name="un_dossier_en_attente_par_commande"
            ),
            models.CheckConstraint(
                condition=Q(decide_par__isnull=True) | ~Q(decide_par=F("demande_par")), name="dossier_quatre_yeux"
            ),
            models.CheckConstraint(condition=Q(simulation=True), name="dossier_simulation_seulement"),
        ]

    def __str__(self):
        return f"Dossier {self.pk} ({self.statut})"


# --- LOT 06 : activation sensible à quatre yeux ------------------------------------------------------------------


class CibleActivation(models.TextChoices):
    PROGRAMME = "programme", _("Calcul simulé des commissions")
    RETRAITS = "retraits", _("Retraits simulés des affiliés")


class StatutActivation(models.TextChoices):
    DEMANDEE = "demandee", _("Demandée")
    APPROUVEE = "approuvee", _("Approuvée")
    REFUSEE = "refusee", _("Refusée")
    EXPIREE = "expiree", _("Expirée sans décision")


class ActivationSensible(models.Model):
    """Demande d'activation d'une fonction financière (simulée) : proposée par une personne, approuvée par une AUTRE.
    La désactivation, sûre, reste possible par une seule personne motivée (voir services)."""

    cible = models.CharField(max_length=12, choices=CibleActivation.choices)
    statut = models.CharField(max_length=10, choices=StatutActivation.choices, default=StatutActivation.DEMANDEE)
    motif = models.CharField(max_length=200)
    demandee_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    demandee_le = models.DateTimeField(default=timezone.now)
    decidee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decidee_le = models.DateTimeField(null=True, blank=True)
    motif_decision = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = _("activation sensible")
        ordering = ["-demandee_le"]
        constraints = [
            models.CheckConstraint(
                condition=Q(decidee_par__isnull=True) | ~Q(decidee_par=F("demandee_par")), name="activation_quatre_yeux"
            ),
            models.CheckConstraint(
                condition=Q(statut__in=["demandee", "expiree"]) | Q(decidee_par__isnull=False),
                name="activation_decision_tracee",
            ),
            models.UniqueConstraint(
                fields=["cible"], condition=Q(statut="demandee"), name="une_activation_en_attente_par_cible"
            ),
        ]

    def __str__(self):
        return f"{self.get_cible_display()} ({self.get_statut_display()})"
