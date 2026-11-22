"""Campagnes éditoriales : mise en avant planifiée d'un emplacement BEAUTY.

Une campagne relie un visuel approuvé, un titre court, une destination
interne (collection ou produit), un canal prévu, une période et des UTM
optionnels pour une diffusion manuelle. Aucun appel aux régies.

Dates stockées en UTC, saisies et affichées en Africa/Douala. La période est
semi-ouverte : la campagne s'affiche de ``debut`` inclus à ``fin`` exclue.
Deux campagnes programmées ne peuvent pas se chevaucher sur un même
emplacement (contrainte d'exclusion PostgreSQL, sûre en concurrence).
"""

from urllib.parse import urlencode

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeBoundary, RangeOperators
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _


class TsTzRange(models.Func):
    function = "TSTZRANGE"
    output_field = DateTimeRangeField()


class Emplacement(models.TextChoices):
    ACCUEIL = "accueil_ouverture", _("Accueil BEAUTY — ouverture")


class Canal(models.TextChoices):
    INSTAGRAM = "instagram", "Instagram"
    FACEBOOK = "facebook", "Facebook"
    WHATSAPP = "whatsapp", "WhatsApp"
    TIKTOK = "tiktok", "TikTok"
    AFFICHAGE = "affichage", _("Affichage et imprimés (QR code)")
    AUTRE = "autre", _("Autre (préciser dans l’angle)")


MEDIUM_PAR_CANAL = {
    Canal.INSTAGRAM: "social",
    Canal.FACEBOOK: "social",
    Canal.TIKTOK: "social",
    Canal.WHATSAPP: "messaging",
    Canal.AFFICHAGE: "print",
    Canal.AUTRE: "referral",
}


class StatutCampagne(models.TextChoices):
    BROUILLON = "brouillon", _("Brouillon")
    PROGRAMMEE = "programmee", _("Programmée")
    RETIREE = "retiree", _("Retirée")


class Etat(models.TextChoices):
    """État affiché, calculé à partir du statut et de l'heure."""

    BROUILLON = "brouillon", _("Brouillon")
    A_VENIR = "a_venir", _("Programmée")
    EN_COURS = "en_cours", _("En cours")
    TERMINEE = "terminee", _("Terminée")
    RETIREE = "retiree", _("Retirée")


class Campagne(models.Model):
    nom = models.CharField(_("nom interne"), max_length=120)
    emplacement = models.CharField(
        _("emplacement"), max_length=24, choices=Emplacement.choices, default=Emplacement.ACCUEIL
    )
    titre = models.CharField(_("titre éditorial"), max_length=60)
    accroche = models.CharField(_("phrase d’accroche"), max_length=160, blank=True)
    visuel = models.ForeignKey(
        "medias.Media", on_delete=models.PROTECT, related_name="campagnes", verbose_name=_("visuel")
    )
    collection = models.ForeignKey(
        "catalog.Collection",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="campagnes",
        verbose_name=_("collection liée"),
    )
    produit = models.ForeignKey(
        "catalog.Produit",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="campagnes",
        verbose_name=_("produit lié"),
    )
    canal = models.CharField(_("canal prévu"), max_length=12, choices=Canal.choices)
    angle = models.CharField(_("angle"), max_length=160, blank=True)
    debut = models.DateTimeField(_("début"))
    fin = models.DateTimeField(_("fin"))
    utm_source = models.CharField("utm_source", max_length=60, blank=True)
    utm_medium = models.CharField("utm_medium", max_length=60, blank=True)
    utm_campaign = models.CharField("utm_campaign", max_length=60, blank=True)
    utm_content = models.CharField("utm_content", max_length=60, blank=True)
    statut = models.CharField(
        _("statut"), max_length=12, choices=StatutCampagne.choices, default=StatutCampagne.BROUILLON, db_index=True
    )
    motif_retrait = models.CharField(_("motif du retrait"), max_length=300, blank=True)
    est_demo = models.BooleanField(_("campagne de démonstration"), default=False)
    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)
    programmee_le = models.DateTimeField(null=True, blank=True)
    retiree_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("campagne")
        verbose_name_plural = _("campagnes")
        ordering = ["-debut"]
        constraints = [
            models.CheckConstraint(condition=models.Q(fin__gt=models.F("debut")), name="campagne_fin_apres_debut"),
            models.CheckConstraint(
                condition=(
                    models.Q(collection__isnull=False, produit__isnull=True)
                    | models.Q(collection__isnull=True, produit__isnull=False)
                ),
                name="campagne_une_destination",
            ),
            ExclusionConstraint(
                name="campagnes_sans_chevauchement",
                expressions=[
                    (TsTzRange("debut", "fin", RangeBoundary()), RangeOperators.OVERLAPS),
                    ("emplacement", RangeOperators.EQUAL),
                ],
                condition=models.Q(statut="programmee"),
            ),
        ]

    def __str__(self):
        return self.nom

    def etat(self, maintenant=None):
        maintenant = maintenant or timezone.now()
        if self.statut == StatutCampagne.BROUILLON:
            return Etat.BROUILLON
        if self.statut == StatutCampagne.RETIREE:
            return Etat.RETIREE
        if maintenant < self.debut:
            return Etat.A_VENIR
        if maintenant < self.fin:
            return Etat.EN_COURS
        return Etat.TERMINEE

    def get_etat_display(self):
        return Etat(self.etat()).label

    @property
    def modifiable(self):
        return self.statut == StatutCampagne.BROUILLON

    @property
    def destination_libelle(self):
        return self.collection.nom if self.collection_id else self.produit.nom

    def chemin_destination(self):
        if self.collection_id:
            return reverse("collection", urlconf="nevarys.urls_beauty", args=[self.collection.slug])
        return reverse("produit", urlconf="nevarys.urls_beauty", args=[self.produit.slug])

    def utm(self):
        return {
            "utm_source": self.utm_source or self.canal,
            "utm_medium": self.utm_medium or MEDIUM_PAR_CANAL.get(self.canal, "referral"),
            "utm_campaign": self.utm_campaign or slugify(self.nom)[:60],
            **({"utm_content": self.utm_content} if self.utm_content else {}),
        }

    def lien_campagne(self):
        """Lien à diffuser manuellement dans le canal prévu."""
        return f"{settings.NEVARYS_BEAUTY_URL}{self.chemin_destination()}?{urlencode(self.utm())}"
