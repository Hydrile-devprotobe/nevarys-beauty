"""Contrôles avant publication et changements de statut journalisés.

Un brouillon peut être incomplet. La publication, et toute modification
d'une fiche déjà publiée, exige la liste de contrôle complète pour sa famille.
"""

from dataclasses import dataclass

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser

from .models import ComposantVariante, Famille, ImageProduit, Prix, Produit, Statut, ZoneLivraison, marche_actif


@dataclass(frozen=True)
class Controle:
    libelle: str
    ok: bool


class PublicationRefusee(Exception):
    def __init__(self, manques):
        super().__init__(", ".join(manques))
        self.manques = manques


def donnees_controles(produits, marche):
    """Prix, visuels, zones et compositions de toute une liste, en quatre requêtes : la page Catalogue contrôle chaque
    fiche. Mêmes règles que pour une seule fiche ; seule la lecture est groupée."""
    pks = [p.pk for p in produits]
    images, liens = {}, {}
    for i in ImageProduit.objects.filter(produit__in=pks).select_related("media"):
        images.setdefault(i.produit_id, []).append(i)
    for lien in ComposantVariante.objects.filter(parent__produit__in=pks).select_related(
        "parent", "composant__produit"
    ):
        liens.setdefault(lien.parent.produit_id, []).append(lien)
    zones = ZoneLivraison.objects.livrables(marche) if marche else ZoneLivraison.objects.none()
    return {
        "prix": set(
            Prix.objects.filter(variante__produit__in=pks, marche=marche).values_list("variante_id", flat=True)
        ),
        "images": images,
        "liens": liens,
        "transportables": set(zones.filter(produits_autorises__in=pks).values_list("produits_autorises", flat=True)),
    }


def controles(produit, marche=None, donnees=None):
    marche = marche or marche_actif()
    donnees = donnees or donnees_controles([produit], marche)
    variantes = [v for v in produit.variantes.all() if v.actif]
    prix, images = donnees["prix"], donnees["images"].get(produit.pk, [])
    famille = produit.categorie.famille if produit.categorie_id else None
    liste = [
        Controle(
            _("Nom, catégorie et description courte"),
            bool(produit.nom.strip() and famille and produit.accroche.strip()),
        ),
        Controle(_("Au moins une variante en vente"), bool(variantes)),
        Controle(
            _("Prix en %(devise)s pour chaque variante en vente") % {"devise": marche.devise if marche else "?"},
            bool(variantes) and marche is not None and all(v.pk in prix for v in variantes),
        ),
        Controle(
            _("Au moins un visuel avec texte alternatif et droits consignés"), any(i.media.publiable for i in images)
        ),
        Controle(_("Tous les visuels documentés (texte alternatif, droits)"), all(i.media.publiable for i in images)),
    ]
    if famille in (Famille.COSMETIQUE, Famille.PARFUM):
        liste += [
            Controle(_("Fonction"), bool(produit.fonction.strip())) if famille == Famille.COSMETIQUE else None,
            Controle(_("Liste INCI"), bool(produit.inci.strip())),
            Controle(_("Quantité nette sur chaque variante"), bool(variantes) and all(v.contenance for v in variantes)),
            Controle(_("Précautions"), bool(produit.precautions.strip())),
            Controle(_("Référence du dossier fournisseur"), bool(produit.dossier_fournisseur.strip())),
        ]
    if famille == Famille.PARFUM:
        liste += [
            Controle(_("Format (concentration)"), bool(produit.concentration.strip())),
            Controle(_("Notes approuvées"), bool(produit.notes.strip())),
            Controle(
                _("Autorisation de transport sur au moins une zone livrable"), produit.pk in donnees["transportables"]
            ),
        ]
    if famille == Famille.TEXTILE:
        liste += [
            Controle(_("Composition"), bool(produit.composition.strip())),
            Controle(_("Taille sur chaque variante"), bool(variantes) and all(v.taille for v in variantes)),
            Controle(_("Guide des mesures"), bool(produit.guide_mesures.strip())),
        ]
    if famille == Famille.COMPOSE:
        liens = donnees["liens"].get(produit.pk, [])
        fixes = [lien for lien in liens if not lien.optionnel]
        choix = [lien for lien in liens if lien.optionnel]
        liste += [
            Controle(_("Composition renseignée (au moins un composant)"), bool(liens)),
            Controle(
                _("Chaque composant est un produit publié et en vente"),
                bool(liens)
                and all(lien.composant.actif and lien.composant.produit.statut == Statut.PUBLIE for lien in liens),
            ),
            Controle(
                _("Box configurable : au moins autant d'articles au choix que d'articles à choisir"),
                (not produit.nb_choix and not choix) or (bool(produit.nb_choix) and len(choix) >= produit.nb_choix),
            ),
            Controle(_("Au moins un article de composition fixe ou au choix"), bool(fixes or choix)),
        ]
    if settings.NEVARYS_ENV == "production":
        liste.append(
            Controle(
                _("Fiche réelle (les fiches de démonstration ne sont pas publiables en production)"),
                not produit.est_demo,
            )
        )
    return [c for c in liste if c is not None]


def manques(produit, marche=None, donnees=None):
    return [c.libelle for c in controles(produit, marche, donnees) if not c.ok]


def publier(produit, auteur):
    """Publie après contrôle ; un refus est journalisé hors de la transaction annulée."""
    absents = _publier(produit, auteur)
    if absents:
        journaliser(AuditEvent.Action.PRODUIT_REFUSE, acteur=auteur, cible=produit, manques=absents)
        raise PublicationRefusee(absents)
    produit.refresh_from_db()
    return produit


@transaction.atomic
def _publier(produit, auteur):
    produit = Produit.objects.select_for_update().get(pk=produit.pk)
    absents = manques(produit)
    if absents:
        return absents
    ancien = produit.statut
    produit.statut = Statut.PUBLIE
    produit.publie_le = timezone.now()
    produit.save(update_fields=["statut", "publie_le", "modifie_le"])
    from media.services import publier_si_documente

    for image in produit.images.select_related("media"):
        publier_si_documente(image.media, auteur)  # dérivés copiés dans l'espace public
    journaliser(
        AuditEvent.Action.PRODUIT_PUBLIE,
        acteur=auteur,
        cible=produit,
        avant=ancien,
        variantes=list(produit.variantes.filter(actif=True).values_list("sku", flat=True)),
    )
    return []


@transaction.atomic
def archiver(produit, auteur):
    produit = Produit.objects.select_for_update().get(pk=produit.pk)
    ancien = produit.statut
    produit.statut = Statut.ARCHIVE
    produit.save(update_fields=["statut", "modifie_le"])
    journaliser(AuditEvent.Action.PRODUIT_ARCHIVE, acteur=auteur, cible=produit, avant=ancien)
    return produit


@transaction.atomic
def repasser_en_brouillon(produit, auteur):
    produit = Produit.objects.select_for_update().get(pk=produit.pk)
    ancien = produit.statut
    produit.statut = Statut.BROUILLON
    produit.save(update_fields=["statut", "modifie_le"])
    journaliser(AuditEvent.Action.PRODUIT_MODIFIE, acteur=auteur, cible=produit, avant=ancien, apres="brouillon")
    return produit
