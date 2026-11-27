"""Initialise docs/v7/inventaire-344.csv (état réel au 27 nov. 2026, commit 5893d91).

Usage (une seule fois ; ensuite le CSV est le registre vivant, voir scripts/v7/registre.py) :
    python3 scripts/v7/initialiser_registre.py

Statuts globaux : complet testé · partiel · absent · bloqué · non testé · non applicable proposé.
Une exclusion (non applicable proposé) n'est jamais comptée comme livrée sans validation explicite.
"""

import csv
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
V6 = {r["id"]: r for r in csv.DictReader(open(RACINE / "docs/interface-audit/inventaire.csv", encoding="utf-8"))}
CT, PA, AB, BL, NT, NA = "complet testé", "partiel", "absent", "bloqué", "non testé", "non applicable proposé"
LIGNES = {}


def libelles():
    texte = (RACINE / "docs/v7/referentiel-344-intitules.txt").read_text(encoding="utf-8")
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^([BWMT]\d{3}) — (.+)$", texte, re.M)}


def r(ident, typ, route, role, v6, glob, dep="", lot="", note="", decision=None):
    LIGNES[ident] = dict(
        typ=typ, route=route, role=role, v6=v6, glob=glob, dep=dep, lot=lot, note=note, decision=decision
    )


P, E, C = "page", "état", "composant"
PUB, CLI, DIR, CAT, LOG, EQ = (
    "public",
    "client (futur)",
    "Direction",
    "Catalogue et Communication",
    "Logistique",
    "équipe",
)
D = {  # domaines de décision (fiche 01-FICHE-DECISIONS.md)
    1: "D01",
    2: "D02",
    3: "D03",
    4: "D04",
    5: "D05",
    6: "D06",
    7: "D07",
    8: "D08",
    9: "D09",
    10: "D10",
    11: "D11",
    12: "D12",
    13: "D13",
    14: "D14",
    15: "D15",
    16: "D16",
    17: "D17",
    18: "D18",
    19: "D19",
}
IND = ""  # indépendant : aucune règle métier nouvelle

# ============================== BEAUTY (122) ==============================
r("B001", E, "écran de lancement Android", PUB, "M-001", NT, IND, "L8", "expo-splash-screen ; non vérifié sur appareil")
for i in ("B002", "B003", "B004"):
    r(i, P, "(proposée) onboarding mobile", PUB, "B-037", AB, D[18], "L8")
r("B005", P, "/", PUB, "B-001 B-002 B-003 B-027", CT, IND, "L1")
r("B006", P, "/ (390 px) et onglet Accueil", PUB, "B-001 M-002", CT, IND, "L1")
r("B007", P, "(proposée) /compte/connexion/", CLI, "B-033", AB, D[1], "L2")
r("B008", P, "(proposée) /compte/inscription/", CLI, "B-033", AB, D[1], "L2")
r("B009", P, "(proposée) /compte/mot-de-passe-oublie/", CLI, "B-033", AB, D[1], "L2")
r("B010", P, "(proposée) /compte/verification/", CLI, "B-033", AB, D[1], "L2", "OTP : canal (SMS/e-mail) à décider")
r("B011", P, "(proposée) /compte/reinitialisation/", CLI, "B-033", AB, D[1], "L2")
r("B012", E, "(proposée) /compte/bienvenue/", CLI, "B-033", AB, D[1], "L2")
r("B013", E, "(proposée) redirection session expirée", CLI, "B-033", AB, D[1], "L2")
r("B014", P, "/boutique/", PUB, "B-004", CT, IND, "L2")
r(
    "B015",
    P,
    "/boutique/?cat=<slug> et tuiles « Nos univers »",
    PUB,
    "B-004 B-006",
    CT,
    IND,
    "L2",
    "pas de page index dédiée",
)
r("B016", P, "/ (collection mise en avant)", PUB, "B-002 B-006", PA, IND, "L2", "pas d'index public des collections")
r("B017", P, "/collection/<slug>/", PUB, "B-006", CT, IND, "L2")
r("B018", P, "(proposée) /boutique/?tri=nouveautes", PUB, "B-004", AB, IND, "L2", "Produit.cree_le/publie_le existent")
r(
    "B019",
    P,
    "(proposée) /boutique/?tri=ventes",
    PUB,
    "B-004",
    AB,
    D[16],
    "L2",
    "règle de calcul (période, paiements confirmés)",
)
r("B020", C, "champ de recherche (en-tête, menu, boutique)", PUB, "B-004 B-027", CT, IND, "L2")
r("B021", P, "/boutique/?q=", PUB, "B-004", CT, IND, "L2")
r(
    "B022",
    P,
    "/boutique/ (disponibilité, tri prix)",
    PUB,
    "B-007",
    PA,
    D[16],
    "L2",
    "filtres prix/marque/famille absents",
)
r("B023", E, "/boutique/?q= (aucun résultat)", PUB, "B-005", CT, IND, "L2")
r("B024", P, "/produit/<slug>/", PUB, "B-008 B-009", CT, IND, "L2")
r("B025", C, "galerie de la fiche produit", PUB, "B-008", PA, IND, "L1", "vignettes non interactives, pas de zoom")
r("B026", C, "options de variantes", PUB, "B-008 B-009", CT, IND, "L2")
r("B027", P, "(proposée) section avis de la fiche", PUB, "B-011", AB, D[3], "L2")
r("B028", P, "(proposée) formulaire d'avis", CLI, "B-011", AB, D[3], "L2")
r(
    "B029",
    C,
    "(partiel) « Complétez votre rituel » : même catégorie, non personnalisé",
    PUB,
    "B-010",
    PA,
    D[4],
    "L2",
    "personnalisation = comptes + règles",
)
r("B030", P, "(proposée) assistant IA", PUB, "B-011", BL, D[4], "L2", "service d'IA externe non défini")
r("B031", P, "(proposée) /compte/favoris/", CLI, "B-033", AB, D[4], "L2")
r("B032", E, "(proposée) favoris vides", CLI, "B-033", AB, D[4], "L2")
r("B033", P, "(proposée) /coffrets/", PUB, "B-035", AB, D[5], "L3")
r("B034", P, "(proposée) /coffrets/<slug>/", PUB, "B-035", AB, D[5], "L3")
r("B035", P, "(proposée) /box/", PUB, "B-035", AB, D[5], "L3")
r("B036", P, "(proposée) /box/<slug>/", PUB, "B-035", AB, D[5], "L3")
r("B037", P, "(proposée) /box/configurer/", PUB, "B-035", AB, D[5], "L3")
r("B038", P, "(proposée) étape sélection produits", PUB, "B-035", AB, D[5], "L3")
r("B039", P, "(proposée) personnalisation cadeau", PUB, "B-035", AB, D[5], "L3")
r(
    "B040",
    P,
    "(proposée) formule d'abonnement",
    PUB,
    "B-035",
    AB,
    D[5],
    "L3",
    "renouvellement manuel tant que prélèvement non confirmé",
)
r("B041", P, "(proposée) récapitulatif d'abonnement", PUB, "B-035", AB, D[5], "L3")
r("B042", E, "(proposée) confirmation d'abonnement", PUB, "B-035", AB, D[5], "L3")
r("B043", P, "(proposée) /compte/abonnements/", CLI, "B-035", AB, D[5], "L3")
r("B044", P, "(proposée) modification / suspension", CLI, "B-035", AB, D[5], "L3")
r("B045", P, "(proposée) résiliation", CLI, "B-035", AB, D[5], "L3")
r("B046", P, "/panier/", PUB, "B-012 B-014", CT, IND, "L3")
r("B047", E, "/panier/ (vide)", PUB, "B-013", CT, IND, "L3")
r("B048", C, "(proposée) champ code promotionnel du panier", PUB, "B-036", AB, D[6], "L3")
r("B049", P, "/commande/ (achat sans compte)", PUB, "B-015", CT, IND, "L3")
r("B050", C, "/commande/ bloc 1 : coordonnées", PUB, "B-015 B-016", CT, IND, "L3")
r("B051", C, "/commande/ ville, quartier, repère", PUB, "B-015 B-016", CT, IND, "L3")
r("B052", P, "(proposée) ajout d'adresse au carnet", CLI, "B-033", AB, D[1], "L2")
r(
    "B053",
    C,
    "/commande/ zone et frais (livraison à domicile)",
    PUB,
    "B-015",
    PA,
    D[15],
    "L3",
    "pas de retrait en boutique ni autre mode",
)
r("B054", C, "récapitulatif collant de commande", PUB, "B-015", CT, IND, "L3")
r("B055", C, "/commande/ choix de l'opérateur", PUB, "B-015", CT, IND, "L3", "seulement MTN et Orange")
r(
    "B056",
    P,
    "redirection vers la page hébergée du prestataire",
    PUB,
    "B-015 B-017",
    CT,
    IND,
    "L3",
    "aucun PIN collecté ; simulateur testé, Notch Pay en test sur la recette",
)
r("B057", C, "carte MTN MoMo", PUB, "B-015", CT, IND, "L3")
r("B058", C, "carte Orange Money", PUB, "B-015", CT, IND, "L3")
r("B059", E, "/commande/retour/ (relecture serveur)", PUB, "B-018", CT, IND, "L3")
r("B060", E, "/suivi/<jeton>/ paiement confirmé", PUB, "B-018 B-021", CT, IND, "L3")
r("B061", E, "/suivi/<jeton>/ paiement refusé", PUB, "B-022", CT, IND, "L3")
r("B062", E, "/suivi/<jeton>/ paiement en attente / à vérifier", PUB, "B-020 B-023", CT, IND, "L3")
r(
    "B063",
    E,
    "paiement annulé (tentative « annulée »)",
    PUB,
    "B-022",
    PA,
    IND,
    "L3",
    "état modélisé ; libellé client dédié à vérifier",
)
r("B064", P, "/suivi/<jeton>/ confirmation de commande", PUB, "B-021", CT, IND, "L3")
r("B065", P, "reçu : e-mail transactionnel (outbox)", PUB, "B-021", PA, IND, "L3", "pas de page ni PDF de reçu")
r("B066", P, "(proposée) /compte/commandes/", CLI, "B-033", AB, D[1], "L2")
r("B067", P, "/suivi/<jeton>/ (détail)", PUB, "B-020 B-021", CT, IND, "L3", "version invité")
r("B068", P, "/suivi/<jeton>/", PUB, "B-020 B-021", CT, IND, "L3")
r("B069", P, "/suivi/ (retrouver une commande)", PUB, "B-019", CT, IND, "L3")
r("B070", P, "(proposée) /compte/historique/", CLI, "B-033", AB, D[1], "L2")
r("B071", P, "(proposée) facture / justificatif", PUB, "B-021", AB, D[17], "L3", "mentions fiscales à valider")
r("B072", P, "(proposée) annulation par le client", PUB, "B-021", AB, D[17], "L3")
r(
    "B073",
    P,
    "/suivi/<jeton>/sav/ (type « retour »)",
    PUB,
    "B-024",
    PA,
    D[17],
    "L5",
    "demande possible, parcours retour guidé absent",
)
r("B074", P, "(proposée) échange", PUB, "B-024", AB, D[17], "L5")
r(
    "B075",
    P,
    "(proposée) demande de remboursement",
    PUB,
    "B-024",
    PA,
    D[17],
    "L5",
    "via type SAV ; traitement WORKSHOP existant",
)
r(
    "B076",
    P,
    "(proposée) suivi du statut SAV côté client",
    PUB,
    "B-024",
    PA,
    D[17],
    "L5",
    "accusé à l'envoi ; statut non relisible par le client",
)
r("B077", E, "/suivi/<jeton>/sav/ confirmation", PUB, "B-024", CT, IND, "L5")
for i in ("B078", "B079", "B080", "B081", "B082", "B083", "B084", "B085"):
    r(i, P, "(proposée) /compte/…", CLI, "B-033", AB, D[1], "L2")
r("B086", P, "(proposée) suppression de compte", CLI, "B-033", AB, D[1], "L2", "RGPD : effacement / anonymisation")
r("B087", E, "(proposée) confirmation de déconnexion", CLI, "B-033", AB, D[1], "L2")
for i in ("B088", "B089", "B090", "B091", "B092", "B093"):
    r(i, P, "(proposée) /compte/fidelite/…", CLI, "B-034", AB, D[7], "L4")
r("B094", P, "(proposée) /promotions/", PUB, "B-036", AB, D[6], "L4")
r("B095", P, "(proposée) /promotions/<slug>/", PUB, "B-036", AB, D[6], "L4")
r("B096", P, "(proposée) /compte/parrainage/", CLI, "B-034", AB, D[8], "L4")
r("B097", P, "(proposée) historique des parrainages", CLI, "B-034", AB, D[8], "L4")
r("B098", P, "(proposée) /cartes-cadeaux/", PUB, "B-034", AB, D[9], "L4")
r("B099", P, "(proposée) personnalisation de carte cadeau", PUB, "B-034", AB, D[9], "L4")
r("B100", P, "(proposée) /compte/cartes-cadeaux/", CLI, "B-034", AB, D[9], "L4")
r("B101", P, "(proposée) /compte/notifications/", CLI, "B-037", AB, D[10], "L5")
r("B102", P, "(proposée) détail de notification", CLI, "B-037", AB, D[10], "L5")
r("B103", P, "(proposée) messagerie client", CLI, "B-026", AB, D[10], "L5")
r("B104", P, "(proposée) conversation de support", CLI, "B-026", AB, D[10], "L5")
r("B105", P, "/aide/", PUB, "B-025", CT, IND, "L5")
r("B106", P, "(proposée) FAQ", PUB, "B-026", AB, D[11], "L5", "contenu à rédiger")
r("B107", P, "(proposée) contact général", PUB, "B-026", PA, D[10], "L5", "contact seulement via le SAV d'une commande")
r("B108", P, "(proposée) /conseils/", PUB, "B-037", AB, D[11], "L5")
r("B109", P, "(proposée) /conseils/<slug>/", PUB, "B-037", AB, D[11], "L5")
r("B110", P, "(proposée) tutoriel vidéo", PUB, "B-037", AB, D[11], "L5", "droits et hébergement vidéo à décider")
r("B111", P, "(proposée) /a-propos/", PUB, "B-037", AB, D[11], "L5")
r(
    "B112",
    P,
    "/aide/ (CGV, texte provisoire)",
    PUB,
    "B-025",
    PA,
    D[19],
    "L5",
    "texte à valider juridiquement ; pas de page dédiée",
)
r("B113", P, "(proposée) CGU", PUB, "B-025", AB, D[19], "L5", "type de politique absent")
r(
    "B114",
    P,
    "(politique « confidentialité » du modèle ; lien app)",
    PUB,
    "B-025",
    PA,
    D[19],
    "L5",
    "texte à rédiger/valider",
)
r("B115", P, "/aide/ (politique de livraison)", PUB, "B-025", PA, D[19], "L5")
r("B116", P, "/aide/ (retours et remboursements)", PUB, "B-025", PA, D[19], "L5")
r(
    "B117",
    P,
    "(proposée) cookies",
    PUB,
    "B-025",
    NA,
    D[19],
    "L5",
    "cookies strictement nécessaires seulement ; avis juridique requis",
)
r("B118", P, "/application/ (Caddy)", PUB, "B-032", CT, IND, "L8")
r("B119", E, "404", PUB, "B-029", CT, IND, "L1")
r("B120", E, "500", PUB, "B-030", NT, IND, "L1", "gabarit relu, jamais provoqué en audit")
r("B121", E, "maintenance / indisponible (Caddy)", PUB, "B-031", CT, IND, "L1")
r(
    "B122",
    E,
    "(proposée) bandeau de connexion perdue",
    PUB,
    "B-028",
    AB,
    IND,
    "L1",
    "n'existe que dans design/prototype ; erratum V6",
)

# ============================== WORKSHOP (180) ==============================
r("W001", P, "/comptes/connexion/", EQ, "W-001", CT, IND, "L1")
r("W002", P, "/comptes/verification/", EQ, "W-002", CT, IND, "L1")
r("W003", P, "/comptes/enrolement/", EQ, "W-003", CT, IND, "L1")
r("W004", P, "/comptes/codes-secours/", EQ, "W-003 W-005", CT, IND, "L1")
r(
    "W005",
    P,
    "réinitialisation du MFA par la Direction (administration)",
    EQ,
    "W-004 W-038",
    PA,
    IND,
    "L1",
    "mot de passe oublié : procédure hors écran",
)
r(
    "W006",
    E,
    "retour à la connexion après expiration de session",
    EQ,
    "W-001",
    NT,
    IND,
    "L1",
    "comportement Django ; message dédié à vérifier",
)
r("W007", E, "403", EQ, "W-007", CT, IND, "L1")
r("W008", P, "/", EQ, "W-009 W-010 W-011", CT, IND, "L6")
r("W009", P, "/ (Direction)", DIR, "W-009", CT, IND, "L7")
r("W010", P, "/ (Catalogue et Communication)", CAT, "W-010", CT, IND, "L7")
r("W011", P, "/ (Logistique)", LOG, "W-011", CT, IND, "L7")
r(
    "W012",
    C,
    "tuiles d'alerte du tableau de bord (ruptures, à préparer)",
    EQ,
    "W-009 W-011",
    PA,
    IND,
    "L7",
    "paiements à vérifier, SAV ouverts, stock bas absents",
)
r(
    "W013",
    C,
    "(proposée) activités récentes du tableau de bord",
    EQ,
    "W-009",
    AB,
    IND,
    "L7",
    "AuditEvent existe ; lecture filtrée par rôle",
)
r("W014", P, "/catalogue/", EQ, "W-013", CT, IND, "L6")
r("W015", P, "/catalogue/nouveau/", EQ, "W-014", CT, IND, "L6")
r("W016", P, "/catalogue/<id>/", EQ, "W-015", CT, IND, "L6")
r("W017", P, "/catalogue/<id>/ (détail et journal)", EQ, "W-015", CT, IND, "L6")
r("W018", P, "/catalogue/<id>/ (variantes, prix, publication)", EQ, "W-015 W-016", CT, IND, "L6")
r(
    "W019",
    P,
    "administration → catégories",
    DIR,
    "W-017",
    PA,
    IND,
    "L6",
    "écran Catalogue dédié absent (décision de structure)",
)
r("W020", P, "(proposée) marques", EQ, "W-017", AB, D[16], "L6", "modèle absent")
r("W021", P, "/catalogue/?statut=brouillon", EQ, "W-013", CT, IND, "L6")
r("W022", P, "/catalogue/?statut=publie", EQ, "W-013", CT, IND, "L6")
r("W023", P, "/catalogue/?statut=archive", EQ, "W-013", CT, IND, "L6")
r("W024", C, "liste de contrôle de publication", EQ, "W-015", CT, IND, "L6")
r(
    "W025",
    P,
    "(proposée) import produits par fichier",
    EQ,
    "W-013",
    PA,
    D[15],
    "L6",
    "commande de gestion nevarys_catalogue_initial ; pas d'écran",
)
r("W026", P, "(proposée) export CSV du catalogue", EQ, "W-013", AB, IND, "L6", "lecture seule")
r("W027", P, "/collections/", EQ, "W-018", CT, IND, "L6")
r("W028", P, "/collections/nouvelle/", EQ, "W-019", CT, IND, "L6")
r("W029", P, "/collections/<id>/", EQ, "W-020", CT, IND, "L6")
r("W030", P, "/medias/", EQ, "W-021", CT, IND, "L6")
r("W031", C, "dépôt de médias", EQ, "W-021", CT, IND, "L6")
r("W032", P, "/medias/<uuid>/", EQ, "W-022", CT, IND, "L6")
r("W033", C, "droits, source et alternative", EQ, "W-022", CT, IND, "L6")
r("W034", C, "publier / retirer un média", EQ, "W-022", CT, IND, "L6")
r("W035", P, "/stock/", LOG, "W-028", CT, IND, "L6")
r("W036", P, "/stock/<sku>/", LOG, "W-029", CT, IND, "L6")
r("W037", C, "mouvements d'une variante", LOG, "W-029", CT, IND, "L6", "pas de journal global")
r("W038", C, "ajustement motivé", LOG, "W-029", CT, IND, "L6")
r("W039", C, "réception d'un lot fournisseur", LOG, "W-029", CT, IND, "L6")
r(
    "W040",
    C,
    "lots fournisseurs d'une variante",
    LOG,
    "W-029",
    PA,
    IND,
    "L6",
    "liste par variante ; vue globale absente",
)
r("W041", P, "(proposée) réservations actives", LOG, "W-028", AB, IND, "L6", "Reservation existe ; lecture seule")
r(
    "W042",
    P,
    "(proposée) alertes stock faible",
    LOG,
    "W-028",
    PA,
    IND,
    "L6",
    "seuil_alerte existe ; filtre dédié absent",
)
r("W043", P, "/stock/ (ruptures)", LOG, "W-028", PA, IND, "L6")
r("W044", P, "(proposée) inventaire physique", LOG, "W-028", AB, D[15], "L6", "règles de comptage à valider")
r("W045", P, "(proposée) historique global des ajustements", LOG, "W-029", AB, IND, "L6")
r("W046", P, "(proposée) réapprovisionnement", LOG, "W-028", AB, D[15], "L6")
r("W047", P, "/commandes/", LOG, "W-030", CT, IND, "L6")
r("W048", P, "/commandes/<ref>/", LOG, "W-031", CT, IND, "L6")
r("W049", P, "/commandes/?file=apreparer", LOG, "W-030", CT, IND, "L6")
r("W050", P, "(proposée) file « en préparation »", LOG, "W-030", PA, IND, "L6", "fusionnée avec « à préparer »")
r("W051", C, "(proposée) checklist de préparation", LOG, "W-031", AB, D[15], "L6")
r("W052", C, "expédition (transporteur, suivi)", LOG, "W-031", CT, IND, "L6")
r("W053", P, "/commandes/?file=expediees", LOG, "W-030", PA, IND, "L6", "pas de suivi de livraison détaillé")
r("W054", P, "(proposée) file « livrées »", LOG, "W-030", PA, IND, "L6", "regroupée avec les expédiées")
r(
    "W055",
    P,
    "(proposée) file « annulées »",
    LOG,
    "W-030",
    PA,
    D[17],
    "L6",
    "file « non payées » ; annulation client absente",
)
r("W056", P, "(commandes « préparation bloquée »)", LOG, "W-031", PA, IND, "L6", "statut géré ; file dédiée absente")
r("W057", P, "/commandes/?file=averifier", LOG, "W-030", CT, IND, "L6")
r("W058", C, "chronologie de la commande", LOG, "W-031", CT, IND, "L6")
r("W059", P, "/reglages/ (zones) + administration", DIR, "W-037", CT, IND, "L6")
r("W060", C, "frais par zone", DIR, "W-037", CT, IND, "L6")
for i in ("W061", "W062", "W063", "W064", "W065", "W066", "W067", "W068"):
    r(i, P, "(proposée) /clients/…", DIR, "W-039", AB, D[2], "L5")
r("W069", P, "(proposée) offres VIP", CAT, "W-027", AB, D[7], "L4")
r("W070", P, "/campagnes/nouvelle/", CAT, "W-024", CT, IND, "L5")
r("W071", P, "/campagnes/<id>/", CAT, "W-025", CT, IND, "L5")
r("W072", C, "frise de planification des campagnes", CAT, "W-023 W-025", CT, IND, "L5")
r("W073", P, "/campagnes/<id>/apercu/", CAT, "W-026", CT, IND, "L5")
for i in ("W074", "W075", "W076", "W077"):
    r(i, P, "(proposée) /promotions/…", CAT, "W-027", AB, D[6], "L4")
r("W078", P, "(proposée) bannières", CAT, "W-023", AB, D[6], "L4", "l'ouverture d'accueil existe via les campagnes")
r("W079", P, "(proposée) notifications marketing", CAT, "W-027", AB, D[10], "L5")
r(
    "W080",
    P,
    "(proposée) performance des campagnes",
    CAT,
    "W-025",
    AB,
    D[12],
    "L7",
    "UTM générés ; aucune mesure collectée",
)
for i in ("W081", "W082", "W083", "W084", "W085", "W086"):
    r(i, P, "(proposée) /fidelite/…", DIR, "W-039", AB, D[7], "L4")
r("W087", P, "(proposée) parrainage", DIR, "W-039", AB, D[8], "L4")
r("W088", P, "(proposée) conversions de parrainage", DIR, "W-039", AB, D[8], "L4")
r("W089", P, "(proposée) cartes cadeaux", DIR, "W-039", AB, D[9], "L4")
r("W090", P, "(proposée) créer une carte cadeau", DIR, "W-039", AB, D[9], "L4")
r("W091", P, "(proposée) utilisations de cartes cadeaux", DIR, "W-039", AB, D[9], "L4")
for i in ("W092", "W093", "W094", "W095", "W096", "W097", "W098", "W099", "W100", "W101", "W102", "W103"):
    r(i, P, "(proposée) /box/…", DIR, "W-039", AB, D[5], "L3")
r("W104", P, "/rapprochement/ (totaux)", DIR, "W-033", PA, IND, "L6", "pas de tableau de bord financier dédié")
r(
    "W105",
    P,
    "/reglages/ (mode du prestataire, en lecture)",
    DIR,
    "W-034 W-037",
    PA,
    D[13],
    "L7",
    "écran des passerelles absent",
)
r(
    "W106",
    P,
    "/rapprochement/ (paiements vérifiés)",
    DIR,
    "W-033",
    PA,
    IND,
    "L6",
    "pas de liste de toutes les tentatives",
)
r("W107", C, "/commandes/<ref>/ (panneau paiement)", LOG, "W-031", PA, IND, "L6", "pas de page de transaction dédiée")
r("W108", P, "/commandes/?file=attente", LOG, "W-030", CT, IND, "L6")
r("W109", P, "/commandes/?file=nonpayees", LOG, "W-030", CT, IND, "L6")
r("W110", P, "/commandes/?file=averifier (anomalies)", DIR, "W-030 W-031", CT, IND, "L6")
r("W111", P, "/rapprochement/", DIR, "W-033", CT, IND, "L6")
r("W112", C, "import de relevé de versement", DIR, "W-033", CT, IND, "L6", "format réel du relevé à confirmer")
r("W113", P, "(proposée) détail d'un versement", DIR, "W-033", AB, IND, "L6", "modèle Versement existe")
r("W114", P, "(proposée) liste des remboursements", DIR, "W-031", PA, IND, "L6", "visibles par commande seulement")
r(
    "W115",
    C,
    "remboursement manuel tracé",
    DIR,
    "W-031",
    CT,
    IND,
    "L6",
    "remboursement par API désactivé tant que non validé",
)
r("W116", P, "/rapprochement/ (export CSV)", DIR, "W-033", PA, IND, "L6")
r("W117", P, "(proposée) tableau de bord SAV", LOG, "W-035", AB, IND, "L5")
r("W118", P, "/sav/", LOG, "W-035", CT, IND, "L5")
r("W119", P, "/sav/<numero>/", LOG, "W-036", CT, IND, "L5")
r("W120", P, "(proposée) tickets", LOG, "W-035", AB, D[10], "L5", "implémentation commune possible avec W118")
r("W121", P, "(proposée) détail ticket", LOG, "W-036", AB, D[10], "L5")
r("W122", P, "(proposée) messagerie client", LOG, "W-036", AB, D[10], "L5")
r("W123", P, "(proposée) conversation client", LOG, "W-036", AB, D[10], "L5")
r("W124", P, "/sav/?type=retour", LOG, "W-035", PA, D[17], "L5", "pas de filtre par type")
r("W125", C, "inspection de retour", LOG, "W-036", CT, IND, "L5")
r("W126", P, "(proposée) échanges", LOG, "W-035", AB, D[17], "L5")
r("W127", P, "(proposée) réclamations", LOG, "W-035", PA, D[17], "L5", "type SAV « livraison / produit »")
r("W128", P, "(proposée) base de connaissances FAQ", EQ, "—", AB, D[11], "L5")
r("W129", P, "(proposée) satisfaction client", LOG, "—", AB, D[10], "L5")
for i in ("W130", "W131", "W132", "W133", "W134", "W135", "W136"):
    r(i, P, "(proposée) /contenus/…", CAT, "—", AB, D[11], "L5")
for i in ("W137", "W138", "W139", "W140", "W141", "W142", "W143", "W144", "W145", "W146"):
    r(i, P, "(proposée) /analytics/…", DIR, "W-012", AB, D[12], "L7")
for i in ("W147", "W148", "W149", "W150"):
    r(i, P, "(proposée) /rapports/…", DIR, "W-012", AB, D[12], "L7")
r("W151", P, "administration → comptes", DIR, "W-038", CT, IND, "L7")
r("W152", P, "administration → ajouter un compte", DIR, "W-038", CT, IND, "L7")
r("W153", P, "administration → modifier un compte", DIR, "W-038", CT, IND, "L7")
r("W154", P, "administration → groupes (rôles)", DIR, "W-038", CT, IND, "L7")
r(
    "W155",
    P,
    "administration → permissions",
    DIR,
    "W-038",
    PA,
    IND,
    "L7",
    "rôles figés dans accounts/roles.py ; lecture",
)
r("W156", C, "réinitialisation du MFA (action d'administration)", DIR, "W-038", CT, IND, "L7")
r("W157", P, "administration → journal d'audit", DIR, "W-038", CT, IND, "L7")
r("W158", P, "administration → détail d'un événement", DIR, "W-038", CT, IND, "L7")
r("W159", P, "/admin/", DIR, "W-038", CT, IND, "L7")
r("W160", P, "/comptes/mfa/ + /reglages/ (état du MFA)", EQ, "W-005 W-037", PA, IND, "L7", "pas de paramétrage")
r("W161", P, "(proposée) informations de l'entreprise", DIR, "W-037", AB, D[13], "L7")
r("W162", P, "(proposée) branding", DIR, "W-037", AB, D[13], "L7")
r("W163", P, "/reglages/ (marché actif)", DIR, "W-037", CT, IND, "L7")
r("W164", P, "/reglages/ (fiscalité)", DIR, "W-037", CT, IND, "L7")
r("W165", P, "/reglages/ (devise)", DIR, "W-037", CT, IND, "L7")
r("W166", P, "(proposée) paramètres de notifications", DIR, "W-037", AB, D[10], "L7")
r("W167", P, "(proposée) configuration des e-mails", DIR, "W-037", BL, D[13], "L7", "SMTP de production non défini")
r(
    "W168",
    P,
    "(proposée) intégrations API",
    DIR,
    "W-037",
    PA,
    D[13],
    "L7",
    "mode du prestataire en lecture ; jamais de clé",
)
r("W169", P, "/reglages/ (textes légaux)", DIR, "W-037", CT, IND, "L7", "textes provisoires signalés")
r("W170", P, "/reglages/ (MFA obligatoire) + journal", DIR, "W-037", PA, IND, "L7")
r("W171", P, "/comptes/mfa/", EQ, "W-005", PA, IND, "L7", "pas de profil modifiable")
r("W172", P, "(proposée) préférences d'affichage", EQ, "—", AB, D[13], "L7")
r("W173", P, "(proposée) état des services", DIR, "W-038", AB, D[14], "L7", "sondes healthz/readyz existent")
r("W174", P, "(proposée) tâches de fond", DIR, "—", AB, D[14], "L7")
r("W175", P, "(proposée) messages sortants (outbox)", DIR, "—", AB, D[14], "L7", "OutboxMessage existe, non visible")
r("W176", P, "(proposée) sauvegardes", DIR, "—", AB, D[14], "L7", "scripts d'exploitation ; pas d'écran")
r("W177", P, "(proposée) incidents", DIR, "—", AB, D[14], "L7")
r("W178", E, "404", EQ, "W-008", CT, IND, "L1")
r("W179", E, "500", EQ, "W-008", NT, IND, "L1")
r("W180", E, "maintenance / indisponible (Caddy)", EQ, "B-031", CT, IND, "L1")

# ============================== MOBILE (12) ==============================
r(
    "M001",
    P,
    "(proposée) autorisation de notifications push",
    PUB,
    "M-011",
    BL,
    D[18],
    "L8",
    "service de push et consentement non définis",
)
r("M002", P, "(proposée) paramètres de notifications", PUB, "M-011", BL, D[18], "L8")
r("M003", E, "(proposée) mise à jour disponible", PUB, "M-011", AB, D[18], "L8", "mécanisme de version à définir")
r("M004", E, "(proposée) mise à jour obligatoire", PUB, "M-011", AB, D[18], "L8")
r(
    "M005",
    E,
    "indicateur de chargement + écran de lancement",
    PUB,
    "M-001 M-002",
    NT,
    IND,
    "L8",
    "web émulé ; appareil réel non testé",
)
r("M006", E, "rechargement du catalogue (bouton)", PUB, "M-010", PA, IND, "L8", "pas de synchronisation automatique")
r("M007", E, "(proposée) mode hors connexion", PUB, "M-010", PA, IND, "L8", "pas de détection réseau native")
r("M008", E, "reprise au retour au premier plan (AppState)", PUB, "M-009", PA, IND, "L8")
r(
    "M009",
    E,
    "retour du navigateur de paiement",
    PUB,
    "M-009",
    NT,
    IND,
    "L8",
    "relecture serveur testée en unitaire ; appareil non testé",
)
r("M010", P, "(proposée) liens profonds", PUB, "M-011", AB, D[18], "L8")
r("M011", P, "(proposée) partage d'un produit", PUB, "M-011", AB, IND, "L8", "partage natif d'un lien public")
r("M012", P, "(proposée) paramètres de l'application", PUB, "M-011", AB, IND, "L8")

# ============================== TRANSVERSAL (30) ==============================
r("T001", C, "en-tête BEAUTY et WORKSHOP", PUB, "B-027 W-040", CT, IND, "L1")
r("T002", C, "menu mobile repliable", PUB, "B-027 W-040", CT, IND, "L1")
r("T003", C, "barre d'onglets de l'application", PUB, "M-002", NT, IND, "L8", "web émulé")
r("T004", C, "barre latérale WORKSHOP", EQ, "W-040", CT, IND, "L1")
r("T005", C, "bloc utilisateur (rôle, MFA, déconnexion)", EQ, "W-040", CT, IND, "L1")
r("T006", C, "recherche globale", PUB, "B-027", PA, IND, "L1", "BEAUTY seulement ; WORKSHOP absent")
r("T007", C, "modale (dialog)", EQ, "T-002", AB, IND, "L1", "styles présents, aucun usage ; erratum V6")
r("T008", C, "panneau latéral", EQ, "—", AB, IND, "L1")
r("T009", C, "bottom sheet", PUB, "—", AB, IND, "L8")
r("T010", C, "toast", EQ, "T-001", PA, IND, "L1", "messages en haut de page, pas de toast")
r("T011", C, "confirmation d'action", EQ, "T-002", AB, IND, "L1", "actions sensibles sans confirmation intermédiaire")
r("T012", C, "confirmation de suppression", EQ, "T-002", AB, IND, "L1")
r("T013", C, "squelette de chargement", PUB, "T-004", AB, IND, "L1", "style présent, aucun usage ; erratum V6")
r("T014", C, "chargement (spinner, aria-busy)", PUB, "T-006", PA, IND, "L1")
r("T015", C, "états vides", PUB, "T-003", CT, IND, "L1")
r("T016", C, "états d'erreur", PUB, "T-007", CT, IND, "L1")
r("T017", C, "messages de succès", PUB, "T-001", CT, IND, "L1")
r("T018", C, "avertissements (avis)", PUB, "T-001", CT, IND, "L1")
r("T019", C, "infobulle", EQ, "—", AB, IND, "L1")
r("T020", C, "sélecteur de dates (datetime-local, heure de Douala)", EQ, "W-024", PA, IND, "L1")
r("T021", C, "menu déroulant (select natif stylé)", PUB, "T-007", CT, IND, "L1")
r("T022", C, "pagination", EQ, "T-005", CT, IND, "L1")
r("T023", C, "graphique interactif", DIR, "T-010", AB, D[12], "L7")
r("T024", C, "visionneuse d'images", PUB, "B-008", AB, IND, "L1")
r(
    "T025",
    C,
    "formulaire multi-étapes (commande en blocs)",
    PUB,
    "B-015",
    PA,
    IND,
    "L3",
    "une seule page à blocs numérotés",
)
r("T026", C, "progression (étapes du tunnel)", PUB, "B-012 B-015", CT, IND, "L3")
r("T027", C, "téléversement", EQ, "T-008", CT, IND, "L6")
r("T028", C, "aperçu avant publication", EQ, "T-008", CT, IND, "L6")
r("T029", C, "sélecteur de période (rapprochement)", DIR, "W-033", PA, IND, "L7", "dates seules, pas de préréglages")
r(
    "T030",
    C,
    "transitions et révélations (reduced motion)",
    PUB,
    "B-001",
    PA,
    IND,
    "L1",
    "entrées animées ; pas de transition de page",
)

STITCH = {
    "B005": "010_home_desktop",
    "B006": "010_home_mobile",
    "B007": "005_login",
    "B014": "011_catalogue_desktop",
    "B022": "011_catalogue_desktop",
    "B024": "015_product_detail",
    "B046": "018_cart",
    "B055": "022_payment_momo",
    "B056": "022_payment_momo",
    "B057": "022_payment_momo",
    "B058": "022_payment_momo",
    "B066": "024_orders",
    "B067": "024_orders",
    "B068": "024_orders",
    "B070": "024_orders",
    "B033": "040_box_catalogue",
    "B035": "040_box_catalogue",
    "B037": "041_box_configurator",
    "B078": "028_profile",
    "B079": "028_profile",
    "B088": "031_loyalty_club",
    "B089": "031_loyalty_club",
    "B090": "031_loyalty_club",
    "W008": "043_dashboard_desktop",
    "W009": "043_dashboard_desktop",
    "W014": "044_catalogue_desktop",
    "W015": "045_product_edit_desktop",
    "W016": "045_product_edit_desktop",
    "W018": "046_variants_pricing_publish_desktop",
    "W047": "047_orders_desktop",
    "W048": "048_order_detail_desktop",
    "W035": "049_stocks_desktop",
    "W036": "049_stocks_desktop",
    "W027": "050_collections_desktop",
    "W028": "050_collections_desktop",
    "W029": "050_collections_desktop",
    "W030": "051_media_library_desktop",
    "W069": "052_campaigns_vip_desktop",
    "W070": "052_campaigns_vip_desktop",
    "W061": "053_customers_vip_desktop",
    "W064": "053_customers_vip_desktop",
    "W105": "054_payment_gateways_desktop",
    "W111": "055_reconciliation_desktop",
    "W118": "056_sav_support_desktop",
    "W119": "056_sav_support_desktop",
    "W137": "057_analytics_desktop",
    "W151": "058_users_desktop",
    "W154": "058_users_desktop",
    "W001": "059_settings_mfa_desktop",
    "W002": "059_settings_mfa_desktop",
    "W003": "059_settings_mfa_desktop",
    "W160": "059_settings_mfa_desktop",
}
COLS = [
    "id",
    "espace",
    "intitule",
    "type",
    "route",
    "role",
    "reference_stitch",
    "v6_ids",
    "statut_ui",
    "statut_metier",
    "statut_global",
    "dependances",
    "preuve",
    "tests",
    "decision",
    "lot",
    "notes",
]


# Écrans de l'application mobile = IDs BEAUTY du référentiel (le bloc M ne contient que les éléments spécifiques).
EXTRA = {
    "B014": "M-003",
    "B024": "M-004",
    "B046": "M-005",
    "B049": "M-006",
    "B056": "M-006",
    "B068": "M-007",
    "B059": "M-008 M-009",
    "W007": "W-006",
    "W053": "W-032",
}


def principal(v6ids):
    return [v for v in v6ids.split() if v in V6]


def main():
    cible = RACINE / "docs/v7/inventaire-344.csv"
    if cible.exists() and "--force" not in __import__("sys").argv:
        raise SystemExit(
            "Registre déjà initialisé : le réécrire effacerait les statuts mis à jour. "
            "Utiliser scripts/v7/registre.py maj, ou --force pour repartir de l'état initial."
        )
    noms = libelles()
    attendus = [f"{p}{n:03d}" for p, k in (("B", 122), ("W", 180), ("M", 12), ("T", 30)) for n in range(1, k + 1)]
    assert set(noms) == set(attendus) == set(LIGNES), (set(attendus) ^ set(LIGNES), set(noms) ^ set(attendus))
    sorties = []
    for i in attendus:
        d = LIGNES[i]
        g = d["glob"]
        ui, me = {
            CT: ("complète", "opérationnel"),
            PA: ("partielle", "partiel"),
            AB: ("absente", "absent"),
            BL: ("absente", "bloqué"),
            NT: ("complète", "non testé"),
            NA: ("non applicable proposé", "non applicable proposé"),
        }[g]
        if g == AB and d["dep"]:
            me = "à arbitrer"
        if i in EXTRA:
            d["v6"] = (d["v6"] + " " + EXTRA[i]).strip()
        v6 = principal(d["v6"])
        preuve = "; ".join(sorted({V6[v]["preuves"] for v in v6 if V6[v]["preuves"] and V6[v]["preuves"] != "—"}))[:230]
        tests = "; ".join(sorted({V6[v]["tests"] for v in v6 if V6[v]["tests"] and V6[v]["tests"] != "—"}))[:200]
        if g == CT:
            decision = "préservé (V5/V6)"
        elif g in (PA, AB, NT) and not d["dep"]:
            decision = "à réaliser — lot indépendant autorisé" if g != NT else "à vérifier — lot indépendant autorisé"
        elif g == NA:
            decision = "exclusion proposée : validation explicite requise"
        elif g == BL:
            decision = f"bloqué : validation et accès externe requis ({d['dep']})"
        else:
            decision = f"validation groupée requise ({d['dep']})"
        sorties.append(
            {
                "id": i,
                "espace": {"B": "BEAUTY", "W": "WORKSHOP", "M": "MOBILE", "T": "TRANSVERSAL"}[i[0]],
                "intitule": noms[i],
                "type": d["typ"],
                "route": d["route"],
                "role": d["role"],
                "reference_stitch": STITCH.get(i, ""),
                "v6_ids": d["v6"],
                "statut_ui": ui,
                "statut_metier": me,
                "statut_global": g,
                "dependances": d["dep"],
                "preuve": preuve if g in (CT, PA, NT) else "",
                "tests": tests if g in (CT, PA) else "",
                "decision": decision,
                "lot": d["lot"],
                "notes": d["note"],
            }
        )
    with open(RACINE / "docs/v7/inventaire-344.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(sorties)
    # Éléments V6 sans correspondance dans le référentiel
    utilises = {v for d in LIGNES.values() for v in d["v6"].split()}
    hors = [V6[v] for v in V6 if v not in utilises]
    with open(RACINE / "docs/v7/inventaire-hors-referentiel.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id_v6", "espace", "intitule", "route", "statut_ui", "commentaire"])
        for h in hors:
            w.writerow(
                [
                    h["id"],
                    h["espace"],
                    h["intitule"],
                    h["route_ou_navigation"],
                    h["statut_ui"],
                    "présent en V6, sans ID dans le référentiel 344",
                ]
            )
    print(len(sorties), "lignes ;", len(hors), "éléments V6 hors référentiel")


if __name__ == "__main__":
    main()
