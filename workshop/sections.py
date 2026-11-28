"""Sections WORKSHOP : navigation et permission serveur exigée."""

from dataclasses import dataclass

from django.urls import reverse
from django.utils.translation import gettext_lazy as _


@dataclass(frozen=True)
class Section:
    cle: str
    titre: str
    icone: str
    permission: str
    description: str
    vue: str | None = None  # None : module à venir (page d'attente)
    lot: str = ""

    @property
    def url(self):
        return reverse(self.vue) if self.vue else reverse("workshop:section", args=[self.cle])

    @property
    def disponible(self):
        return self.vue is not None


SECTIONS = (
    Section(
        "catalogue",
        _("Catalogue"),
        "boutique",
        "accounts.gerer_catalogue",
        _("Fiches produit, variantes SKU, visuels, aperçu et publication."),
        vue="workshop:produits",
    ),
    Section(
        "collections",
        _("Collections"),
        "image",
        "accounts.gerer_catalogue",
        _("Sélections éditoriales et ouverture de l’accueil."),
        vue="workshop:collections",
    ),
    Section(
        "clients",
        _("Clients"),
        "utilisateur",
        "accounts.voir_crm",
        _("Fiches, historique d’achats, notes internes et clients VIP (Direction)."),
        vue="workshop:clients",
    ),
    Section(
        "segments",
        _("Segments clients"),
        "tableau",
        "accounts.voir_agregats_crm",
        _("Segmentation par montant, récence, fréquence et zone ; préférences agrégées."),
        vue="workshop:segments",
    ),
    Section(
        "box",
        _("Box et coffrets"),
        "boite",
        "accounts.gerer_catalogue",
        _("Coffrets, Box, composition, formules d’abonnement, préparation et expédition."),
        vue="workshop:box_liste",
    ),
    Section(
        "abonnements",
        _("Abonnements"),
        "tableau",
        "accounts.voir_agregats_crm",
        _("Tableau de bord et statistiques des abonnements."),
        vue="workshop:box_tableau",
    ),
    Section(
        "abonnes",
        _("Abonnés"),
        "utilisateur",
        "accounts.voir_abonnes",
        _("Abonnés, échéances, suspensions et résiliations."),
        vue="workshop:box_abonnes",
    ),
    Section(
        "avis",
        _("Avis clients"),
        "info",
        "accounts.gerer_catalogue",
        _("Modération des avis, réponse officielle et note moyenne."),
        vue="workshop:avis",
    ),
    Section(
        "promotions",
        _("Promotions"),
        "etiquette",
        "accounts.gerer_promotions",
        _("Promotions automatiques, validation Direction au-delà du seuil, suspension."),
        vue="workshop:promotions",
    ),
    Section(
        "promotions_codes",
        _("Codes promotionnels"),
        "etiquette",
        "accounts.gerer_promotions",
        _("Codes à saisir au panier, limites d’usage globales et par client."),
        vue="workshop:promotions_codes",
    ),
    Section(
        "promotions_flash",
        _("Ventes flash"),
        "campagne",
        "accounts.gerer_promotions",
        _("Remises limitées dans le temps, compte à rebours piloté par le serveur."),
        vue="workshop:promotions_flash",
    ),
    Section(
        "bannieres",
        _("Bannières"),
        "image",
        "accounts.gerer_promotions",
        _("Bandeau d’annonce BEAUTY, période et priorité."),
        vue="workshop:bannieres",
    ),
    Section(
        "referentiels",
        _("Marques et familles"),
        "etiquette",
        "accounts.gerer_catalogue",
        _("Marques et familles olfactives proposées dans les filtres de la boutique."),
        vue="workshop:referentiels",
    ),
    Section(
        "medias",
        _("Médias"),
        "image",
        "accounts.gerer_medias",
        _("Visuels téléversés, texte alternatif et droits d’usage."),
        vue="workshop:medias",
    ),
    Section(
        "stock",
        _("Stock"),
        "stock",
        "accounts.voir_stock",
        _("Disponible, réservé, lots fournisseurs et mouvements motivés."),
        vue="workshop:stock",
    ),
    Section(
        "campagnes",
        _("Campagnes"),
        "campagne",
        "accounts.gerer_campagnes",
        _("Mise en avant planifiée de l’accueil et liens UTM."),
        vue="workshop:campagnes",
    ),
    Section(
        "commandes",
        _("Commandes"),
        "suivi",
        "accounts.voir_commandes",
        _("Paiements vérifiés, préparation, expédition et livraison."),
        vue="workshop:commandes",
    ),
    Section(
        "sav",
        _("SAV et retours"),
        "demitour",
        "accounts.voir_commandes",
        _("Demandes des acheteurs, réception et inspection des retours."),
        vue="workshop:sav_liste",
    ),
    Section(
        "rapprochement",
        _("Rapprochement"),
        "tableau",
        "accounts.rapprocher_paiements",
        _("Encaissé, commissions, versé, remboursé ; import et export par référence."),
        vue="workshop:rapprochement",
    ),
    Section(
        "reglages",
        _("Réglages"),
        "reglages",
        "accounts.gerer_reglages",
        _("Profil du marché, zones livrables, textes légaux et configuration en lecture."),
        vue="workshop:reglages",
    ),
)
PAR_CLE = {s.cle: s for s in SECTIONS}


def sections_autorisees(user):
    return [s for s in SECTIONS if user.has_perm(s.permission)]
