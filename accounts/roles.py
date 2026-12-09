"""Rôles WORKSHOP : source unique des groupes et de leurs permissions.

Les groupes sont recréés à l'identique après chaque migrate. Toute
modification passe par ce fichier, revu en code, puis par
`manage.py nevarys_synchroniser_roles`.
"""

from django.utils.translation import gettext_lazy as _

DIRECTION = "Direction"  # administration générale
CATALOGUE = "Catalogue et Communication"
LOGISTIQUE = "Logistique"
# LOT 03 (ajouts, aucun rôle historique retiré ni réduit) :
ADMINISTRATION = "Administration"
VENTES = "Ventes et centre d'appels"
CATALOGUE_STOCK = "Catalogue et stock"
FINANCE = "Finance"
LECTURE = "Lecture seule"
NOMS = (DIRECTION, CATALOGUE, LOGISTIQUE, ADMINISTRATION, VENTES, CATALOGUE_STOCK, FINANCE, LECTURE)
# Groupe historique (LOT 03) conservé : l'identité d'affilié du LOT 04 est le modèle affiliation.Affilie,
# jamais un compte WORKSHOP ; ce groupe reste sans aucune permission, jamais d'accès à WORKSHOP
# (absent de NOMS : a_acces_workshop le refuse même si le compte est staff).
AFFILIE = "Affilié (futur)"
ROLES_SANS_WORKSHOP = (AFFILIE,)
# Rôles que seule la Direction peut attribuer, retirer, suspendre ou révoquer.
ROLES_SENSIBLES = (DIRECTION, ADMINISTRATION)
# Combinaisons refusées à l'attribution (séparation des tâches) : qui déclare un encaissement ne le vérifie pas.
COMBINAISONS_INTERDITES = (
    frozenset({FINANCE, LOGISTIQUE}),
    frozenset({FINANCE, VENTES}),
)

# Permissions métier portées par le modèle non géré accounts.Habilitation.
PERMISSIONS = [
    ("acces_workshop", _("Accéder à WORKSHOP")),
    ("gerer_catalogue", _("Créer et modifier les fiches produit")),
    ("publier_catalogue", _("Publier et dépublier les fiches")),
    ("modifier_prix", _("Modifier les prix")),
    ("gerer_medias", _("Gérer la médiathèque")),
    ("gerer_campagnes", _("Gérer les campagnes éditoriales")),
    ("voir_stock", _("Voir le stock")),
    ("ajuster_stock", _("Enregistrer des mouvements de stock")),
    ("voir_commandes", _("Voir les commandes")),
    ("voir_coordonnees_clients", _("Voir les coordonnées des clients")),
    ("traiter_expeditions", _("Préparer, expédier et traiter les retours")),
    ("voir_crm", _("Voir les fiches clients et leurs notes (CRM)")),
    ("voir_agregats_crm", _("Voir les segments et préférences clients (agrégats)")),
    ("gerer_promotions", _("Créer et gérer les promotions, codes et bannières")),
    (
        "voir_supervision",
        _("Superviser la plateforme : services, tâches, messages sortants, sauvegardes, incidents (Direction)"),
    ),
    ("gerer_inventaire", _("Inventaire physique, réapprovisionnement et checklist de préparation")),
    ("valider_inventaire", _("Valider les écarts d'inventaire au-delà du seuil (Direction)")),
    ("voir_analytics", _("Consulter les analyses et générer des rapports (Direction)")),
    ("gerer_contenus", _("Rédiger, planifier et publier les contenus éditoriaux")),
    ("gerer_faq", _("Tenir la base de connaissances FAQ")),
    ("gerer_messagerie", _("Répondre aux clients : messagerie, tickets et satisfaction")),
    ("gerer_notifications", _("Régler les notifications internes (Direction)")),
    ("gerer_cartes_cadeaux", _("Gérer les cartes cadeaux (création, blocage, ajustements)")),
    ("gerer_fidelite", _("Piloter le programme NÉVARYS PRIVILÈGE (règles, points, récompenses)")),
    ("valider_promotions", _("Valider les promotions au-delà du seuil de remise")),
    ("voir_abonnes", _("Voir les abonnés et leurs échéances")),
    ("gerer_abonnes", _("Suspendre, résilier ou relancer un abonnement")),
    ("rapprocher_paiements", _("Rapprocher les paiements")),
    ("rembourser", _("Lancer un remboursement")),
    ("gerer_reglages", _("Gérer les réglages (marchés, zones)")),
    ("gerer_equipe", _("Gérer l'équipe, les rôles et le MFA")),
    # LOT 03 : livraison, encaissement à la livraison (simulation) et séparation des tâches financières.
    ("livrer_commandes", _("Affecter un livreur et enregistrer les tentatives de livraison")),
    ("declarer_encaissements", _("Déclarer un encaissement à la livraison et la remise de caisse")),
    ("gerer_encaissements", _("Vérifier et rapprocher les encaissements à la livraison (Finance)")),
    ("approuver_corrections", _("Approuver une correction financière demandée par une autre personne")),
    ("voir_finance", _("Consulter les encaissements et la finance sans agir")),
]
_TOUTES = [("accounts", code) for code, _libelle in PERMISSIONS]

ROLES = {
    DIRECTION: _TOUTES
    + [
        ("accounts", "view_user"),
        ("accounts", "add_user"),
        ("accounts", "change_user"),
        ("auth", "view_group"),
        ("operations", "view_auditevent"),
        ("orders", "view_politique"),
        ("orders", "add_politique"),
        ("orders", "change_politique"),
        # Demandes de réservation (LOT 02) : permissions portées par demandes_resa.DemandeReservation.
        ("demandes_resa", "traiter_demandes"),
        ("demandes_resa", "regler_reservations"),
        ("demandes_resa", "convertir_demandes"),
        # LOT 04 : affiliation (voir, valider/suspendre, attribuer manuellement).
        ("affiliation", "voir_affiliation"),
        ("affiliation", "gerer_affiliation"),
        ("affiliation", "attribuer_affiliation"),
        # LOT 05 : commissions SIMULÉES. La Direction approuve les règles mais ne les propose pas (revue fraude n° 2 :
        # séparation par rôle, la Finance propose) ; quatre yeux imposés en plus par les services.
        *[
            ("commissions", c)
            for c in (
                "voir_commissions",
                "traiter_commissions",
                "approuver_regles_commission",
                "demander_correction_attribution",
                "approuver_correction_attribution",
                "rapprocher_commissions",
                "gerer_dossiers_apres_vente",
            )
        ],
        # LOT 06 : retraits SIMULÉS. La Direction approuve (seconde validation) et instruit les incidents ; elle ne
        # soumet pas, ne revoit pas (première validation) et ne rapproche pas : trois fonctions, personnes distinctes.
        *[("retraits", c) for c in ("voir_retraits", "approuver_retraits", "gerer_incidents_retraits")],
        # Référentiels du marché, gérés dans l'administration (Direction).
        *[
            ("catalog", f"{action}_{modele}")
            for modele in ("marche", "zonelivraison", "categorie", "classefiscale")
            for action in ("view", "add", "change")
        ],
    ],
    CATALOGUE: [
        ("accounts", c)
        for c in (
            "acces_workshop",
            "gerer_catalogue",
            "publier_catalogue",
            "gerer_medias",
            "gerer_campagnes",
            "gerer_promotions",
            "gerer_contenus",
            "gerer_faq",
            "voir_agregats_crm",
        )
    ],
    LOGISTIQUE: [
        ("accounts", c)
        for c in (
            "acces_workshop",
            "voir_stock",
            "ajuster_stock",
            "voir_commandes",
            "voir_coordonnees_clients",
            "traiter_expeditions",
            "voir_abonnes",
            "gerer_messagerie",
            "gerer_faq",
            "gerer_inventaire",
        )
    ]
    + [("accounts", "livrer_commandes"), ("accounts", "declarer_encaissements")]
    + [("demandes_resa", "traiter_demandes"), ("demandes_resa", "convertir_demandes")],
    ADMINISTRATION: [
        ("accounts", c)
        for c in (
            "acces_workshop",
            "gerer_equipe",
            "gerer_reglages",
            "voir_supervision",
            "voir_commandes",
            "voir_stock",
            "voir_finance",
        )
    ],
    VENTES: [
        ("accounts", c)
        for c in (
            "acces_workshop",
            "voir_commandes",
            "voir_coordonnees_clients",
            "voir_crm",
            "gerer_messagerie",
            "gerer_faq",
            "voir_stock",
        )
    ]
    + [("demandes_resa", "traiter_demandes"), ("demandes_resa", "convertir_demandes")]
    + [("affiliation", "voir_affiliation"), ("affiliation", "attribuer_affiliation")]  # LOT 04 : pas de validation
    + [("commissions", "demander_correction_attribution")],  # LOT 05 : demande seulement, jamais la décision
    CATALOGUE_STOCK: [
        ("accounts", c)
        for c in (
            "acces_workshop",
            "gerer_catalogue",
            "publier_catalogue",
            "gerer_medias",
            "voir_stock",
            "ajuster_stock",
            "gerer_inventaire",
        )
    ],
    FINANCE: [
        ("accounts", c)
        for c in (
            "acces_workshop",
            "voir_commandes",
            "voir_finance",
            "rapprocher_paiements",
            "gerer_encaissements",
            "approuver_corrections",
        )
    ]
    + [
        ("commissions", c)
        for c in (
            "voir_commissions",
            "traiter_commissions",
            "proposer_regles_commission",
            "demander_correction_attribution",
            "approuver_correction_attribution",
            "rapprocher_commissions",
            "gerer_dossiers_apres_vente",
        )
    ]
    + [
        ("retraits", c)
        for c in (
            "voir_retraits",
            "revoir_retraits",
            "soumettre_retraits",
            "gerer_incidents_retraits",
            "rapprocher_retraits",
        )
    ],  # LOT 05 : la Finance propose les règles, la Direction les approuve ; LOT 06 : revue, soumission, rapprochement
    LECTURE: [("accounts", c) for c in ("acces_workshop", "voir_commandes", "voir_stock", "voir_finance")],
    AFFILIE: [],
}


def synchroniser_roles(using="default"):
    from django.contrib.auth.models import Group, Permission

    for nom, codes in ROLES.items():  # rôles ajoutés au LOT 03 créés ici ; les historiques restent identiques
        groupe, _cree = Group.objects.using(using).get_or_create(name=nom)
        permissions = [
            p
            for app, code in codes
            for p in Permission.objects.using(using).filter(content_type__app_label=app, codename=code)
        ]
        groupe.permissions.set(permissions)


def roles_de(user):
    if not getattr(user, "is_authenticated", False):
        return set()
    return set(user.groups.filter(name__in=NOMS).values_list("name", flat=True))


def a_acces_workshop(user):
    """Compte actif, staff, membre d'un rôle et autorisé à WORKSHOP.

    Un superutilisateur sans rôle n'a pas accès : le rôle est obligatoire.
    """
    return bool(
        getattr(user, "is_authenticated", False)
        and user.is_active
        and user.is_staff
        and roles_de(user)
        and user.has_perm("accounts.acces_workshop")
    )


def combinaison_refusee(noms):
    """Retourne la combinaison interdite contenue dans `noms`, ou None. Un affilié ne cumule aucun rôle WORKSHOP."""
    noms = set(noms)
    if AFFILIE in noms and noms & set(NOMS):
        return frozenset({AFFILIE, *(noms & set(NOMS))})
    for combinaison in COMBINAISONS_INTERDITES:
        if combinaison <= noms:
            return combinaison
    return None
