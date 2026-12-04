"""Demandes de réservation sans paiement (LOT 02).

Six axes distincts (spec phase E §1) : seul l'axe « réservation » vit ici. La commande, la livraison,
l'encaissement, la commission et le retrait restent dans leurs applications ; une demande est reliée
à au plus une commande, et uniquement après conversion autorisée (DEC-274).

Règles de données : montants entiers en XAF ; aucune donnée personnelle dans un identifiant public
(référence aléatoire, jeton opaque) ; le téléphone est stocké en E.164 pour le rappel, et une
empreinte HMAC à clé dédiée sert aux comptages anti-abus sans exposer le numéro.
"""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class Etat(models.TextChoices):
    RECUE = "recue", _("Reçue, rappel à faire")
    RAPPELEE = "rappelee", _("Rappel tenté")
    CONFIRMEE = "confirmee", _("Confirmée par l'équipe")
    ANNULEE = "annulee", _("Annulée")
    EXPIREE = "expiree", _("Expirée")
    CONVERTIE = "convertie", _("Convertie en commande")


# États qui détiennent du stock. Les autres sont terminaux.
ETATS_ACTIFS = (Etat.RECUE, Etat.RAPPELEE, Etat.CONFIRMEE)
ETATS_TERMINAUX = (Etat.ANNULEE, Etat.EXPIREE, Etat.CONVERTIE)


class CanalEntree(models.TextChoices):
    EN_LIGNE = "en_ligne", _("Formulaire en ligne")
    ASSISTEE = "assistee", _("Saisie assistée par l'équipe")


class Origine(models.TextChoices):
    """Origine d'entrée, distincte de l'attribution future (affiliation, LOT 04) et du canal."""

    LIEN_PRODUIT = "lien_produit", _("Lien direct produit")
    FICHE_PRODUIT = "fiche_produit", _("Fiche produit")
    APPEL = "appel", _("Appel entrant")
    WHATSAPP = "whatsapp", _("Message WhatsApp (saisie manuelle)")
    AUTRE = "autre", _("Autre")


class ParametresReservation(models.Model):
    """Paramètres en base (singleton pk=1). Toutes les valeurs sont des HYPOTHÈSES CONFIGURABLES.

    Le mode réservation est désactivé par défaut : le parcours historique (panier) reste le défaut.
    Toute modification est historisée (HistoriqueParametres) ; le retour arrière consiste à remettre
    `mode_actif` à False, sans perte de données.
    """

    mode_actif = models.BooleanField(_("parcours de réservation activé"), default=False)
    coffrets_reservables = models.BooleanField(
        _("coffrets réservables"),
        default=False,
        help_text=_("Les coffrets à composition fixe peuvent être réservés. Les Box configurables ne le sont jamais."),
    )
    detention_minutes = models.PositiveIntegerField(_("durée de détention (minutes)"), default=240)
    plafond_absolu_minutes = models.PositiveIntegerField(_("plafond absolu de détention (minutes)"), default=1440)
    max_actives_par_numero = models.PositiveSmallIntegerField(_("demandes actives maximum par numéro"), default=3)
    objectif_rappel_minutes = models.PositiveIntegerField(_("objectif de rappel pendant l'ouverture"), default=30)
    quantite_max = models.PositiveSmallIntegerField(_("quantité maximale par demande"), default=10)
    demandes_par_heure_reseau = models.PositiveIntegerField(_("demandes maximum par heure et par réseau"), default=20)
    # R-45 (hypothèses pilotes, non validées commercialement)
    part_non_verifiee_pct = models.PositiveSmallIntegerField(
        _("part du stock détenable par des demandes non vérifiées (%)"),
        default=50,
        help_text=_(
            "Demandes en ligne pas encore confirmées par l'équipe. Petits stocks : au moins une unité reste "
            "réservable (la dernière unité peut être retenue par une seule demande non vérifiée)."
        ),
    )
    quantite_verification_renforcee = models.PositiveSmallIntegerField(
        _("quantité déclenchant une vérification renforcée"),
        default=3,
        help_text=_("À partir de cette quantité, l'équipe doit attester la vérification avant de confirmer."),
    )
    seuil_alerte_demandes_heure = models.PositiveIntegerField(
        _("demandes en ligne par heure déclenchant une alerte d'activité inhabituelle"), default=30
    )
    # Stock après conversion (DEC-274 §3, hypothèses pilotes)
    reexamen_heures = models.PositiveIntegerField(_("délai de réexamen après conversion (heures)"), default=48)
    prolongation_heures = models.PositiveIntegerField(_("durée d'une prolongation (heures)"), default=24)
    prolongations_max = models.PositiveSmallIntegerField(_("prolongations maximum"), default=2)
    telephone_contact = models.CharField(_("téléphone de contact affiché"), max_length=20, blank=True)
    whatsapp_contact = models.CharField(
        _("numéro WhatsApp (partage manuel)"),
        max_length=20,
        blank=True,
        help_text=_("Vide : aucun bouton WhatsApp n'est affiché. Aucun envoi automatique."),
    )
    message_horaires = models.CharField(
        _("message sur les horaires de rappel"),
        max_length=200,
        blank=True,
        help_text=_("Texte honnête affiché au client. Vide : seuls les créneaux saisis sont affichés."),
    )
    modifie_le = models.DateTimeField(auto_now=True)
    modifie_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = _("paramètres de réservation")
        constraints = [
            models.CheckConstraint(condition=Q(pk=1), name="resa_parametres_singleton"),
            models.CheckConstraint(condition=Q(detention_minutes__gte=5), name="resa_detention_min"),
            models.CheckConstraint(
                condition=Q(plafond_absolu_minutes__gte=models.F("detention_minutes")), name="resa_plafond_ge_detention"
            ),
            models.CheckConstraint(condition=Q(max_actives_par_numero__gte=1), name="resa_max_actives_min"),
            models.CheckConstraint(condition=Q(quantite_max__gte=1), name="resa_quantite_max_min"),
            models.CheckConstraint(
                condition=Q(part_non_verifiee_pct__gte=1, part_non_verifiee_pct__lte=100), name="resa_part_non_verifiee"
            ),
            models.CheckConstraint(condition=Q(reexamen_heures__gte=1), name="resa_reexamen_min"),
            models.CheckConstraint(condition=Q(quantite_verification_renforcee__gte=1), name="resa_verif_min"),
        ]

    def __str__(self):
        return str(self._meta.verbose_name)

    @classmethod
    def courant(cls):
        return cls.objects.get_or_create(pk=1)[0]


class HistoriqueParametres(models.Model):
    """Trace de chaque changement de paramètres : qui, quand, avant, après."""

    avant = models.JSONField()
    apres = models.JSONField()
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le"]
        verbose_name = _("historique des paramètres")

    def __str__(self):
        return f"paramètres modifiés le {self.cree_le:%Y-%m-%d %H:%M}"


JOURS_SEMAINE = (_("Lundi"), _("Mardi"), _("Mercredi"), _("Jeudi"), _("Vendredi"), _("Samedi"), _("Dimanche"))


class PlageHoraire(models.Model):
    """Créneau de rappel (fuseau Africa/Douala). Affiché honnêtement ; n'arrête jamais l'expiration."""

    jour = models.PositiveSmallIntegerField(_("jour (0 = lundi)"))
    ouverture = models.TimeField(_("ouverture"))
    fermeture = models.TimeField(_("fermeture"))

    class Meta:
        ordering = ["jour", "ouverture"]
        constraints = [
            models.CheckConstraint(condition=Q(jour__lte=6), name="resa_plage_jour"),
            models.CheckConstraint(condition=Q(fermeture__gt=models.F("ouverture")), name="resa_plage_ordre"),
        ]

    def __str__(self):
        return f"{self.jour} {self.ouverture:%H:%M}-{self.fermeture:%H:%M}"

    @property
    def libelle_jour(self):
        return str(JOURS_SEMAINE[self.jour]) if 0 <= self.jour < len(JOURS_SEMAINE) else ""


class JourFerme(models.Model):
    date = models.DateField(unique=True)
    motif = models.CharField(max_length=80, blank=True)

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return str(self.date)


class DemandeReservation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Référence courte aléatoire (alphabet sans caractères ambigus) : jamais dérivée du nom ou du téléphone.
    reference = models.CharField(_("référence"), max_length=12, unique=True)
    etat = models.CharField(_("état"), max_length=10, choices=Etat.choices, default=Etat.RECUE, db_index=True)
    canal = models.CharField(_("canal"), max_length=10, choices=CanalEntree.choices)
    origine = models.CharField(_("origine d'entrée"), max_length=14, choices=Origine.choices)
    # Attribution future (LOT 04) : simple trace saisie, aucune commission calculée ici.
    code_attribution = models.CharField(_("code d'attribution (non exploité)"), max_length=40, blank=True)
    marche = models.ForeignKey("catalog.Marche", on_delete=models.PROTECT, related_name="+")
    prenom = models.CharField(_("prénom"), max_length=60)
    nom = models.CharField(_("nom"), max_length=60)
    telephone = models.CharField(_("téléphone (E.164)"), max_length=16)
    telephone_hmac = models.CharField(max_length=64, db_index=True, editable=False)
    # Ville desservie (zone validée) OU ville libre, sans promesse de livraison.
    zone = models.ForeignKey("catalog.ZoneLivraison", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    ville = models.CharField(_("ville"), max_length=80)
    quartier = models.CharField(_("quartier"), max_length=80)
    email = models.EmailField(_("e-mail (facultatif)"), max_length=120, blank=True)
    cle_idempotence = models.CharField(max_length=64, unique=True, null=True, blank=True, editable=False)
    empreinte_requete = models.CharField(max_length=64, editable=False)
    # Appareil d'origine : empreinte HMAC d'un secret posé en cookie HttpOnly (annulation sur cet appareil).
    appareil_hmac = models.CharField(max_length=64, blank=True, editable=False)
    # DEC-297 : instantané du prix convenu (XAF entiers, frais de livraison exclus, comptés à part à la conversion).
    sous_total = models.PositiveIntegerField(_("sous-total (XAF)"), default=0)
    remise = models.PositiveIntegerField(_("remise promotionnelle (XAF)"), default=0)
    devise = models.CharField(_("devise"), max_length=3, default="XAF")
    total = models.PositiveIntegerField(_("total des articles (XAF)"))
    # R-45 : empreinte HMAC du réseau d'origine (jamais l'adresse en clair) pour la limitation adaptative.
    reseau_hmac = models.CharField(max_length=64, blank=True, editable=False, db_index=True)
    verification_renforcee = models.BooleanField(_("vérification renforcée requise"), default=False)
    verification_attestee_le = models.DateTimeField(null=True, blank=True)
    derogation_motif = models.CharField(_("dérogation (motif)"), max_length=200, blank=True)
    detention_jusqu_a = models.DateTimeField(_("stock retenu jusqu'au"), db_index=True)
    plafond_absolu_le = models.DateTimeField(_("plafond absolu"))
    tentatives_rappel = models.PositiveSmallIntegerField(default=0)
    rappelee_le = models.DateTimeField(null=True, blank=True)
    confirmee_le = models.DateTimeField(null=True, blank=True)
    confirmee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    terminee_le = models.DateTimeField(null=True, blank=True)
    motif_fin = models.CharField(_("motif de fin"), max_length=200, blank=True)
    # Une demande au plus une commande (OneToOne = contrainte unique). Aucune colonne ajoutée à orders.Commande.
    commande = models.OneToOneField(
        "orders.Commande", on_delete=models.PROTECT, null=True, blank=True, related_name="demande_reservation"
    )
    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # Centre d'appels (LOT 03) : prise en charge exclusive et prochain rappel. Colonnes nullables (ajout seul).
    agent = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    prise_le = models.DateTimeField(null=True, blank=True)
    prochain_rappel_le = models.DateTimeField(null=True, blank=True, db_index=True)
    cree_le = models.DateTimeField(auto_now_add=True, db_index=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("demande de réservation")
        ordering = ["-cree_le"]
        permissions = [
            ("traiter_demandes", _("Traiter les demandes de réservation (rappel, confirmation, annulation)")),
            ("regler_reservations", _("Régler les paramètres de réservation")),
            ("convertir_demandes", _("Convertir une demande confirmée en commande (DEC-274)")),
        ]
        indexes = [
            # Comptage des demandes actives par numéro (plafond anti-abus).
            models.Index(fields=["telephone_hmac", "etat"], name="resa_tel_etat"),
            # Passe d'expiration : demandes actives échues.
            models.Index(fields=["etat", "detention_jusqu_a"], name="resa_etat_echeance"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(total__gte=0), name="resa_total_positif"),
            models.CheckConstraint(condition=Q(remise__lte=models.F("sous_total")), name="resa_remise_bornee"),
            models.CheckConstraint(
                condition=Q(total=models.F("sous_total") - models.F("remise")), name="resa_total_coherent"
            ),
            models.CheckConstraint(
                condition=Q(plafond_absolu_le__gte=models.F("detention_jusqu_a")), name="resa_detention_sous_plafond"
            ),
            models.CheckConstraint(
                condition=~Q(etat="convertie") | Q(commande__isnull=False), name="resa_convertie_a_commande"
            ),
            models.CheckConstraint(
                condition=Q(commande__isnull=True) | Q(etat="convertie"), name="resa_commande_si_convertie"
            ),
        ]

    def __str__(self):
        return self.reference

    @property
    def active(self):
        return self.etat in ETATS_ACTIFS


class LigneDemande(models.Model):
    """Instantané de l'article demandé : le prix affiché au client est figé (XAF entier)."""

    demande = models.ForeignKey(DemandeReservation, on_delete=models.CASCADE, related_name="lignes")
    variante = models.ForeignKey("catalog.Variante", on_delete=models.PROTECT, related_name="+")
    sku = models.CharField(max_length=40)
    produit_nom = models.CharField(max_length=120)
    variante_libelle = models.CharField(max_length=120)
    quantite = models.PositiveSmallIntegerField()
    prix_unitaire = models.PositiveIntegerField()
    total = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["demande", "variante"], name="resa_ligne_unique"),
            models.CheckConstraint(condition=Q(quantite__gte=1), name="resa_ligne_quantite_positive"),
            models.CheckConstraint(condition=Q(prix_unitaire__gte=1), name="resa_ligne_prix_positif"),
            models.CheckConstraint(
                condition=Q(total=models.F("prix_unitaire") * models.F("quantite")), name="resa_ligne_total"
            ),
        ]

    def __str__(self):
        return f"{self.sku} x{self.quantite}"


class StatutDetention(models.TextChoices):
    ACTIVE = "active", _("Stock retenu")
    LIBEREE = "liberee", _("Libérée")
    TRANSFEREE = "transferee", _("Transférée à une commande")


class DetentionDemande(models.Model):
    """Unités retenues sur une variante (article simple ou composant de coffret).

    Invariant : pour chaque variante, stock_reserve = somme des orders.Reservation actives
    + somme des DetentionDemande actives (vérifié par `services.verifier_invariants`).
    """

    demande = models.ForeignKey(DemandeReservation, on_delete=models.CASCADE, related_name="detentions")
    variante = models.ForeignKey("catalog.Variante", on_delete=models.PROTECT, related_name="detentions_demandes")
    quantite = models.PositiveSmallIntegerField()
    statut = models.CharField(max_length=10, choices=StatutDetention.choices, default=StatutDetention.ACTIVE)
    cree_le = models.DateTimeField(auto_now_add=True)
    terminee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["demande", "variante"], name="resa_detention_unique"),
            models.CheckConstraint(condition=Q(quantite__gte=1), name="resa_detention_quantite_positive"),
        ]
        indexes = [models.Index(fields=["variante", "statut"], name="resa_detention_variante")]

    def __str__(self):
        return f"{self.variante_id} x{self.quantite} ({self.statut})"


class EvenementDemande(models.Model):
    """Journal des transitions : qui, quand, de quel état vers quel état. Aucune donnée personnelle."""

    demande = models.ForeignKey(DemandeReservation, on_delete=models.CASCADE, related_name="evenements")
    type = models.CharField(max_length=30)
    de_etat = models.CharField(max_length=10, blank=True)
    vers_etat = models.CharField(max_length=10, blank=True)
    acteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    acteur_libelle = models.CharField(max_length=40, blank=True)
    detail = models.CharField(max_length=200, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["cree_le", "pk"]
        indexes = [models.Index(fields=["demande", "cree_le"], name="resa_evenement_demande")]

    def __str__(self):
        return f"{self.type} {self.de_etat}->{self.vers_etat}"


class LimiteAbus(models.Model):
    """Ligne de verrou et compteur à fenêtre, persistants et partagés entre processus.

    `cle` = HMAC (clé dédiée) de « portée:valeur ». La ligne d'un numéro sert de verrou pour le
    plafond par numéro, y compris pour sa toute première demande (création sûre par
    INSERT … ON CONFLICT DO NOTHING puis SELECT … FOR UPDATE). Purge des lignes échues par la tâche.
    """

    cle = models.CharField(max_length=64, unique=True)
    portee = models.CharField(max_length=12)
    compteur = models.PositiveIntegerField(default=0)
    debut = models.DateTimeField()
    maj_le = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        verbose_name = _("limite anti-abus")

    def __str__(self):
        return f"{self.portee}:{self.cle[:8]}"


class JetonSuivi(models.Model):
    """Jeton de suivi privé : 32 octets CSPRNG, seule l'empreinte HMAC (clé dédiée) est stockée."""

    demande = models.ForeignKey(DemandeReservation, on_delete=models.CASCADE, related_name="jetons")
    empreinte = models.CharField(max_length=64, unique=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    expire_le = models.DateTimeField()
    revoque_le = models.DateTimeField(null=True, blank=True)
    dernier_usage_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["demande", "revoque_le"], name="resa_jeton_demande")]

    def __str__(self):
        return f"jeton {self.pk}"


class RemiseDemande(models.Model):
    """Promotion publique retenue au moment de la demande (DEC-297) : instantané, honoré à la conversion.

    Tant que la demande est active, elle compte dans les limites d'usage de la promotion (promotions.services).
    """

    demande = models.ForeignKey(DemandeReservation, on_delete=models.CASCADE, related_name="remises")
    promotion = models.ForeignKey("promotions.Promotion", on_delete=models.PROTECT, related_name="+")
    nom = models.CharField(max_length=120)
    montant = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["demande", "promotion"], name="resa_remise_unique")]

    def __str__(self):
        return f"{self.nom} -{self.montant}"


class LimiteProduit(models.Model):
    """Quantité maximale par demande pour une variante (R-45), plus stricte que le réglage général."""

    variante = models.OneToOneField("catalog.Variante", on_delete=models.CASCADE, related_name="+")
    quantite_max = models.PositiveSmallIntegerField(_("quantité maximale par demande"))

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(quantite_max__gte=1), name="resa_limite_produit_min")]

    def __str__(self):
        return f"{self.variante_id} <= {self.quantite_max}"


class AffectationCommande(models.Model):
    """Stock d'une demande convertie, affecté à sa commande (DEC-274 §3).

    Le stock retenu devient une réservation de commande (orders.Reservation) sans double déduction ; il est
    consommé une fois à l'expédition ou libéré une fois à l'annulation. L'échéance de réexamen ne déclenche
    jamais d'annulation automatique (pas d'annulation pour seul motif de non-paiement) : elle alerte l'équipe.
    Les prolongations sont motivées et plafonnées ; au-delà du plafond, seule une décision humaine
    (expédier ou annuler) est possible et l'alerte reste ouverte.
    """

    demande = models.OneToOneField(DemandeReservation, on_delete=models.PROTECT, related_name="affectation")
    commande = models.OneToOneField("orders.Commande", on_delete=models.PROTECT, related_name="affectation_resa")
    echeance_reexamen = models.DateTimeField(_("réexamen au plus tard le"), db_index=True)
    plafond_le = models.DateTimeField(_("plafond des prolongations"))
    prolongations = models.PositiveSmallIntegerField(default=0)
    alerte_echeance_le = models.DateTimeField(null=True, blank=True)
    alerte_plafond_le = models.DateTimeField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("affectation de stock à une commande")
        constraints = [
            models.CheckConstraint(
                condition=Q(plafond_le__gte=models.F("echeance_reexamen")), name="resa_affectation_sous_plafond"
            )
        ]

    def __str__(self):
        return f"affectation {self.commande_id}"


class NiveauAlerte(models.TextChoices):
    INFO = "info", _("Information")
    ATTENTION = "attention", _("Attention")
    CRITIQUE = "critique", _("Critique")


class AlerteLocale(models.Model):
    """Alerte locale (R-37, R-45) : visible dans WORKSHOP et journalisée. Aucun canal externe n'est appelé.

    `cle` déduplique (une alerte ouverte par sujet et par fenêtre) ; l'acquittement est tracé.
    """

    type = models.CharField(max_length=30)
    cle = models.CharField(max_length=120, unique=True)
    niveau = models.CharField(max_length=10, choices=NiveauAlerte.choices, default=NiveauAlerte.ATTENTION)
    message = models.CharField(max_length=240)
    occurrences = models.PositiveIntegerField(default=1)
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)
    acquittee_le = models.DateTimeField(null=True, blank=True, db_index=True)
    acquittee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # B-15 (LOT 03) : dernière occurrence signalée par e-mail interne (file locale, dédupliquée).
    notifiee_occurrences = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-maj_le"]
        verbose_name = _("alerte locale")

    def __str__(self):
        return f"{self.type} ({self.niveau})"


class ResultatAppel(models.TextChoices):
    JOINT = "joint", _("Client joint")
    INJOIGNABLE = "injoignable", _("Pas de réponse")
    MESSAGERIE = "messagerie", _("Messagerie vocale")
    RAPPEL = "rappel", _("Rappel demandé par le client")
    INVALIDE = "invalide", _("Numéro invalide ou erroné")


class CanalAppel(models.TextChoices):
    TELEPHONE = "telephone", _("Téléphone")
    WHATSAPP = "whatsapp", _("WhatsApp (manuel, depuis le téléphone de l'équipe)")


class AppelDemande(models.Model):
    """Tentative d'appel horodatée (LOT 03). Note courte, factuelle, sans donnée sensible."""

    demande = models.ForeignKey(DemandeReservation, on_delete=models.PROTECT, related_name="appels")
    agent = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    resultat = models.CharField(max_length=12, choices=ResultatAppel.choices)
    canal = models.CharField(max_length=10, choices=CanalAppel.choices, default=CanalAppel.TELEPHONE)
    note = models.CharField(max_length=120, blank=True)
    prochain_rappel_le = models.DateTimeField(null=True, blank=True)
    hors_horaires = models.BooleanField(default=False)
    le = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-le"]
        verbose_name = _("appel")

    def __str__(self):
        return f"appel {self.pk} ({self.resultat})"
