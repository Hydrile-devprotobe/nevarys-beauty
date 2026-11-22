"""Sections WORKSHOP : navigation et permission serveur exigée."""

from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _


@dataclass(frozen=True)
class Section:
    cle: str
    titre: str
    icone: str
    permission: str
    lot: str
    description: str


SECTIONS = (
    Section(
        "catalogue",
        _("Catalogue"),
        "boutique",
        "accounts.gerer_catalogue",
        "2",
        _("Fiches produit, variantes SKU, brouillon, aperçu et publication."),
    ),
    Section(
        "medias",
        _("Médias"),
        "image",
        "accounts.gerer_medias",
        "2",
        _("Téléversement, texte alternatif et droits d’usage."),
    ),
    Section(
        "campagnes",
        _("Campagnes"),
        "campagne",
        "accounts.gerer_campagnes",
        "2",
        _("Mise en avant planifiée de l’accueil et liens UTM."),
    ),
    Section(
        "commandes",
        _("Commandes"),
        "suivi",
        "accounts.voir_commandes",
        "3",
        _("Préparation, expédition, retours et rapprochement."),
    ),
    Section("stock", _("Stock"), "stock", "accounts.voir_stock", "2", _("Disponible, réservé et mouvements motivés.")),
    Section(
        "reglages",
        _("Réglages"),
        "reglages",
        "accounts.gerer_reglages",
        "2",
        _("Profil de marché Cameroun, zones livrables."),
    ),
)
PAR_CLE = {s.cle: s for s in SECTIONS}


def sections_autorisees(user):
    return [s for s in SECTIONS if user.has_perm(s.permission)]
