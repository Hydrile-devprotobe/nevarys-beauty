"""Comptes clients BEAUTY (D01) — indépendants des comptes WORKSHOP (accounts.User).

Un client n'a jamais de rôle, de permission ni d'accès à WORKSHOP ou à l'administration. Les mots de passe sont
hachés (hacheurs Django) ; les codes de vérification ne sont stockés que sous forme d'empreinte HMAC.
"""

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


def normaliser_email(valeur):
    return (valeur or "").strip().lower()


class Client(models.Model):
    email = models.EmailField(_("e-mail"), max_length=120, unique=True)
    mot_de_passe = models.CharField(max_length=128)
    prenom = models.CharField(_("prénom"), max_length=60, blank=True)
    nom = models.CharField(_("nom"), max_length=60, blank=True)
    telephone = models.CharField(_("téléphone (E.164)"), max_length=16, blank=True)
    email_verifie_le = models.DateTimeField(null=True, blank=True)
    # Invalide les autres sessions à chaque changement de mot de passe ou « déconnexion partout ».
    version_session = models.PositiveIntegerField(default=1)
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)
    derniere_connexion = models.DateTimeField(null=True, blank=True)
    supprime_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("client")
        verbose_name_plural = _("clients")
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Client #{self.pk}"  # jamais d'e-mail ni de nom dans les journaux

    def save(self, *args, **kwargs):
        self.email = normaliser_email(self.email)
        super().save(*args, **kwargs)

    def definir_mot_de_passe(self, brut):
        self.mot_de_passe = make_password(brut)

    def verifier_mot_de_passe(self, brut):
        return bool(self.mot_de_passe) and check_password(brut, self.mot_de_passe)

    @property
    def verifie(self):
        return self.email_verifie_le is not None and self.supprime_le is None

    @property
    def actif(self):
        return self.supprime_le is None

    @property
    def nom_affiche(self):
        return " ".join(x for x in (self.prenom, self.nom) if x) or self.email.split("@")[0]

    @property
    def initiales(self):
        lettres = "".join(x[0] for x in (self.prenom, self.nom) if x)
        return (lettres or self.email[:1]).upper()[:2]


class AdresseClient(models.Model):
    MAXIMUM = 10

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="adresses")
    libelle = models.CharField(_("nom de l'adresse"), max_length=40)
    nom_complet = models.CharField(_("nom complet"), max_length=96)
    telephone = models.CharField(_("téléphone (E.164)"), max_length=16)
    zone = models.ForeignKey("catalog.ZoneLivraison", on_delete=models.PROTECT, related_name="+")
    quartier = models.CharField(_("quartier"), max_length=80)
    repere = models.CharField(_("repère"), max_length=96, blank=True)
    par_defaut = models.BooleanField(_("adresse par défaut"), default=False)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-par_defaut", "libelle", "id"]

    def __str__(self):
        return f"Adresse #{self.pk}"


class TypeConsentement(models.TextChoices):
    CGV = "cgv", _("Conditions générales de vente")
    CONFIDENTIALITE = "confidentialite", _("Politique de confidentialité")
    ACTUALITES = "actualites_email", _("Actualités et offres par e-mail")


class ConsentementClient(models.Model):
    """Journal append-only des consentements : l'état courant est la dernière ligne de chaque type."""

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="consentements")
    type = models.CharField(max_length=24, choices=TypeConsentement.choices)
    accorde = models.BooleanField()
    version = models.CharField(max_length=40, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le", "-id"]
        indexes = [models.Index(fields=["client", "type", "-cree_le"])]

    def __str__(self):
        return f"{self.type} #{self.pk}"


class ObjetCode(models.TextChoices):
    INSCRIPTION = "inscription", _("Vérification de l'e-mail")
    REINITIALISATION = "reinitialisation", _("Réinitialisation du mot de passe")
    SUPPRESSION = "suppression", _("Suppression du compte")


class CodeVerification(models.Model):
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="codes")
    objet = models.CharField(max_length=20, choices=ObjetCode.choices)
    empreinte = models.CharField(max_length=64)
    expire_le = models.DateTimeField()
    essais = models.PositiveSmallIntegerField(default=0)
    utilise_le = models.DateTimeField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le", "-id"]

    def __str__(self):
        return f"Code #{self.pk}"

    @property
    def valide(self):
        return self.utilise_le is None and self.expire_le > timezone.now()


class LimiteClient(models.Model):
    """Compteur à fenêtre fixe (essais de connexion, envois de code) — clés hachées, sans donnée personnelle."""

    cle = models.CharField(max_length=80, unique=True)
    compteur = models.PositiveIntegerField(default=0)
    debut = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Limite {self.cle[:8]}"


class Favori(models.Model):
    """Produit favori d'un client, partagé entre le web et l'application (même compte, même liste)."""

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="favoris")
    produit = models.ForeignKey("catalog.Produit", on_delete=models.CASCADE, related_name="favoris")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le", "-id"]
        constraints = [models.UniqueConstraint(fields=["client", "produit"], name="favori_unique")]

    def __str__(self):
        return f"Favori #{self.pk}"


class JetonApi(models.Model):
    """Jeton d'accès de l'application : seule l'empreinte SHA-256 est stockée ; révocable ; durée limitée."""

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="jetons")
    empreinte = models.CharField(max_length=64, unique=True)
    appareil = models.CharField(max_length=60, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    expire_le = models.DateTimeField()
    revoque_le = models.DateTimeField(null=True, blank=True)
    version_session = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Jeton #{self.pk}"


class Contact(models.Model):
    """Identité CRM (D02) : une adresse e-mail ayant payé une commande ou titulaire d'un compte.

    Les chiffres (commandes, montants, récence) ne sont jamais stockés : recalculés depuis les commandes payées.
    `profil_clos` : le client a supprimé son compte, il n'est plus profilé (ni liste, ni segment, ni fiche).
    """

    email = models.EmailField(max_length=120, unique=True)
    client = models.OneToOneField(Client, null=True, blank=True, on_delete=models.SET_NULL, related_name="contact")
    profil_clos = models.BooleanField(default=False)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"Contact #{self.pk}"


class NoteContact(models.Model):
    """Note interne (Direction) : ajout et suppression tracés, jamais modifiée."""

    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name="notes")
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    auteur_libelle = models.CharField(max_length=120, blank=True)
    texte = models.TextField(max_length=1000)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le", "-id"]

    def __str__(self):
        return f"Note #{self.pk}"
