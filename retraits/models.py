"""LOT 06 — Retraits d'affiliés en SIMULATION LOCALE. Aucun prestataire réel, aucun argent réel, aucune donnée réelle.

Le solde retirable est DÉRIVÉ du sous-ledger (commissions) : jamais une commission en attente. Chaque demande réserve
atomiquement des fonds (écriture équilibrée), traverse une double validation par des personnes distinctes, puis est
soumise à un adaptateur (simulateur local). Un succès n'est enregistré que sur une preuve authentifiée et concordante.
"""

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

DEVISE = "XAF"


class ParametresRetrait(models.Model):
    """Interrupteur et HYPOTHÈSES configurables (une seule ligne). Tout est désactivé et non décidé par défaut ;
    aucune valeur ci-dessous n'est une décision commerciale (dossier B, Q15)."""

    actif = models.BooleanField(_("retraits simulés activés"), default=False)
    version = models.PositiveIntegerField(default=1)
    frais_fixe = models.PositiveIntegerField(_("frais fixes (XAF) — hypothèse"), default=0)
    frais_pour_dix_mille = models.PositiveIntegerField(
        _("frais proportionnels (pour dix mille) — hypothèse"), default=100
    )
    montant_minimum = models.PositiveIntegerField(_("montant minimum (XAF) — hypothèse"), default=2000)
    montant_maximum = models.PositiveIntegerField(_("montant maximum par retrait (XAF) — hypothèse"), default=200000)
    plafond_journalier = models.PositiveIntegerField(
        _("plafond journalier par affilié (XAF) — hypothèse"), default=300000
    )
    delai_beneficiaire_heures = models.PositiveSmallIntegerField(
        _("délai avant usage d'un nouveau bénéficiaire"), default=24
    )
    delai_incertitude_minutes = models.PositiveSmallIntegerField(_("délai sans réponse avant incertitude"), default=30)
    jours_reserve_ancienne = models.PositiveSmallIntegerField(
        _("alerte : fonds réservés depuis plus de (jours)"), default=7
    )
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("paramètres des retraits")
        constraints = [models.CheckConstraint(condition=Q(pk=1), name="parametres_retrait_singleton")]

    def __str__(self):
        return "Paramètres des retraits"

    @classmethod
    def courants(cls):
        obj, _cree = cls.objects.get_or_create(pk=1)
        return obj

    def frais_pour(self, montant_brut):
        """Frais entiers (arrondi à l'unité SUPÉRIEURE : jamais en défaveur de la plateforme sans décision)."""
        proportionnels = -(-montant_brut * self.frais_pour_dix_mille // 10000)
        return self.frais_fixe + proportionnels


class OperateurMobile(models.TextChoices):
    MTN = "mtn", "MTN MoMo"
    ORANGE = "orange", "Orange Money"


class StatutBeneficiaire(models.TextChoices):
    A_VERIFIER = "a_verifier", _("À vérifier")
    VERIFIE = "verifie", _("Vérifié")
    REMPLACE = "remplace", _("Remplacé")


class BeneficiaireRetrait(models.Model):
    """Numéro Mobile Money FICTIF propre à l'affilié. Jamais de PIN, d'OTP opérateur ni de document."""

    affilie = models.ForeignKey("affiliation.Affilie", on_delete=models.PROTECT, related_name="beneficiaires_retrait")
    operateur = models.CharField(max_length=8, choices=OperateurMobile.choices)
    numero = models.CharField(_("numéro (E.164, fictif)"), max_length=16)
    numero_masque = models.CharField(max_length=20)
    statut = models.CharField(max_length=10, choices=StatutBeneficiaire.choices, default=StatutBeneficiaire.A_VERIFIER)
    code_hmac = models.CharField(max_length=64, blank=True, editable=False)
    code_expire_le = models.DateTimeField(null=True, blank=True)
    essais = models.PositiveSmallIntegerField(default=0)
    verifie_le = models.DateTimeField(null=True, blank=True)
    utilisable_des = models.DateTimeField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("bénéficiaire de retrait")
        constraints = [
            models.UniqueConstraint(
                fields=["affilie"], condition=Q(statut="verifie"), name="un_beneficiaire_verifie_par_affilie"
            ),
            models.UniqueConstraint(
                fields=["affilie"], condition=Q(statut="a_verifier"), name="un_beneficiaire_a_verifier_par_affilie"
            ),
        ]

    def __str__(self):
        return f"{self.get_operateur_display()} {self.numero_masque}"


class StatutRetrait(models.TextChoices):
    RESERVE = "reserve", _("Fonds réservés, en attente de revue")
    EN_REVUE = "en_revue", _("Revue faite, en attente d'approbation")
    APPROUVE = "approuve", _("Approuvé, pas encore soumis")
    SOUMIS = "soumis", _("Soumission en cours")
    EN_ATTENTE = "en_attente", _("Accepté par le prestataire, en attente du résultat")
    REUSSI = "reussi", _("Réussi (preuve vérifiée)")
    ECHEC = "echec", _("Échec définitif (fonds libérés)")
    INCERTAIN = "incertain", _("Issue incertaine (fonds conservés)")
    REJETE = "rejete", _("Rejeté (fonds libérés)")
    ANNULE = "annule", _("Annulé (fonds libérés)")


ETATS_FONDS_RESERVES = ("reserve", "en_revue", "approuve", "soumis", "en_attente", "incertain")
ETATS_FINAUX = ("reussi", "echec", "rejete", "annule")


class DemandeRetrait(models.Model):
    reference = models.CharField(max_length=24, unique=True)
    cle_client = models.CharField(_("clé d'idempotence de la demande"), max_length=64)
    affilie = models.ForeignKey("affiliation.Affilie", on_delete=models.PROTECT, related_name="retraits")
    beneficiaire = models.ForeignKey(BeneficiaireRetrait, on_delete=models.PROTECT, related_name="retraits")
    # Bénéficiaire FIGÉ pour cette demande (un changement ultérieur ne la modifie pas).
    operateur = models.CharField(max_length=8)
    numero = models.CharField(max_length=16)
    numero_masque = models.CharField(max_length=20)
    devise = models.CharField(max_length=3, default=DEVISE)
    montant_brut = models.PositiveBigIntegerField()
    frais = models.PositiveBigIntegerField()
    montant_net = models.PositiveBigIntegerField()
    parametres_version = models.PositiveIntegerField()
    statut = models.CharField(
        max_length=10, choices=StatutRetrait.choices, default=StatutRetrait.RESERVE, db_index=True
    )
    revue_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    revue_le = models.DateTimeField(null=True, blank=True)
    approuve_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    approuve_le = models.DateTimeField(null=True, blank=True)
    soumis_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    soumis_le = models.DateTimeField(null=True, blank=True)
    reference_fournisseur = models.CharField(max_length=80, blank=True, db_index=True)
    motif_decision = models.CharField(max_length=200, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True, db_index=True)
    maj_le = models.DateTimeField(auto_now=True)
    cloture_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("demande de retrait")
        ordering = ["-cree_le"]
        permissions = [
            ("voir_retraits", _("Voir les retraits simulés")),
            ("revoir_retraits", _("Première validation (revue) d'un retrait")),
            ("approuver_retraits", _("Seconde validation (approbation) d'un retrait")),
            ("soumettre_retraits", _("Soumettre un retrait approuvé à l'adaptateur (jamais l'approbateur)")),
            ("gerer_incidents_retraits", _("Instruire les incidents de retrait")),
            ("rapprocher_retraits", _("Lancer le rapprochement des retraits")),
        ]
        constraints = [
            models.UniqueConstraint(fields=["affilie", "cle_client"], name="retrait_cle_client_unique"),
            models.CheckConstraint(condition=Q(montant_brut__gt=0), name="retrait_brut_positif"),
            models.CheckConstraint(
                condition=Q(montant_net=F("montant_brut") - F("frais")), name="retrait_net_egal_brut_moins_frais"
            ),
            models.CheckConstraint(condition=Q(frais__lte=F("montant_brut")), name="retrait_frais_bornes"),
            models.CheckConstraint(condition=Q(devise="XAF"), name="retrait_devise_xaf"),
            # Double validation : personnes DISTINCTES (revue, approbation, soumission) quand renseignées.
            models.CheckConstraint(
                condition=Q(approuve_par__isnull=True) | ~Q(approuve_par=F("revue_par")),
                name="retrait_revue_neq_approbation",
            ),
            models.CheckConstraint(
                condition=Q(soumis_par__isnull=True) | ~Q(soumis_par=F("approuve_par")),
                name="retrait_approbation_neq_soumission",
            ),
            models.CheckConstraint(
                condition=Q(soumis_par__isnull=True) | ~Q(soumis_par=F("revue_par")),
                name="retrait_revue_neq_soumission",
            ),
        ]

    def __str__(self):
        return f"{self.reference} · {self.montant_brut} XAF ({self.get_statut_display()})"


class JournalRetrait(models.Model):
    """Historique des transitions : APPEND-ONLY (déclencheurs PostgreSQL, voir la migration)."""

    demande = models.ForeignKey(DemandeRetrait, on_delete=models.PROTECT, related_name="journal")
    de = models.CharField(max_length=10, blank=True)
    vers = models.CharField(max_length=10)
    par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    par_libelle = models.CharField(max_length=40, blank=True)
    motif = models.CharField(max_length=200, blank=True)
    ecriture_cle = models.CharField(max_length=160, blank=True)
    cree_le = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["cree_le", "id"]

    def __str__(self):
        return f"{self.demande_id} : {self.de} → {self.vers}"


class EtatTentative(models.TextChoices):
    EN_COURS = "en_cours", _("Émission en cours (aucune réponse enregistrée)")
    ACCEPTEE = "acceptee", _("Acceptée par le prestataire")
    REFUSEE = "refusee", _("Refusée avant toute opération (preuve de non-exécution)")
    INCERTAINE = "incertaine", _("Issue inconnue (ne jamais ré-émettre à l'aveugle)")


class TentativeVirement(models.Model):
    """Outbox persistante : écrite AVANT l'appel au prestataire, sans verrou SQL pendant l'appel."""

    demande = models.ForeignKey(DemandeRetrait, on_delete=models.PROTECT, related_name="tentatives")
    rang = models.PositiveSmallIntegerField()
    cle = models.CharField(_("référence marchande envoyée (idempotence)"), max_length=60, unique=True)
    etat = models.CharField(max_length=10, choices=EtatTentative.choices, default=EtatTentative.EN_COURS)
    erreur = models.CharField(max_length=200, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    fin_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["demande", "rang"], name="tentative_rang_unique"),
            # Jamais deux émissions ouvertes pour une même demande.
            models.UniqueConstraint(
                fields=["demande"], condition=Q(etat__in=["en_cours", "incertaine"]), name="une_emission_ouverte"
            ),
        ]

    def __str__(self):
        return self.cle


class EvenementRecu(models.Model):
    """Inbox persistante des callbacks du prestataire : dédupliqués, bornés, sans coordonnée."""

    fournisseur = models.CharField(max_length=20)
    cle_dedup = models.CharField(max_length=120, unique=True)
    reference_marchande = models.CharField(max_length=60, blank=True, db_index=True)
    type = models.CharField(max_length=40, blank=True)
    statut_annonce = models.CharField(max_length=20, blank=True)
    montant = models.BigIntegerField(null=True, blank=True)
    devise = models.CharField(max_length=3, blank=True)
    emis_le = models.DateTimeField(null=True, blank=True)
    recu_le = models.DateTimeField(auto_now_add=True)
    traite_le = models.DateTimeField(null=True, blank=True)
    resultat = models.CharField(max_length=60, blank=True)

    def __str__(self):
        return f"{self.fournisseur} {self.cle_dedup}"


class TypeIncident(models.TextChoices):
    CONTRADICTOIRE = "contradictoire", _("Événement contradictoire")
    INCERTITUDE = "incertitude", _("Issue incertaine à investiguer")
    ECART = "ecart", _("Écart de montant, de devise ou de référence")
    SIGNATURE = "signature", _("Notification non authentifiée")


class IncidentRetrait(models.Model):
    demande = models.ForeignKey(
        DemandeRetrait, null=True, blank=True, on_delete=models.PROTECT, related_name="incidents"
    )
    type = models.CharField(max_length=16, choices=TypeIncident.choices)
    detail = models.CharField(max_length=200)
    ouvert_le = models.DateTimeField(default=timezone.now)
    # Résolution proposée par une personne, validée par une AUTRE (jamais de contournement si personne d'autre).
    issue_proposee = models.CharField(max_length=12, blank=True)  # « verse » | « non_execute »
    preuve = models.CharField(max_length=200, blank=True)
    proposee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    proposee_le = models.DateTimeField(null=True, blank=True)
    clos_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    clos_le = models.DateTimeField(null=True, blank=True)
    motif_cloture = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-ouvert_le"]
        constraints = [
            models.CheckConstraint(
                condition=Q(clos_par__isnull=True) | ~Q(clos_par=F("proposee_par")), name="incident_quatre_yeux"
            ),
        ]

    def __str__(self):
        return f"{self.get_type_display()} ({self.detail})"


class PayoutSimule(models.Model):
    """État tenu par le prestataire SIMULÉ (recette et tests seulement) : aucun appel réseau."""

    reference_fournisseur = models.CharField(max_length=40, unique=True)
    reference_marchande = models.CharField(max_length=60, unique=True)
    montant = models.PositiveBigIntegerField()
    devise = models.CharField(max_length=3, default=DEVISE)
    operateur = models.CharField(max_length=8)
    numero_masque = models.CharField(max_length=20)
    statut = models.CharField(max_length=12, default="pending")  # pending, success, failed, reversed
    scenario = models.CharField(max_length=20, blank=True)
    montant_rapporte = models.BigIntegerField(null=True, blank=True)
    emissions = models.PositiveSmallIntegerField(default=1)  # appels reçus pour cette référence (détecte tout rejeu)
    cree_le = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.reference_fournisseur


class PropositionParametres(models.Model):
    """LOT 07 : un changement d'hypothèses est PROPOSÉ par une personne, décidé par une AUTRE (quatre yeux), jamais
    appliqué tardivement (expiration) ni sur des paramètres qui ont changé depuis (version vue)."""

    valeurs = models.JSONField()
    version_vue = models.PositiveIntegerField()
    statut = models.CharField(max_length=10, default="demandee")  # demandee / approuvee / refusee / expiree
    motif = models.CharField(max_length=200)
    demandee_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    demandee_le = models.DateTimeField(default=timezone.now)
    decidee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decidee_le = models.DateTimeField(null=True, blank=True)
    motif_decision = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = _("proposition de paramètres de retrait")
        ordering = ["-demandee_le"]
        constraints = [
            models.CheckConstraint(
                condition=Q(decidee_par__isnull=True) | ~Q(decidee_par=F("demandee_par")),
                name="proposition_parametres_quatre_yeux",
            ),
            models.CheckConstraint(
                condition=Q(statut__in=["demandee", "expiree"]) | Q(decidee_par__isnull=False),
                name="proposition_parametres_decision_tracee",
            ),
            models.UniqueConstraint(
                fields=["statut"], condition=Q(statut="demandee"), name="une_proposition_parametres_en_attente"
            ),
        ]

    def __str__(self):
        return f"proposition {self.pk} ({self.statut})"
