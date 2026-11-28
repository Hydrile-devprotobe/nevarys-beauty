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
        "fidelite",
        _("PRIVILÈGE"),
        "etiquette",
        "accounts.gerer_fidelite",
        _("Tableau du programme de fidélité, passif de points et ouverture commerciale."),
        vue="workshop:fidelite",
    ),
    Section(
        "fidelite_regles",
        _("Règles PRIVILÈGE"),
        "reglages",
        "accounts.gerer_fidelite",
        _("Taux de gain, valeur du point, validité, seuils des niveaux (modifications auditées)."),
        vue="workshop:fidelite_regles",
    ),
    Section(
        "fidelite_points",
        _("Points clients"),
        "utilisateur",
        "accounts.gerer_fidelite",
        _("Solde, lots et ajustements motivés d'un client."),
        vue="workshop:fidelite_points",
    ),
    Section(
        "fidelite_niveaux",
        _("Niveaux VIP"),
        "tableau",
        "accounts.gerer_fidelite",
        _("Répartition des membres par niveau sur 12 mois glissants."),
        vue="workshop:fidelite_niveaux",
    ),
    Section(
        "fidelite_recompenses",
        _("Récompenses"),
        "boite",
        "accounts.gerer_fidelite",
        _("Catalogue de récompenses échangeables contre des points."),
        vue="workshop:fidelite_recompenses",
    ),
    Section(
        "fidelite_historique",
        _("Transactions de points"),
        "suivi",
        "accounts.gerer_fidelite",
        _("Journal de tous les mouvements de points."),
        vue="workshop:fidelite_historique",
    ),
    Section(
        "fidelite_parrainage",
        _("Parrainage"),
        "utilisateur",
        "accounts.gerer_fidelite",
        _("Parrainages, filleuls, points distribués et taux de conversion."),
        vue="workshop:fidelite_parrainage",
    ),
    Section(
        "fidelite_conversions",
        _("Conversions"),
        "suivi",
        "accounts.gerer_fidelite",
        _("Parrainages à examiner (signaux de comptes multiples) et décisions récentes."),
        vue="workshop:fidelite_conversions",
    ),
    Section(
        "cartes_cadeaux",
        _("Cartes cadeaux"),
        "etiquette",
        "accounts.gerer_cartes_cadeaux",
        _("Cartes vendues ou offertes, solde, blocage, ajustements et montants proposés."),
        vue="workshop:cartes_cadeaux",
    ),
    Section(
        "cartes_cadeaux_creer",
        _("Créer une carte cadeau"),
        "plus",
        "accounts.gerer_cartes_cadeaux",
        _("Carte offerte par la Direction, avec motif et durée de validité."),
        vue="workshop:carte_cadeau_nouvelle",
    ),
    Section(
        "cartes_cadeaux_utilisations",
        _("Utilisations de cartes"),
        "suivi",
        "accounts.gerer_cartes_cadeaux",
        _("Historique des utilisations, restitutions et ajustements."),
        vue="workshop:cartes_cadeaux_utilisations",
    ),
    Section(
        "tickets",
        _("Tickets"),
        "suivi",
        "accounts.gerer_messagerie",
        _("Problèmes de commande signalés par les clients, avec échéance de 24 h ouvrées."),
        vue="workshop:tickets",
    ),
    Section(
        "messagerie",
        _("Messagerie client"),
        "info",
        "accounts.gerer_messagerie",
        _("Questions des clients et des visiteurs, réponses et pièces jointes."),
        vue="workshop:messagerie",
    ),
    Section(
        "satisfaction",
        _("Satisfaction"),
        "tableau",
        "accounts.gerer_messagerie",
        _("Notes données après résolution, délai de première réponse."),
        vue="workshop:satisfaction",
    ),
    Section(
        "notifications_marketing",
        _("Notifications marketing"),
        "campagne",
        "accounts.gerer_campagnes",
        _("Notifications internes d'actualités aux clients qui les ont acceptées."),
        vue="workshop:notifications_marketing",
    ),
    Section(
        "parametres_notifications",
        _("Paramètres de notifications"),
        "reglages",
        "accounts.gerer_notifications",
        _("Types de notifications internes et état des canaux externes (e-mail, push)."),
        vue="workshop:parametres_notifications",
    ),
    Section(
        "contenus",
        _("Articles et tutoriels"),
        "crayon",
        "accounts.gerer_contenus",
        _("Conseils, tutoriels et pages éditoriales : rédaction et publication contrôlée."),
        vue="workshop:contenus",
    ),
    Section(
        "contenus_videos",
        _("Vidéos"),
        "image",
        "accounts.gerer_contenus",
        _("Tutoriels vidéo hébergés par NÉVARYS (MP4 ou WebM)."),
        vue="workshop:contenus_videos",
    ),
    Section(
        "contenus_planification",
        _("Planification éditoriale"),
        "calendrier",
        "accounts.gerer_contenus",
        _("Brouillons et publications planifiées."),
        vue="workshop:contenus_planification",
    ),
    Section(
        "contenus_publies",
        _("Contenus publiés"),
        "ok",
        "accounts.gerer_contenus",
        _("Contenus en ligne ou planifiés."),
        vue="workshop:contenus_publies",
    ),
    Section(
        "contenus_stats",
        _("Statistiques des contenus"),
        "tableau",
        "accounts.gerer_contenus",
        _("Vues par contenu et par type."),
        vue="workshop:contenus_stats",
    ),
    Section(
        "faq",
        _("Base de connaissances FAQ"),
        "info",
        "accounts.gerer_faq",
        _("Questions fréquentes publiées sur BEAUTY."),
        vue="workshop:faq",
    ),
    Section(
        "offres_vip",
        _("Offres VIP"),
        "campagne",
        "accounts.gerer_promotions",
        _("Promotions réservées à un niveau PRIVILÈGE."),
        vue="workshop:offres_vip",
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
