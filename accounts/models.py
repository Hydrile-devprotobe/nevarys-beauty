import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_otp.models import Device

from .roles import PERMISSIONS


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("L'adresse e-mail est obligatoire.")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)  # None → mot de passe inutilisable
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True)
        return self._create_user(email, password, **extra)

    def get_by_natural_key(self, username):
        return self.get(**{f"{self.model.USERNAME_FIELD}__iexact": username})


class User(AbstractBaseUser, PermissionsMixin):
    """Compte nominatif identifié par son e-mail professionnel."""

    email = models.EmailField(_("e-mail"), unique=True)
    first_name = models.CharField(_("prénom"), max_length=150)
    last_name = models.CharField(_("nom"), max_length=150)
    is_staff = models.BooleanField(_("équipe NÉVARYS"), default=False)
    is_active = models.BooleanField(_("actif"), default=True)
    date_joined = models.DateTimeField(_("créé le"), default=timezone.now)
    mfa_enrolement_jusqu_a = models.DateTimeField(
        _("enrôlement MFA autorisé jusqu'au"),
        null=True,
        blank=True,
        help_text=_("Ouvert à la création ou après une réinitialisation contrôlée."),
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        verbose_name = _("compte")
        verbose_name_plural = _("comptes")
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.get_full_name()} <{self.email}>"

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self):
        return self.first_name

    def peut_enroler_mfa(self):
        return bool(self.mfa_enrolement_jusqu_a and self.mfa_enrolement_jusqu_a > timezone.now())


class Habilitation(models.Model):
    """Porteur des permissions métier (aucune table)."""

    class Meta:
        managed = False
        default_permissions = ()
        permissions = PERMISSIONS
        verbose_name = _("habilitation")

    def __str__(self):
        return str(self._meta.verbose_name)


class Invitation(models.Model):
    """Invitation nominative d'un membre de l'équipe (LOT 03).

    Seule l'empreinte du jeton est conservée ; le lien part par la file de messages (capture locale hors
    production). Les rôles proposés sont attribués à l'acceptation, jamais avant. Aucune suppression : une invitation
    se révoque ou expire."""

    email = models.EmailField(_("e-mail professionnel"))
    roles = models.JSONField(_("rôles proposés"), default=list)
    empreinte = models.CharField(max_length=64, unique=True, editable=False)
    cree_par = models.ForeignKey(
        "accounts.User", on_delete=models.PROTECT, related_name="+", verbose_name=_("invité par")
    )
    cree_le = models.DateTimeField(auto_now_add=True)
    expire_le = models.DateTimeField(_("expire le"))
    acceptee_le = models.DateTimeField(null=True, blank=True)
    compte = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    revoquee_le = models.DateTimeField(null=True, blank=True)
    revoquee_par = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")

    class Meta:
        verbose_name = _("invitation")
        verbose_name_plural = _("invitations")
        ordering = ["-cree_le"]

    def __str__(self):
        return f"invitation {self.pk}"

    @property
    def utilisable(self):
        return not self.acceptee_le and not self.revoquee_le and self.expire_le > timezone.now()


class CredentialPasskey(Device):
    """Passkey WebAuthn d'un compte WORKSHOP (E02-B). Clé PUBLIQUE seulement : rien ici ne permet de s'authentifier.

    Appareil django-otp : la réinitialisation du MFA la supprime avec les autres, et une session vérifiée par une
    passkey supprimée n'est plus vérifiée. Aucun code ne se saisit : `verify_token` (hérité) refuse toujours."""

    empreinte = models.CharField(max_length=64, unique=True, editable=False)  # SHA-256 de l'identifiant WebAuthn
    donnees = models.BinaryField(editable=False)  # identifiant, modèle d'authentificateur et clé publique (COSE)
    compteur = models.PositiveBigIntegerField(default=0, editable=False)
    synchronisable = models.BooleanField(_("synchronisable"), default=False, editable=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    dernier_usage_le = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        verbose_name = _("passkey")
        verbose_name_plural = _("passkeys")
        ordering = ["cree_le"]

    def __str__(self):
        return f"passkey {self.pk}"


class PersonneEquipe(models.Model):
    """LOT 07 (R-63) : identité interne STABLE d'une personne de l'équipe, distincte de ses comptes WORKSHOP. Un libellé
    interne (pas de donnée sensible) ; la preuve de l'identité réelle relève d'une procédure humaine (LOT 08)."""

    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    libelle = models.CharField(_("libellé interne"), max_length=120, unique=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    cree_par = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")

    class Meta:
        verbose_name = _("personne de l'équipe")
        ordering = ["libelle"]

    def __str__(self):
        return self.libelle


class StatutLien(models.TextChoices):
    PROPOSE = "propose", _("Proposé")
    APPROUVE = "approuve", _("Approuvé")
    REFUSE = "refuse", _("Refusé")
    REVOQUE = "revoque", _("Révoqué")


class LienComptePersonne(models.Model):
    """Rattachement d'un compte WORKSHOP à une personne : proposé par un compte, approuvé par un AUTRE compte d'une
    AUTRE personne (jamais le compte concerné ni la personne cible). Un compte n'a qu'un lien actif."""

    compte = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="liens_personne")
    personne = models.ForeignKey(PersonneEquipe, on_delete=models.PROTECT, related_name="liens")
    statut = models.CharField(max_length=10, choices=StatutLien.choices, default=StatutLien.PROPOSE)
    motif = models.CharField(max_length=200)
    propose_par = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    propose_le = models.DateTimeField(default=timezone.now)
    decide_par = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    decide_le = models.DateTimeField(null=True, blank=True)
    amorce = models.BooleanField(
        default=False, help_text="Lien posé par l'opérateur (amorçage), sans décideur applicatif."
    )

    class Meta:
        verbose_name = _("lien compte ↔ personne")
        ordering = ["-propose_le"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(decide_par__isnull=True) | ~models.Q(decide_par=models.F("propose_par")),
                name="lien_personne_quatre_yeux",
            ),
            models.CheckConstraint(
                condition=models.Q(statut="propose") | models.Q(decide_par__isnull=False) | models.Q(amorce=True),
                name="lien_personne_decision_tracee",
            ),
            models.UniqueConstraint(
                fields=["compte"],
                condition=models.Q(statut__in=["propose", "approuve"]),
                name="un_lien_actif_par_compte",
            ),
        ]

    def __str__(self):
        return f"{self.compte_id} → {self.personne_id} ({self.statut})"
