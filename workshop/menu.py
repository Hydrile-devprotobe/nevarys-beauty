"""Menu WORKSHOP en 7 rubriques (LOT 03) : Accueil, Produits et stocks, Commandes et clients, Finance, Affiliés,
Équipe, Paramètres. Regroupement seul : aucune section supprimée (refonte précédente du 2026-11-28 : 8 groupes).

Chaque entrée rassemble des sections existantes (workshop/sections.py) affichées en onglets : aucune adresse, aucune
permission et aucune vue ne change. Une entrée n'apparaît que si l'utilisateur a le droit d'au moins un de ses
onglets ; elle mène au premier onglet autorisé. Les compteurs « À traiter » ne lisent que des agrégats autorisés.
"""

from dataclasses import dataclass, field

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from .sections import PAR_CLE

ACCUEIL = "tableau"


@dataclass(frozen=True)
class Entree:
    cle: str
    titre: str
    icone: str
    onglets: tuple  # (clé de section, libellé court)
    compteur: str = ""  # clé de compteur « À traiter » (voir a_traiter)
    barre: bool = True  # False : la page a déjà ses propres onglets (Box) ; l'entrée reste active pour ses sections


@dataclass(frozen=True)
class Groupe:
    cle: str
    titre: str
    entrees: tuple = field(default_factory=tuple)
    symbole: str = (
        "i-reglages"  # icône de la rubrique (sprites includes/icones, nv/symboles_espace, workshop/_symboles)
    )


MENU = (
    Groupe(
        "accueil",
        _("Accueil"),
        (
            Entree(
                "analytics",
                _("Analytics"),
                "tableau",
                (
                    ("analytics", _("Synthèse")),
                    ("analytics_ventes", _("Ventes")),
                    ("analytics_commandes", _("Commandes")),
                    ("analytics_produits", _("Produits")),
                    ("analytics_clients", _("Clients")),
                    ("analytics_geographie", _("Géographie")),
                    ("analytics_stocks", _("Stocks")),
                    ("analytics_paiements", _("Paiements")),
                    ("analytics_fidelite", _("Fidélité")),
                    ("analytics_conversions", _("Conversions")),
                ),
            ),
            Entree(
                "rapports",
                _("Rapports"),
                "tableau",
                (
                    ("rapports", _("Centre")),
                    ("rapports_generer", _("Générer")),
                    ("rapports_planifies", _("Planifiés")),
                    ("rapports_historique", _("Historique")),
                ),
            ),
        ),
        "w-maison",
    ),
    Groupe(
        "produits_stocks",
        _("Produits et stocks"),
        (
            Entree(
                "produits",
                _("Produits"),
                "boutique",
                (
                    ("catalogue", _("Produits")),
                    ("categories", _("Catégories")),
                    ("referentiels", _("Marques et familles")),
                    ("import_produits", _("Import CSV")),
                ),
            ),
            Entree("stock", _("Stock"), "stock", (("stock", _("Stock")),), "stock"),
            Entree(
                "inventaire",
                _("Inventaire et réappro"),
                "tableau",
                (("inventaire", _("Inventaire physique")), ("reappro", _("Réapprovisionnement"))),
            ),
            Entree(
                "box",
                _("Coffrets et Box"),
                "boite",
                (
                    ("box", _("Coffrets et Box")),
                    ("abonnes", _("Abonnés")),
                    ("abonnements", _("Statistiques")),
                ),
                barre=False,
            ),
            Entree("collections", _("Collections"), "image", (("collections", _("Collections")),)),
            Entree("medias", _("Médias"), "image", (("medias", _("Médias")),)),
            Entree(
                "promotions",
                _("Promotions"),
                "etiquette",
                (
                    ("promotions", _("Automatiques")),
                    ("promotions_codes", _("Codes")),
                    ("promotions_flash", _("Ventes flash")),
                    ("offres_vip", _("Offres VIP")),
                    ("performance_campagnes", _("Performance")),
                ),
                "promotions",
            ),
            Entree(
                "mise_en_avant",
                _("Mise en avant"),
                "campagne",
                (("campagnes", _("Campagnes d’accueil")), ("bannieres", _("Bannières"))),
            ),
            Entree(
                "contenus",
                _("Contenus"),
                "image",
                (
                    ("contenus", _("Articles et tutoriels")),
                    ("contenus_videos", _("Vidéos")),
                    ("faq", _("FAQ")),
                    ("contenus_planification", _("Planifiés")),
                    ("contenus_publies", _("Publiés")),
                    ("contenus_stats", _("Statistiques")),
                ),
            ),
        ),
        "w-cube",
    ),
    Groupe(
        "commandes_clients",
        _("Commandes et clients"),
        (
            Entree(
                "commandes",
                _("Commandes"),
                "suivi",
                (
                    ("commandes", _("Commandes")),
                    ("checklist", _("Préparation")),
                    ("reservations", _("Réservations")),
                    ("reservations_reglages", _("Réglages réservations")),
                ),
                "commandes",
            ),
            Entree(
                "centre_appels",
                _("Centre d’appels"),
                "telephone",
                (("centre_appels", _("File d’appels")),),
                "reservations",
            ),
            Entree("livraisons", _("Livraisons"), "camion", (("livraisons", _("Livraisons")),)),
            Entree("clients", _("Clients"), "utilisateur", (("clients", _("Clients")), ("segments", _("Segments")))),
            Entree(
                "messages",
                _("Messages et tickets"),
                "info",
                (
                    ("messagerie", _("Messages")),
                    ("tickets", _("Tickets")),
                    ("satisfaction", _("Satisfaction")),
                ),
                "messages",
            ),
            Entree(
                "sav", _("SAV et retours"), "demitour", (("sav", _("Demandes")), ("sav_tableau", _("Tableau"))), "sav"
            ),
            Entree("avis", _("Avis"), "info", (("avis", _("Modération")),), "avis"),
            Entree(
                "privilege",
                _("PRIVILÈGE"),
                "etiquette",
                (
                    ("fidelite", _("Tableau")),
                    ("fidelite_points", _("Membres et points")),
                    ("fidelite_historique", _("Mouvements")),
                    ("fidelite_niveaux", _("Niveaux")),
                    ("fidelite_recompenses", _("Récompenses")),
                    ("fidelite_parrainage", _("Parrainage")),
                    ("fidelite_conversions", _("À examiner")),
                    ("fidelite_regles", _("Règles")),
                ),
                "parrainages",
            ),
            Entree(
                "notifications",
                _("Notifications clients"),
                "campagne",
                (("notifications_marketing", _("Notifications")),),
            ),
        ),
        "e-sac",
    ),
    Groupe(
        "finance",
        _("Finance"),
        (
            Entree(
                "finance",
                _("Paiements et rapprochement"),
                "tableau",
                (
                    ("finance", _("Tableau")),
                    ("finance_transactions", _("Transactions")),
                    ("finance_remboursements", _("Remboursements")),
                    ("finance_versements", _("Versements")),
                    ("rapprochement", _("Rapprochement")),
                    ("finance_historique", _("Historique")),
                ),
                "paiements",
            ),
            Entree(
                "encaissements",
                _("Encaissements à la livraison"),
                "tableau",
                (("encaissements", _("Encaissements")),),
                "encaissements",
            ),
            Entree(
                "commissions",
                _("Commissions (simulation)"),
                "tableau",
                (
                    ("commissions", _("Commissions")),
                    ("commissions_regles", _("Règles")),
                    ("commissions_rapprochement", _("Rapprochement")),
                    ("commissions_apres_vente", _("Après-vente")),
                ),
                "commissions",
            ),
            Entree(
                "retraits",
                _("Retraits (simulation)"),
                "tableau",
                (
                    ("retraits", _("Retraits")),
                    ("retraits_incidents", _("Incidents")),
                    ("retraits_parametres", _("Paramètres")),
                ),
                "retraits",
            ),
            Entree(
                "cartes",
                _("Cartes cadeaux"),
                "etiquette",
                (
                    ("cartes_cadeaux", _("Cartes")),
                    ("cartes_cadeaux_utilisations", _("Utilisations")),
                    ("cartes_cadeaux_creer", _("Offrir une carte")),
                ),
            ),
        ),
        "e-portefeuille",
    ),
    Groupe(
        "affilies",
        _("Affiliés"),
        (
            Entree(
                "affilies",
                _("Affiliés"),
                "utilisateur",
                (
                    ("affilies", _("Candidatures")),
                    ("affilies_liste", _("Affiliés")),
                    ("affilies_liens", _("Liens")),
                    ("affilies_attributions", _("Attributions")),
                    ("affilies_anomalies", _("Anomalies")),
                    ("affilies_journal", _("Journal")),
                    ("affilies_reglages", _("Réglages")),
                    ("commissions_corrections", _("Corrections")),
                ),
                "affilies",
            ),
        ),
        "e-groupe",
    ),
    Groupe(
        "equipe",
        _("Équipe"),
        (Entree("securite", _("Équipe et sécurité"), "cadenas", (("securite", _("Équipe et sécurité")),)),),
        "i-bouclier",
    ),
    Groupe(
        "parametres",
        _("Paramètres"),
        (
            Entree(
                "reglages",
                _("Réglages"),
                "reglages",
                (
                    ("reglages", _("Général")),
                    ("parametres_logistique", _("Logistique")),
                    ("parametres_notifications", _("Notifications")),
                ),
            ),
            Entree(
                "supervision",
                _("Supervision"),
                "bouclier",
                (
                    ("supervision", _("État des services")),
                    ("supervision_taches", _("Tâches")),
                    ("supervision_sortants", _("Messages sortants")),
                    ("supervision_sauvegardes", _("Sauvegardes")),
                    ("supervision_incidents", _("Incidents")),
                ),
            ),
        ),
        "i-reglages",
    ),
)

# Sections hors barre latérale : profil (menu de l'utilisateur, en-tête).
HORS_MENU = {"profil"}
ENTREE_DE = {cle: e for g in MENU for e in g.entrees for cle, _l in e.onglets}


def _autorise(user, cle):
    return user.has_perm(PAR_CLE[cle].permission)


def onglets_autorises(user, entree):
    return [
        {"cle": cle, "titre": titre, "url": PAR_CLE[cle].url} for cle, titre in entree.onglets if _autorise(user, cle)
    ]


def a_traiter(user):
    """Actions en attente, chacune selon son droit. Retourne {clé: {nombre, texte, url, niveau}} (nombre > 0)."""
    from django.utils.translation import ngettext as _n

    res = {}

    def ajouter(cle, nombre, texte, url, niveau="attente"):
        if nombre:
            res[cle] = {"nombre": nombre, "texte": texte, "url": url, "niveau": niveau}

    if user.has_perm("accounts.voir_commandes"):
        from orders.models import Commande, DemandeSAV, StatutLogistique, StatutPaiement, StatutSAV

        n = Commande.objects.filter(
            statut_paiement=StatutPaiement.PAYE,
            annulee_le__isnull=True,
            statut_logistique__in=[StatutLogistique.A_PREPARER, StatutLogistique.EN_PREPARATION],
        ).count()
        ajouter(
            "commandes",
            n,
            _n("%(n)d commande à préparer", "%(n)d commandes à préparer", n) % {"n": n},
            reverse("workshop:commandes") + "?file=apreparer",
        )
        n = DemandeSAV.objects.exclude(statut__in=[StatutSAV.CLOTUREE, StatutSAV.REFUSEE]).count()
        ajouter(
            "sav",
            n,
            _n("%(n)d demande SAV ouverte", "%(n)d demandes SAV ouvertes", n) % {"n": n},
            reverse("workshop:sav_tableau"),
        )
    if user.has_perm("demandes_resa.traiter_demandes"):
        from reservations.models import DemandeReservation, Etat

        n = DemandeReservation.objects.filter(etat=Etat.RECUE).count()
        ajouter(
            "reservations",
            n,
            _n("%(n)d demande de réservation à rappeler", "%(n)d demandes de réservation à rappeler", n) % {"n": n},
            reverse("workshop:reservations") + "?etat=recue",
        )
        from reservations import services as rs

        n = rs.alertes_ouvertes().count() + rs.affectations_a_reexaminer().count()
        ajouter(
            "reservations_alertes",
            n,
            _n("%(n)d alerte de réservation à traiter", "%(n)d alertes de réservation à traiter", n) % {"n": n},
            reverse("workshop:reservations_alertes"),
            "erreur",
        )
        from django.utils import timezone

        maintenant = timezone.now()
        n = DemandeReservation.objects.filter(
            etat__in=[Etat.RECUE, Etat.RAPPELEE], prochain_rappel_le__lte=maintenant
        ).count()
        ajouter(
            "rappels_dus",
            n,
            _n("%(n)d rappel programmé à faire", "%(n)d rappels programmés à faire", n) % {"n": n},
            reverse("workshop:centre_appels"),
        )
    if user.has_perm("accounts.livrer_commandes"):
        from livraisons.models import Livraison, StatutLivraison

        n = Livraison.objects.filter(statut__in=[StatutLivraison.ECHEC, StatutLivraison.RETOUR]).count()
        ajouter(
            "livraisons",
            n,
            _n("%(n)d livraison en échec ou en retour", "%(n)d livraisons en échec ou en retour", n) % {"n": n},
            reverse("workshop:livraisons") + "?filtre=echecs",
            "erreur",
        )
    if user.has_perm("accounts.gerer_encaissements"):
        from livraisons.models import CorrectionEncaissement, Encaissement, ResolutionEcart, StatutEncaissement

        n = (
            Encaissement.objects.filter(statut__in=[StatutEncaissement.DECLARE, StatutEncaissement.ECART]).count()
            + CorrectionEncaissement.objects.filter(statut="demandee").count()
            + ResolutionEcart.objects.filter(statut="demandee").count()
        )
        ajouter(
            "encaissements",
            n,
            _n(
                "%(n)d encaissement à la livraison à vérifier (simulation)",
                "%(n)d encaissements à la livraison à vérifier (simulation)",
                n,
            )
            % {"n": n},
            reverse("workshop:encaissements"),
            "erreur",
        )
    if user.has_perm("commissions.voir_commissions"):
        from commissions.models import CorrectionAttribution, DossierRemboursementSimule, ParametresCommission

        n = CorrectionAttribution.objects.filter(statut="demandee").count()
        n += DossierRemboursementSimule.objects.filter(statut="demandee").count()
        n += 1 if ParametresCommission.courants().bloque_par_rapprochement else 0
        ajouter(
            "commissions",
            n,
            _n(
                "%(n)d décision de commission simulée en attente",
                "%(n)d décisions de commission simulées en attente",
                n,
            )
            % {"n": n},
            reverse("workshop:commissions_corrections"),
        )
    if user.has_perm("accounts.rapprocher_paiements"):
        from orders.models import Commande, StatutPaiement

        n = Commande.objects.filter(statut_paiement=StatutPaiement.A_VERIFIER, annulee_le__isnull=True).count()
        ajouter(
            "paiements",
            n,
            _n("%(n)d paiement à vérifier", "%(n)d paiements à vérifier", n) % {"n": n},
            reverse("workshop:commandes") + "?file=averifier",
            "erreur",
        )
    if user.has_perm("accounts.gerer_messagerie"):
        from messaging.models import Conversation, StatutConversation

        n = Conversation.objects.filter(statut=StatutConversation.OUVERTE).count()
        ajouter(
            "messages",
            n,
            _n("%(n)d conversation ouverte", "%(n)d conversations ouvertes", n) % {"n": n},
            reverse("workshop:messagerie") + "?statut=ouverte",
        )
    if user.has_perm("accounts.gerer_catalogue"):
        from reviews.models import Avis, StatutAvis

        n = Avis.objects.filter(statut=StatutAvis.EN_ATTENTE).count()
        ajouter("avis", n, _n("%(n)d avis à modérer", "%(n)d avis à modérer", n) % {"n": n}, reverse("workshop:avis"))
    if user.has_perm("accounts.valider_promotions"):
        from promotions.models import Promotion, StatutPromotion

        n = Promotion.objects.filter(statut=StatutPromotion.A_VALIDER).count()
        ajouter(
            "promotions",
            n,
            _n("%(n)d promotion à valider", "%(n)d promotions à valider", n) % {"n": n},
            reverse("workshop:promotions"),
        )
    if user.has_perm("accounts.gerer_fidelite"):
        from loyalty.models import Parrainage, StatutParrainage

        n = Parrainage.objects.filter(statut=StatutParrainage.SUSPECT).count()
        ajouter(
            "parrainages",
            n,
            _n("%(n)d parrainage à examiner", "%(n)d parrainages à examiner", n) % {"n": n},
            reverse("workshop:fidelite_conversions"),
        )
    if user.has_perm("accounts.voir_stock"):
        from django.db.models import F

        from catalog.models import Statut, Variante

        n = Variante.objects.filter(
            actif=True,
            produit__statut=Statut.PUBLIE,
            produit__nature="simple",
            stock_physique__lte=F("stock_reserve") + F("seuil_alerte"),
        ).count()
        ajouter(
            "stock",
            n,
            _n("%(n)d SKU en rupture ou stock bas", "%(n)d SKU en rupture ou stock bas", n) % {"n": n},
            reverse("workshop:stock") + "?filtre=bas",
        )
    if user.has_perm("affiliation.voir_affiliation"):  # LOT 04 : agrégats seulement
        from affiliation.models import Affilie, AnomalieAffiliation, StatutAffilie

        n = Affilie.objects.filter(statut=StatutAffilie.EN_ATTENTE).count()
        ajouter(
            "affilies",
            n,
            _n("%(n)d candidature d'affilié à examiner", "%(n)d candidatures d'affilié à examiner", n) % {"n": n},
            reverse("workshop:affilies"),
        )
        n = AnomalieAffiliation.objects.filter(traitee_le__isnull=True).count()
        ajouter(
            "affilies_anomalies",
            n,
            _n("%(n)d anomalie d'affiliation à revoir", "%(n)d anomalies d'affiliation à revoir", n) % {"n": n},
            reverse("workshop:affilies_anomalies"),
        )
    return res


def menu_pour(user, actif, compteurs=None):
    """Groupes et entrées visibles, entrée courante et ses onglets."""
    compteurs = compteurs or {}
    groupes, courante = [], None
    for g in MENU:
        entrees = []
        for e in g.entrees:
            onglets = onglets_autorises(user, e)
            if not onglets:
                continue
            item = {
                "cle": e.cle,
                "titre": e.titre,
                "icone": e.icone,
                "url": onglets[0]["url"],
                "description": PAR_CLE[onglets[0]["cle"]].description,
                "onglets": onglets,
                "actif": actif in {o["cle"] for o in onglets},
                "compteur": compteurs.get(e.compteur, {}).get("nombre", 0) if e.compteur else 0,
                "barre": e.barre and len(onglets) > 1,
            }
            if item["actif"]:
                courante = item
            entrees.append(item)
        if entrees:
            groupes.append(
                {
                    "cle": g.cle,
                    "titre": g.titre,
                    "symbole": g.symbole,
                    "entrees": entrees,
                    "courant": any(x["actif"] for x in entrees) or (g.cle == "accueil" and actif in (None, ACCUEIL)),
                    "compteur": sum(x["compteur"] for x in entrees),
                }
            )
    if groupes and groupes[0]["cle"] != "accueil":  # le tableau de bord reste joignable sans droit d'analyse
        g = MENU[0]
        vide = {"cle": g.cle, "titre": g.titre, "symbole": g.symbole, "entrees": [], "compteur": 0}
        groupes.insert(0, vide | {"courant": actif in (None, ACCUEIL)})
    # Peu d'entrées (Logistique, Catalogue) : tout reste ouvert. Sinon les rubriques sont repliées, comme sur les
    # maquettes W02 à W08 (E02-I) : la rubrique courante est signalée et ses sections restent en onglets dans la page.
    total = sum(len(g["entrees"]) for g in groupes)
    for g in groupes:
        g["ouvert"] = total <= 12
    return groupes, courante
