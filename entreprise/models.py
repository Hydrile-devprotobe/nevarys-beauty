"""Profil de l'entreprise (D13) et préférences d'affichage WORKSHOP. Aucune valeur inventée : tout démarre vide."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class ProfilEntreprise(models.Model):
    """Enregistrement unique (pk=1) : informations affichées au public et dans les e-mails."""

    raison_sociale = models.CharField(_("raison sociale"), max_length=120, blank=True)
    nom_commercial = models.CharField(_("nom commercial"), max_length=80, blank=True)
    adresse = models.CharField(_("adresse"), max_length=200, blank=True)
    ville = models.CharField(_("ville"), max_length=80, blank=True)
    email_contact = models.EmailField(_("e-mail de contact"), max_length=120, blank=True)
    telephone_contact = models.CharField(_("téléphone de contact"), max_length=24, blank=True)
    horaires = models.CharField(_("horaires du service client"), max_length=160, blank=True)
    numero_contribuable = models.CharField(_("numéro d'identifiant unique (NIU)"), max_length=40, blank=True)
    registre_commerce = models.CharField(_("registre du commerce (RCCM)"), max_length=60, blank=True)
    slogan = models.CharField(_("signature"), max_length=120, blank=True)
    logo = models.ForeignKey(
        "medias.Media", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name=_("logo")
    )
    lien_instagram = models.URLField(_("Instagram"), max_length=200, blank=True)
    lien_facebook = models.URLField(_("Facebook"), max_length=200, blank=True)
    lien_tiktok = models.URLField(_("TikTok"), max_length=200, blank=True)
    lien_whatsapp = models.URLField(_("WhatsApp"), max_length=200, blank=True)
    modifie_le = models.DateTimeField(auto_now=True)
    modifie_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = _("profil de l'entreprise")

    def __str__(self):
        return "Profil de l'entreprise"

    def save(self, *args, **kwargs):
        self.pk = 1  # enregistrement unique
        super().save(*args, **kwargs)

    @classmethod
    def obtenir(cls):
        return cls.objects.get_or_create(pk=1)[0]

    @property
    def reseaux(self):
        return [
            (nom, url)
            for nom, url in (
                ("Instagram", self.lien_instagram),
                ("Facebook", self.lien_facebook),
                ("TikTok", self.lien_tiktok),
                ("WhatsApp", self.lien_whatsapp),
            )
            if url
        ]

    @property
    def renseigne(self):
        return any(
            (self.nom_commercial, self.adresse, self.email_contact, self.telephone_contact, self.horaires, self.reseaux)
        )


class Densite(models.TextChoices):
    CONFORTABLE = "confortable", _("Confortable")
    COMPACTE = "compacte", _("Compacte")


class PreferenceAffichage(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="preference_affichage")
    densite = models.CharField(max_length=12, choices=Densite.choices, default=Densite.CONFORTABLE)
    animations_reduites = models.BooleanField(default=False)
    texte_agrandi = models.BooleanField(default=False)

    def __str__(self):
        return f"Affichage #{self.pk}"
