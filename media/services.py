"""Publication et retrait des visuels.

Publier copie les seuls dérivés WebP d'un visuel documenté dans l'espace
public, sous une clé versionnée. Retirer supprime ces objets publics et
change la version : une URL déjà diffusée ne redevient jamais valide, même
si le visuel est republié. L'original reste toujours privé.
"""

import secrets

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser

from .models import Media, StatutMedia
from .stockage import ObjetIntrouvable, stockage, stockage_public


def cle_privee(media, largeur):
    return f"derives/{media.cle}/{largeur}.webp"


def cle_publique(media, largeur):
    return f"derives/{media.cle}/{media.empreinte}/{largeur}.webp"


def usages(media):
    """Contenus qui référencent le visuel, avec leur visibilité publique."""
    from campaigns.models import Campagne, StatutCampagne
    from catalog.models import Statut

    resultat = []
    for image in media.images_produit.select_related("produit"):
        resultat.append(("produit", image.produit.nom, image.produit.statut == Statut.PUBLIE))
    for collection in media.collections.all():
        resultat.append(("collection", collection.nom, collection.statut == Statut.PUBLIE))
    maintenant = timezone.now()
    for campagne in Campagne.objects.filter(visuel=media):
        public = campagne.statut == StatutCampagne.PROGRAMMEE and campagne.fin > maintenant
        resultat.append(("campagne", campagne.nom, public))
    return resultat


def usages_publics(media):
    return [u for u in usages(media) if u[2]]


def publier(media, acteur=None):
    """Publie les dérivés. Idempotent : recopie les objets publics manquants."""
    media = Media.objects.get(pk=media.pk)
    manques = media.manques_publication()
    if manques:
        raise ValidationError(_("Visuel non publiable. Manque : %(m)s.") % {"m": ", ".join(manques)})
    prive, public = stockage(), stockage_public()
    for largeur in media.tailles():
        cible = cle_publique(media, largeur)
        if not public.existe(cible):
            public.enregistrer(cible, prive.lire(cle_privee(media, largeur)), "image/webp")
    if media.statut == StatutMedia.PUBLIE:
        return media
    with transaction.atomic():
        media = Media.objects.select_for_update().get(pk=media.pk)
        media.statut = StatutMedia.PUBLIE
        media.publie_le = timezone.now()
        media.save(update_fields=["statut", "publie_le"])
        journaliser(
            AuditEvent.Action.MEDIA_PUBLIE, acteur=acteur, cible=media, version=media.empreinte, tailles=media.tailles()
        )
    return media


def publier_si_documente(media, acteur=None):
    """Utilisé quand un contenu publié référence le visuel (fiche, collection, campagne)."""
    if media is not None and media.publiable:
        return publier(media, acteur)
    return media


class RetraitRefuse(ValidationError):
    pass


def retirer(media, acteur=None, *, motif="", force=False):
    """Supprime les objets publics et invalide la version.

    Refusé si un contenu public l'utilise encore, sauf retrait exceptionnel
    (``force``, Direction) : la fiche ou la campagne s'affiche alors sans ce
    visuel jusqu'à son remplacement.
    """
    motif = motif.strip()
    if not motif:
        raise RetraitRefuse(_("Indiquez le motif du retrait."))
    en_ligne = usages_publics(media)
    if en_ligne and not force:
        raise RetraitRefuse(
            _("Visuel encore utilisé en ligne : %(u)s. Retirez-le de ces contenus ou demandez un retrait exceptionnel.")
            % {"u": ", ".join(nom for _t, nom, _p in en_ligne)}
        )
    public = stockage_public()
    supprimes = []
    for nom in public.lister(f"derives/{media.cle}/"):
        public.supprimer(nom)
        supprimes.append(nom)
    with transaction.atomic():
        media = Media.objects.select_for_update().get(pk=media.pk)
        ancienne = media.empreinte
        media.statut = StatutMedia.PRIVE
        media.publie_le = None
        media.empreinte = secrets.token_hex(6)  # les URL diffusées ne redeviennent jamais valides
        media.save(update_fields=["statut", "publie_le", "empreinte"])
        journaliser(
            AuditEvent.Action.MEDIA_RETIRE,
            acteur=acteur,
            cible=media,
            motif=motif[:300],
            exceptionnel=bool(en_ligne),
            usages=[f"{t} : {nom}" for t, nom, _p in en_ligne],
            version_retiree=ancienne,
            objets_supprimes=len(supprimes),
        )
    return media


def lire_publie(media, largeur):
    try:
        return stockage_public().lire(cle_publique(media, largeur))
    except ObjetIntrouvable:
        return None
