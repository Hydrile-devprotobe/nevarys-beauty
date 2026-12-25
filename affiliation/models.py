"""Affiliation commerciale à UN SEUL niveau (LOT 04). Application additive.

Principes : aucun droit d'entrée, aucune commission sur le recrutement, aucune pyramide ; identité d'affilié distincte
des comptes WORKSHOP et des comptes clients ; identifiants publics opaques ; une attribution au plus par vente ;
l'origine commerciale (attribution) reste distincte de l'origine d'entrée et du canal de saisie des réservations.
AUCUNE commission, AUCUN solde, AUCUN retrait n'est calculé ou enregistré ici (LOT 05/06).
Aucun nom, téléphone ni e-mail dans un lien, un code public, un journal ou une anomalie.
"""

import secrets
import uuid

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

ALPHABET_CODE = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"  # sans caractères ambigus (0/O, 1/I/L)
REGLE_VERSION = "pilote-lot04-v1"


def code_aleatoire(longueur=10):
    """Identifiant public opaque : CSPRNG, jamais dérivé d'un nom, d'un téléphone, d'un e-mail ou d'un compteur."""
    return "".join(secrets.choice(ALPHABET_CODE) for _i in range(longueur))


def normaliser_email(valeur):
    return (valeur or "").strip().lower()


class ParametresAffiliation(models.Model):
    """Singleton pk=1. Toutes les valeurs sont des PARAMÈTRES PILOTES, configurables et NON DÉFINITIFS."""

    candidatures_ouvertes = models.BooleanField(_("candidatures ouvertes"), default=False)
    capture_publique = models.BooleanField(
        _("capture des liens sur le site public"),
        default=False,
        help_text=_("Désactivée par défaut : aucune attribution tant que la base juridique n'est pas validée (P-01)."),
    )
    fenetre_jours = models.PositiveSmallIntegerField(_("fenêtre d'attribution (jours)"), default=7)
    liens_max = models.PositiveSmallIntegerField(_("liens actifs au plus par affilié"), default=10)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("paramètres d'affiliation")
        constraints = [
            models.CheckConstraint(condition=Q(pk=1), name="parametres_affiliation_singleton"),
            models.CheckConstraint(condition=Q(fenetre_jours__gte=1, fenetre_jours__lte=90), name="aff_fenetre_1_90"),
            models.CheckConstraint(condition=Q(liens_max__gte=1, liens_max__lte=50), name="aff_liens_1_50"),
        ]

    def __str__(self):
        return "Paramètres d'affiliation"

    @classmethod
    def courants(cls):
        obj, _cree = cls.objects.get_or_create(pk=1)
        return obj


class StatutAffilie(models.TextChoices):
    CANDIDATURE = "candidature", _("Candidature (non soumise)")
    EN_ATTENTE = "en_attente", _("En attente de validation")
    ACTIF = "actif", _("Actif")
    SUSPENDU = "suspendu", _("Suspendu")
    REFUSE = "refuse", _("Refusé")
    REVOQUE = "revoque", _("Révoqué")


class CanalPartage(models.TextChoices):
    WHATSAPP = "whatsapp", _("WhatsApp")
    FACEBOOK = "facebook", _("Facebook")
    INSTAGRAM = "instagram", _("Instagram")
    TIKTOK = "tiktok", _("TikTok")
    AUTRE = "autre", _("Autre")


class Affilie(models.Model):
    """Identité d'affilié : ni compte WORKSHOP, ni compte client, aucune permission, aucun accès aux données clients."""

    code_public = models.CharField(_("code public"), max_length=12, unique=True, editable=False)
    email = models.EmailField(_("e-mail"), max_length=120, unique=True)
    mot_de_passe = models.CharField(max_length=128)
    nom_affiche = models.CharField(_("nom affiché"), max_length=40)
    telephone = models.CharField(_("téléphone (E.164)"), max_length=16)
    telephone_hmac = models.CharField(max_length=64, db_index=True, editable=False)
    canal_principal = models.CharField(_("canal de partage principal"), max_length=10, choices=CanalPartage.choices)
    statut = models.CharField(
        _("statut"), max_length=12, choices=StatutAffilie.choices, default=StatutAffilie.CANDIDATURE, db_index=True
    )
    charte_acceptee_le = models.DateTimeField(null=True, blank=True)
    charte_version = models.CharField(max_length=40, blank=True)
    soumise_le = models.DateTimeField(null=True, blank=True)
    decidee_le = models.DateTimeField(null=True, blank=True)
    decidee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    motif = models.CharField(_("motif de la dernière décision"), max_length=200, blank=True)
    # Révocation des sessions : incrémenté à chaque suspension, révocation, changement de mot de passe ou « partout ».
    version_session = models.PositiveIntegerField(default=1)
    # LOT 05 (R-53) : preuve de possession par canal SIMULÉ — aucune vérification réelle n'est revendiquée.
    email_verifie_le = models.DateTimeField(null=True, blank=True)
    telephone_verifie_le = models.DateTimeField(null=True, blank=True)
    derniere_connexion = models.DateTimeField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True, db_index=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("affilié")
        verbose_name_plural = _("affiliés")
        ordering = ["-cree_le"]
        permissions = [
            ("voir_affiliation", _("Voir les affiliés, leurs liens, attributions et anomalies (sans coordonnées)")),
            ("gerer_affiliation", _("Valider, refuser, suspendre, réactiver ou révoquer un affilié ou un lien")),
            ("attribuer_affiliation", _("Attribuer manuellement une demande à un affilié (motif et audit)")),
        ]

    def __str__(self):
        return f"Affilié {self.code_public}"  # jamais d'e-mail, de nom ni de téléphone dans les journaux

    def save(self, *args, **kwargs):
        self.email = normaliser_email(self.email)
        if not self.code_public:
            self.code_public = code_aleatoire(10)
        super().save(*args, **kwargs)

    def definir_mot_de_passe(self, brut):
        self.mot_de_passe = make_password(brut)

    def verifier_mot_de_passe(self, brut):
        return bool(self.mot_de_passe) and check_password(brut, self.mot_de_passe)

    @property
    def actif(self):
        return self.statut == StatutAffilie.ACTIF


class HistoriqueAffilie(models.Model):
    """Historique append-only des changements de statut (jamais modifié ni supprimé par l'application)."""

    affilie = models.ForeignKey(Affilie, on_delete=models.PROTECT, related_name="historique")
    de = models.CharField(max_length=12, choices=StatutAffilie.choices, blank=True)
    vers = models.CharField(max_length=12, choices=StatutAffilie.choices)
    par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    motif = models.CharField(max_length=200, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le", "-id"]

    def __str__(self):
        return f"{self.de or '—'} → {self.vers}"


class LienAffilie(models.Model):
    """Lien personnel : le code public identifie le lien (non secret, révocable, sans donnée personnelle)."""

    affilie = models.ForeignKey(Affilie, on_delete=models.PROTECT, related_name="liens")
    code = models.CharField(_("code du lien"), max_length=12, unique=True, editable=False)
    produit = models.ForeignKey("catalog.Produit", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    canal = models.CharField(
        _("canal de partage"), max_length=10, choices=CanalPartage.choices, default=CanalPartage.AUTRE
    )
    actif = models.BooleanField(default=True)
    expire_le = models.DateTimeField(null=True, blank=True)
    revoque_le = models.DateTimeField(null=True, blank=True)
    revoque_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le", "-id"]

    def __str__(self):
        return f"Lien {self.code}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = code_aleatoire(10)
        super().save(*args, **kwargs)

    def valide(self, maintenant=None):
        maintenant = maintenant or timezone.now()
        return self.actif and self.revoque_le is None and (self.expire_le is None or self.expire_le > maintenant)


class ModeAttribution(models.TextChoices):
    AUTOMATIQUE = "automatique", _("Lien personnel (automatique)")
    MANUELLE = "manuelle", _("Attribution manuelle motivée")


class AttributionVente(models.Model):
    """Une attribution au plus par vente (demande ET commande uniques). Immuable après `fige_le` (conversion)."""

    demande = models.OneToOneField(
        "demandes_resa.DemandeReservation", null=True, blank=True, on_delete=models.PROTECT, related_name="attribution"
    )
    commande = models.OneToOneField(
        "orders.Commande", null=True, blank=True, on_delete=models.PROTECT, related_name="attribution"
    )
    affilie = models.ForeignKey(Affilie, on_delete=models.PROTECT, related_name="attributions")
    lien = models.ForeignKey(LienAffilie, null=True, blank=True, on_delete=models.PROTECT, related_name="attributions")
    code_lien = models.CharField(max_length=12, blank=True)  # instantané : le lien peut être révoqué ensuite
    mode = models.CharField(max_length=12, choices=ModeAttribution.choices)
    # Preuve minimale : empreinte HMAC du jeton privé de suivi (jamais le jeton, jamais d'adresse réseau).
    preuve_hmac = models.CharField(max_length=64, blank=True, editable=False)
    recu_le = models.DateTimeField(_("premier lien valide reçu le"), null=True, blank=True)
    fenetre_jours = models.PositiveSmallIntegerField(default=0)
    regle_version = models.CharField(max_length=24, default=REGLE_VERSION)
    justification = models.CharField(max_length=200, blank=True)
    attribue_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    cree_le = models.DateTimeField(auto_now_add=True, db_index=True)
    fige_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(demande__isnull=False) | Q(commande__isnull=False), name="attribution_demande_ou_commande"
            ),
            models.CheckConstraint(
                condition=Q(mode="automatique") | (~Q(justification="") & Q(attribue_par__isnull=False)),
                name="attribution_manuelle_motivee_et_auditee",
            ),
        ]

    def __str__(self):
        return f"Attribution {self.pk}"


class TypeAnomalie(models.TextChoices):
    AUTO_ATTRIBUTION = "auto_attribution", _("Auto-attribution refusée (même personne)")
    LIEN_INACTIF = "lien_inactif", _("Lien révoqué, expiré ou affilié non actif")
    SESSION_AFFILIE = "session_affilie", _("Vente passée depuis une session d'affilié connectée")
    PARRAINAGE_NON_CUMULE = "parrainage_non_cumule", _("Parrainage historique non cumulé avec l'attribution")
    ATTRIBUTION_ECHEC = "attribution_echec", _("Échec technique d'enregistrement d'attribution")
    # LOT 05 : signaux proportionnés (aucune sanction automatique, aucune donnée personnelle)
    VELOCITE = "velocite", _("Nombre inhabituel d'attributions en 24 h")
    TAUX_ANNULATION = "taux_annulation", _("Taux d'annulation élevé des ventes attribuées")
    VALIDATION_SUSPENDUE = "validation_suspendue", _("Validation de commission suspendue (décision humaine)")
    CORRECTION_ATTRIBUTION = "correction_attribution", _("Attribution corrigée par écriture compensatoire")


class AnomalieAffiliation(models.Model):
    """Signal à revoir par une personne. AUCUNE sanction financière automatique ; aucune donnée personnelle."""

    type = models.CharField(max_length=24, choices=TypeAnomalie.choices, db_index=True)
    affilie = models.ForeignKey(Affilie, null=True, blank=True, on_delete=models.PROTECT, related_name="anomalies")
    code_lien = models.CharField(max_length=12, blank=True)
    demande_reference = models.CharField(max_length=12, blank=True)  # référence opaque de la demande, pas un client
    cree_le = models.DateTimeField(auto_now_add=True, db_index=True)
    traitee_le = models.DateTimeField(null=True, blank=True)
    traitee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    note = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["-cree_le", "-id"]

    def __str__(self):
        return f"Anomalie {self.type}"


class SecondFacteurAffilie(models.Model):
    """E02 V02 : application d'authentification (TOTP, RFC 6238) d'un affilié. La clé doit rester lisible par le
    serveur pour vérifier les codes (comme les appareils TOTP du personnel) : elle n'est jamais affichée après
    l'enrôlement ni journalisée. `cle_en_attente` reçoit la clé proposée tant qu'aucun code ne l'a confirmée."""

    affilie = models.OneToOneField(Affilie, on_delete=models.CASCADE, related_name="second_facteur")
    cle = models.CharField(max_length=40, blank=True)
    cle_en_attente = models.CharField(max_length=40, blank=True)
    confirme_le = models.DateTimeField(null=True, blank=True)
    dernier_pas = models.BigIntegerField(default=0)  # anti-rejeu : dernière période de 30 s acceptée
    cree_le = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Second facteur affilié {self.affilie_id}"


class CodeSecoursAffilie(models.Model):
    """Code de secours à usage unique ; seule une empreinte HMAC est conservée."""

    affilie = models.ForeignKey(Affilie, on_delete=models.CASCADE, related_name="codes_secours")
    empreinte = models.CharField(max_length=64, unique=True)
    utilise_le = models.DateTimeField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Code de secours {self.pk}"


class LimiteAffilie(models.Model):
    """Compteur à fenêtre fixe, persistant en base : clé hachée, aucune donnée personnelle."""

    cle = models.CharField(max_length=64, unique=True)
    compteur = models.PositiveIntegerField(default=0)
    debut = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Limite {self.cle[:8]}"


def jeton_prive():
    return uuid.uuid4().hex + secrets.token_hex(16)


class UsageDefi(models.TextChoices):
    REINITIALISATION = "reinit", _("Réinitialisation du mot de passe")
    VERIFICATION_EMAIL = "verif_email", _("Vérification de l'adresse e-mail")
    VERIFICATION_TELEPHONE = "verif_tel", _("Vérification du numéro de téléphone")


class DefiAffilie(models.Model):
    """LOT 05 (R-53) : jeton ou code à usage unique. Seule une empreinte HMAC est stockée (jamais le secret) ;
    expiration courte, essais bornés, invalidation des défis précédents et à l'usage."""

    affilie = models.ForeignKey(Affilie, on_delete=models.CASCADE, related_name="defis")
    usage = models.CharField(max_length=12, choices=UsageDefi.choices)
    empreinte = models.CharField(max_length=64, unique=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    expire_le = models.DateTimeField()
    utilise_le = models.DateTimeField(null=True, blank=True)
    invalide_le = models.DateTimeField(null=True, blank=True)
    essais = models.PositiveSmallIntegerField(default=0)

    class Meta:
        indexes = [models.Index(fields=["affilie", "usage"])]

    def __str__(self):
        return f"Défi {self.usage} ({self.affilie_id})"

    def actif(self, maintenant=None):
        maintenant = maintenant or timezone.now()
        return self.utilise_le is None and self.invalide_le is None and self.expire_le > maintenant
