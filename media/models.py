import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class StatutMedia(models.TextChoices):
    PRIVE = "prive", _("Privé")
    PUBLIE = "publie", _("Publié")


class Media(models.Model):
    """Visuel téléversé : original privé, dérivés WebP générés.

    Les fichiers ne sont jamais servis directement : une vue vérifie que le
    visuel est rattaché à un contenu publié (BEAUTY) ou que l'équipe a le
    droit de le voir (WORKSHOP).
    """

    cle = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    nom_origine = models.CharField(_("fichier d'origine"), max_length=200)
    type_origine = models.CharField(_("format d'origine"), max_length=20)
    largeur = models.PositiveIntegerField()
    hauteur = models.PositiveIntegerField()
    empreinte = models.CharField(_("empreinte"), max_length=16, help_text=_("Version des URL publiques."))
    derives = models.JSONField(_("dérivés"), default=dict)
    alt = models.CharField(_("texte alternatif"), max_length=200, blank=True)
    source = models.CharField(_("auteur ou source"), max_length=200, blank=True)
    droits = models.CharField(_("titulaire et conditions des droits"), max_length=200, blank=True)
    droits_fin = models.DateField(_("fin des droits"), null=True, blank=True)
    usage_site = models.BooleanField(_("usage autorisé : site et application BEAUTY"), default=True)
    usage_campagnes = models.BooleanField(_("usage autorisé : réseaux sociaux et campagnes"), default=False)
    statut = models.CharField(
        _("publication"), max_length=8, choices=StatutMedia.choices, default=StatutMedia.PRIVE, db_index=True
    )
    publie_le = models.DateTimeField(_("publié le"), null=True, blank=True)
    est_demo = models.BooleanField(_("visuel de démonstration"), default=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = _("média")
        verbose_name_plural = _("médias")
        ordering = ["-cree_le"]

    def __str__(self):
        return self.nom_origine

    @property
    def publiable(self):
        """Texte alternatif, source et droits consignés, usage site autorisé, droits non expirés."""
        return not self.manques_publication()

    def manques_publication(self):
        manques = []
        if not self.alt.strip():
            manques.append(_("texte alternatif"))
        if not self.source.strip():
            manques.append(_("auteur ou source"))
        if not self.droits.strip():
            manques.append(_("droits d’usage"))
        if not self.usage_site:
            manques.append(_("usage site autorisé"))
        if self.droits_fin is not None and self.droits_fin < timezone.localdate():
            manques.append(_("droits expirés"))
        return [str(m) for m in manques]

    @property
    def utilisable_en_campagne(self):
        return self.publiable and self.usage_campagnes

    @property
    def est_publie(self):
        return self.statut == StatutMedia.PUBLIE

    def derive(self, taille):
        return self.derives.get(str(taille))

    def tailles(self):
        return sorted(int(t) for t in self.derives)
