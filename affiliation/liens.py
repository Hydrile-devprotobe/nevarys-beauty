"""Liens personnels : création, révocation, URL de partage manuel. Aucun envoi automatique, aucune donnée perso."""

from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from catalog.models import Produit
from operations.models import AuditEvent, journaliser

from .cycle import PERM_GERER
from .models import Affilie, CanalPartage, LienAffilie, ParametresAffiliation, StatutAffilie


class LienRefuse(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def creer_lien(affilie_id, *, produit_slug="", canal=CanalPartage.AUTRE):
    if canal not in CanalPartage.values:
        raise LienRefuse("canal", _("Canal inconnu."))
    produit = None
    if produit_slug:
        produit = Produit.objects.filter(slug=produit_slug, statut="publie").first()
        if produit is None:
            raise LienRefuse("produit", _("Produit introuvable."))
    with transaction.atomic():
        affilie = Affilie.objects.select_for_update().get(pk=affilie_id)
        if affilie.statut != StatutAffilie.ACTIF:
            raise LienRefuse("statut", _("Les liens sont réservés aux affiliés actifs."))
        maximum = ParametresAffiliation.courants().liens_max
        if affilie.liens.filter(actif=True, revoque_le__isnull=True).count() >= maximum:
            raise LienRefuse("maximum", _("Nombre maximal de liens actifs atteint : révoquez-en un."))
        lien = LienAffilie.objects.create(affilie=affilie, produit=produit, canal=canal)
        journaliser(
            AuditEvent.Action.AFFILIATION,
            acteur_libelle="affilié",
            cible=affilie,
            operation="lien_cree",
            lien=lien.code,
        )
    return lien


def revoquer_lien(lien_id, *, affilie_id=None, acteur=None):
    """Révocation par l'affilié (son lien seulement) ou par du personnel habilité. Idempotente."""
    with transaction.atomic():
        lien = LienAffilie.objects.select_for_update().get(pk=lien_id)
        if affilie_id is not None and lien.affilie_id != affilie_id:
            raise LienRefuse("introuvable", _("Lien introuvable."))  # même réponse qu'un lien inexistant (IDOR)
        if affilie_id is None and not (acteur and acteur.has_perm(PERM_GERER)):
            raise LienRefuse("permission", _("Action non autorisée pour votre rôle."))
        if lien.revoque_le is None:
            lien.actif, lien.revoque_le, lien.revoque_par = False, timezone.now(), acteur
            lien.save(update_fields=["actif", "revoque_le", "revoque_par"])
            journaliser(
                AuditEvent.Action.AFFILIATION,
                acteur=acteur,
                acteur_libelle="affilié" if acteur is None else "",
                cible=lien.affilie,
                operation="lien_revoque",
                lien=lien.code,
            )
    return lien


def chemin(lien):
    """Chemin public du lien (boutique ou fiche produit) ; le code seul est dans la requête, jamais un jeton privé."""
    base = reverse("produit", args=[lien.produit.slug]) if lien.produit_id else reverse("accueil")
    return f"{base}?aff={lien.code}"


def message_de_partage(lien, url):
    """Texte prérempli, copié ou partagé MANUELLEMENT par l'affilié (mention de partenariat incluse)."""
    nom = lien.produit.nom if lien.produit_id else _("la boutique NÉVARYS BEAUTY")
    return _("Je vous recommande %(nom)s. (Lien de partenariat) %(url)s") % {"nom": nom, "url": url}
