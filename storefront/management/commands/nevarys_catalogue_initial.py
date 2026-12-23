"""Catalogue de départ réel de NÉVARYS (photos transmises par la direction, 10/11/2026).

    python manage.py nevarys_catalogue_initial [--publier] [--remplacer-demo]

- Crée les fiches qui n'existent pas encore (slug) et ne modifie JAMAIS une fiche
  existante : prix, stock et textes corrigés dans WORKSHOP sont conservés.
- Sans --publier, tout reste en brouillon (cas de la production : INCI, notes,
  dossier fournisseur et prix réels à saisir avant publication).
- --publier (refusé en production) : publie en recette les fiches « à publier »
  avec des prix et un stock PROVISOIRES, pour montrer le vrai catalogue.
- Les fiches « à vérifier » restent toujours en brouillon : produits de grandes
  marques (authenticité et facture à confirmer) ou emballages reprenant la
  marque d'un autre parfumeur.
- --remplacer-demo : archive les fiches, la collection et la campagne de démonstration.
"""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from catalog.models import (
    Categorie,
    Collection,
    CollectionProduit,
    Famille,
    ImageProduit,
    Prix,
    Produit,
    Statut,
    Variante,
    ZoneLivraison,
    marche_actif,
)
from catalog.publication import PublicationRefusee, publier
from inventory.models import TypeMouvement
from inventory.services import ajuster
from media.traitement import importer
from operations.models import AuditEvent, journaliser

PHOTOS = Path(__file__).resolve().parents[3] / "catalog" / "catalogue_initial"
SOURCE = "Photo transmise par la direction NÉVARYS (catalogue retouché fidèlement, 23/11/2026)"
# Photos de la première version (brutes WhatsApp) : remplacées par les retouchées
# tant que l'équipe n'a pas changé les visuels de la fiche dans WORKSHOP.
SOURCES_ANCIENNES = ("Photo transmise par la direction NÉVARYS (WhatsApp, 10/11/2026)",)
DROITS = "Usage boutique NÉVARYS ; origine des photos fournisseur à confirmer avant la production"

A_COMPLETER = {
    "inci": "À recopier depuis l'emballage du produit (recette).",
    "dossier_fournisseur": "A-COMPLETER",
}
PRECAUTIONS_PARFUM = (
    "Inflammable. Ne pas vaporiser près d'une flamme ni sur une peau irritée. "
    "Usage externe. Tenir hors de portée des enfants."
)
USAGE_PARFUM = "Vaporiser sur les points de pulsation (cou, poignets), à distance des vêtements clairs."
NOTES = "Notes olfactives à confirmer d'après l'emballage fournisseur."
STOCK_RECETTE = 10

CATEGORIES = {
    "parfums": (
        "Parfums",
        Famille.PARFUM,
        2,
        "Eaux de parfum orientales et de créateurs, livrées à Douala et Yaoundé.",
    ),
    "brumes": ("Brumes et colognes", Famille.PARFUM, 3, "Brumes parfumées et colognes pour le corps."),
    "deodorants": ("Déodorants", Famille.COSMETIQUE, 4, "Déodorants parfumés en spray."),
}


def P(slug, nom, photos, accroche, variantes, *, categorie="parfums", concentration="Eau de parfum", verifier=""):
    """variantes : [(SKU, contenance, déclinaison, prix provisoire FCFA)]."""
    return {
        "slug": slug,
        "nom": nom,
        "photos": photos,
        "accroche": accroche,
        "variantes": variantes,
        "categorie": categorie,
        "concentration": concentration,
        "verifier": verifier,
    }


def gamme(prefixe, contenance, prix, declinaisons):
    return [(f"{prefixe}-{i + 1:02d}", contenance, d, prix) for i, d in enumerate(declinaisons)]


PRODUITS = [
    # — Lattafa et maisons orientales —
    P(
        "lattafa-hayaati",
        "Lattafa Hayaati",
        [50, 68, 80, 53],
        "Eau de parfum Hayaati de Lattafa, flacon noir de 100 ml.",
        [("LAT-HAYAATI-100", "100 ml", "", 20000)],
    ),
    P(
        "lattafa-asad",
        "Lattafa Asad",
        [87, 89],
        "Eaux de parfum Asad de Lattafa : Elixir et Bourbon, 100 ml.",
        gamme("LAT-ASAD", "100 ml", 25000, ["Elixir", "Bourbon"]),
    ),
    P(
        "lattafa-his-confession",
        "Lattafa His Confession",
        [41, 86],
        "Eau de parfum His Confession de Lattafa, flacon buste noir et or, 100 ml.",
        [("LAT-HISCONF-100", "100 ml", "", 35000)],
    ),
    P(
        "lattafa-her-confession",
        "Lattafa Her Confession",
        [18],
        "Eau de parfum Her Confession de Lattafa, flacon buste blanc et or, 100 ml.",
        [("LAT-HERCONF-100", "100 ml", "", 35000)],
    ),
    P(
        "lattafa-eclaire",
        "Lattafa Eclaire",
        [78],
        "Eau de parfum Eclaire de Lattafa, 100 ml.",
        [("LAT-ECLAIRE-100", "100 ml", "", 30000)],
    ),
    P(
        "lattafa-mayar",
        "Lattafa Mayar",
        [61],
        "Eau de parfum Mayar de Lattafa, flacon rose poudré, 100 ml.",
        [("LAT-MAYAR-100", "100 ml", "", 25000)],
    ),
    P(
        "lattafa-atheeri",
        "Lattafa Atheeri",
        [83],
        "Eau de parfum Atheeri de Lattafa, flacon ambré, 100 ml.",
        [("LAT-ATHEERI-100", "100 ml", "", 28000)],
    ),
    P(
        "lattafa-badee-al-oud",
        "Lattafa Bade'e Al Oud",
        [9],
        "La gamme Bade'e Al Oud de Lattafa en quatre versions, 100 ml.",
        gamme("LAT-BADEE", "100 ml", 25000, ["Amethyst", "Honor & Glory", "Sublime", "Oud for Glory"]),
    ),
    P(
        "asdaaf-ameerat-al-arab",
        "Asdaaf Ameerat Al Arab",
        [73],
        "Eau de parfum Ameerat Al Arab d'Asdaaf (Lattafa), flacon velours bordeaux, 100 ml.",
        [("ASD-AMEERAT-100", "100 ml", "", 18000)],
    ),
    P(
        "rave-now",
        "Rave Now",
        [42, 75],
        "Eaux de parfum Now de Rave : Now (flacon noir) et Now Women (flacon rose), 100 ml.",
        gamme("RAVE-NOW", "100 ml", 18000, ["Now", "Now Women"]),
    ),
    P(
        "afnan-9pm",
        "Afnan 9 PM",
        [57, 62, 60],
        "Eau de parfum 9 PM d'Afnan, en 100 ml ou en format voyage de 20 ml.",
        [("AFN-9PM-100", "100 ml", "", 25000), ("AFN-9PM-20", "20 ml", "", 8000)],
    ),
    P(
        "afnan-9pm-elixir",
        "Afnan 9 PM Elixir",
        [31],
        "Parfum 9 PM Elixir d'Afnan, flacon brun et or, 100 ml.",
        [("AFN-9PMELX-100", "100 ml", "", 35000)],
        concentration="Parfum",
    ),
    P(
        "afnan-supremacy-noir",
        "Afnan Supremacy Noir",
        [91],
        "Eau de parfum Supremacy Noir d'Afnan, 100 ml.",
        [("AFN-SUPNOIR-100", "100 ml", "", 30000)],
    ),
    P(
        "maison-alhambra-sceptre-malachite",
        "Maison Alhambra Sceptre Malachite",
        [84],
        "Eau de parfum Sceptre Malachite de Maison Alhambra, flacon vert et or, 100 ml.",
        [("ALH-SCEPTRE-100", "100 ml", "", 18000)],
    ),
    P(
        "maison-alhambra-infini-oud-joyous",
        "Maison Alhambra Infini Oud Joyous",
        [95],
        "Eau de parfum Infini Oud Joyous de Maison Alhambra, 100 ml.",
        [("ALH-INFINI-100", "100 ml", "", 20000)],
    ),
    P(
        "french-avenue-liquid-brun",
        "French Avenue Liquid Brun",
        [14],
        "Eau de parfum Liquid Brun de French Avenue, flacon cuivré, 100 ml.",
        [("FAV-LIQBRUN-100", "100 ml", "", 35000)],
    ),
    P(
        "french-avenue-royal-blend-nero",
        "French Avenue Royal Blend Nero",
        [96],
        "Eau de parfum Royal Blend Nero de French Avenue, 100 ml.",
        [("FAV-ROYALNERO-100", "100 ml", "", 30000)],
    ),
    P(
        "fragrance-world-suave",
        "Fragrance World Suave",
        [56],
        "Eau de parfum Suave de Fragrance World, 100 ml.",
        [("FW-SUAVE-100", "100 ml", "", 18000)],
    ),
    P(
        "fragrance-world-oniro",
        "Fragrance World Oniro",
        [64],
        "Eau de parfum Oniro de Fragrance World, 100 ml.",
        [("FW-ONIRO-100", "100 ml", "", 18000)],
    ),
    P(
        "fragrance-world-intense-wood",
        "Fragrance World Intense Wood",
        [93],
        "Eau de parfum Intense Wood de Fragrance World, 100 ml.",
        [("FW-INTWOOD-100", "100 ml", "", 18000)],
    ),
    P(
        "fragrance-world-exchange-blanc",
        "Fragrance World Exchange Blanc Édition",
        [34],
        "Eau de parfum Exchange Blanc Édition de Fragrance World, 100 ml.",
        [("FW-EXCHANGE-100", "100 ml", "", 15000)],
    ),
    P(
        "fragrance-world-berries-weekend",
        "Fragrance World Berries Weekend Pink Edition",
        [33],
        "Eau de parfum Berries Weekend Pink Edition de Fragrance World, 100 ml.",
        [("FW-BERRIES-100", "100 ml", "", 15000)],
    ),
    P(
        "icon-pour-homme",
        "Icon pour homme",
        [28, 88],
        "Eau de parfum Icon pour homme, 100 ml.",
        [("ICON-HOMME-100", "100 ml", "", 15000)],
    ),
    P(
        "suspenso-pour-homme",
        "Suspenso pour homme",
        [92],
        "Eau de parfum Suspenso pour homme, 100 ml.",
        [("SUSPENSO-100", "100 ml", "", 18000)],
    ),
    P(
        "dominican-tobacco",
        "Dominican Tobacco",
        [85],
        "Eau de parfum Dominican Tobacco, flacon noir au bouchon doré, 100 ml.",
        [("DOMTOBACCO-100", "100 ml", "", 18000)],
    ),
    P(
        "extremely-unique",
        "Extremely Unique",
        [21],
        "Eau de parfum Extremely Unique, flacon noir et or, 100 ml.",
        [("EXTUNIQUE-100", "100 ml", "", 20000)],
    ),
    P(
        "swiss-arabian-casablanca",
        "Swiss Arabian Casablanca",
        [66],
        "Eau de parfum Casablanca de Swiss Arabian, 100 ml.",
        [("SWA-CASABLANCA-100", "100 ml", "", 20000)],
    ),
    P(
        "maison-asrar-vanilla-voyage",
        "Maison Asrar Vanilla Voyage",
        [65, 79],
        "Eau de parfum Vanilla Voyage de Maison Asrar, flacon ambré, 100 ml.",
        [("ASRAR-VANILLA-100", "100 ml", "", 22000)],
    ),
    P(
        "ard-al-zaafaran-mousuf",
        "Ard Al Zaafaran Mousuf",
        [44, 67, 49],
        "La gamme Mousuf d'Ard Al Zaafaran en quatre versions, 50 ml.",
        gamme("AAZ-MOUSUF", "50 ml", 10000, ["Wardi", "Mousuf", "Sapphire", "Ramadi"]),
    ),
    P(
        "oud-al-layl",
        "Oud Al Layl",
        [94],
        "Eau de parfum Oud Al Layl, 100 ml.",
        [("OUDALLAYL-100", "100 ml", "", 15000)],
    ),
    P(
        "wurood",
        "Wurood",
        [90],
        "Eau de parfum Wurood, coffret noir et or, 100 ml.",
        [("WUROOD-100", "100 ml", "", 20000)],
    ),
    # — Gammes gourmandes et fruitées —
    P(
        "kaly",
        "Kaly",
        [35, 46, 63, 20],
        "Les eaux de parfum Kaly en sept versions, 50 ml.",
        gamme(
            "KALY",
            "50 ml",
            15000,
            [
                "Vanilla Candy Rock Sugar",
                "Yum Pistachio Gelato",
                "Glory Days",
                "Libre Intense",
                "Vardy",
                "Lovefest Burning Cherry",
                "Eden Juicy Apple",
            ],
        ),
    ),
    P(
        "ama-fac-suger",
        "Ama-Fac Suger",
        [23, 47, 74, 70],
        "Les eaux de parfum Suger d'Ama-Fac, 50 ml.",
        gamme("AMAFAC-SUGER", "50 ml", 10000, ["Suger Pink Intense", "Suger Candy", "Suger"]),
    ),
    P(
        "parfums-24k",
        "24K",
        [25],
        "La gamme d'eaux de parfum 24K en cinq versions, 100 ml.",
        gamme("24K", "100 ml", 12000, ["Pure Pink", "Bleu Nuit", "Black", "White", "Rouge"]),
    ),
    P(
        "matelot",
        "Matelot",
        [7, 36, 16, 82, 69],
        "Les eaux de parfum Matelot aux boîtes rayées, en cinq versions, 50 ml.",
        gamme("MATELOT", "50 ml", 12000, ["Emotion", "Floral", "Lovendy", "Passion", "Touches"]),
    ),
    P(
        "imperio-way",
        "Imperio Way",
        [17],
        "Les parfums Imperio Way en format de 25 ml.",
        gamme("IMPERIO", "25 ml", 6000, ["Parfum", "Flare", "Essence"]),
    ),
    P(
        "john-gustay-scandant",
        "John Gustay Scandant Homme",
        [29],
        "Le Parfum Scandant Homme de John Gustay, 100 ml.",
        [("JGUSTAY-SCANDANT-100", "100 ml", "", 15000)],
        concentration="Eau de parfum intense",
    ),
    P(
        "lonkoom-a-wish",
        "Lonkoom A Wish",
        [81, 39],
        "Eau de parfum A Wish de Lonkoom, flacon nœud cadeau, 100 ml.",
        [("LONKOOM-WISH-100", "100 ml", "", 12000)],
    ),
    P(
        "carlotta-sage-coffret",
        "Carlotta Sage, coffret",
        [72],
        "Coffret Carlotta Les Collections Sage : parfum, brume et soins pour le corps.",
        [("CARLOTTA-SAGE-CF", "Coffret", "", 25000)],
    ),
    # — Brumes et colognes —
    P(
        "monogotas",
        "Monogotas",
        [55],
        "Colognes fruitées Monogotas pour le corps, 100 ml.",
        gamme("MONOGOTAS", "100 ml", 5000, ["Mora", "Coco", "Vainilla", "Fresa"]),
        categorie="brumes",
        concentration="Cologne corps",
    ),
    P(
        "hannas-secret-be-tres",
        "Hanna's Secret Be Très",
        [11],
        "Parfums fruités Be Très de Hanna's Secret, 100 ml.",
        gamme("BETRES", "100 ml", 5000, ["Mora", "Vainilla", "Coco", "Melón"]),
        categorie="brumes",
        concentration="Brume parfumée",
    ),
    # — Déodorants —
    P(
        "riggs-london-deodorant",
        "Riggs London, déodorant",
        [24, 48],
        "Déodorants parfumés Riggs London en spray, 200 ml.",
        gamme(
            "RIGGS",
            "200 ml",
            3500,
            [
                "Gear",
                "Venom",
                "Only",
                "Echo",
                "Icon",
                "Hour",
                "Jock",
                "Hero",
                "Voyage",
                "Armour",
                "Dynamo",
                "Pink",
                "Power",
                "Platinum",
                "Ace",
            ],
        ),
        categorie="deodorants",
        concentration="",
    ),
    # — À vérifier avant toute publication (brouillons) —
    P(
        "smart-collection",
        "Smart Collection",
        [15, 22, 26, 27, 45, 51, 37, 76, 77, 54, 43, 59],
        "Eaux de parfum Smart Collection, 100 ml (références à préciser).",
        [("SMART-508", "100 ml", "N°508", 0), ("SMART-330", "100 ml", "N°330", 0), ("SMART-262", "100 ml", "N°262", 0)],
        verifier="Boîtes reprenant les noms et marques d'autres parfumeurs (Yves Saint Laurent, Jean Paul Gaultier, "
        "Paco Rabanne, Hugo Boss, Lattafa…). Ne pas publier ces visuels ni ces noms : photos neutres et "
        "intitulés sans marque tierce à prévoir, avis juridique recommandé.",
    ),
    P(
        "selection-eaux-de-parfum",
        "Sélection eaux de parfum (Tabac, Love, Qissa, A.B.C.D.E)",
        [13],
        "Sélection d'eaux de parfum, 100 ml.",
        [("SELECTION-EDP", "100 ml", "", 0)],
        verifier="Étiquettes reprenant une marque tierce (Tom Ford) : identifier chaque référence et sa marque.",
    ),
    P(
        "dior-poison",
        "Dior Poison et Hypnotic Poison",
        [32, 71],
        "Eaux de toilette Poison et Hypnotic Poison de Dior.",
        gamme("DIOR-POISON", "100 ml", 0, ["Poison", "Hypnotic Poison"]),
        concentration="Eau de toilette",
        verifier="Grande marque : facture du distributeur et authenticité à confirmer avant publication.",
    ),
    P(
        "valentino-born-in-roma",
        "Valentino Donna Born in Roma",
        [10],
        "Eaux de parfum Donna Born in Roma de Valentino.",
        [("VAL-BORNROMA", "100 ml", "", 0)],
        verifier="Grande marque : facture du distributeur et authenticité à confirmer avant publication.",
    ),
    P(
        "coffrets-y-sauvage",
        "Coffrets Y et Sauvage",
        [12],
        "Coffrets Y (Yves Saint Laurent) et Sauvage (Dior).",
        [("COFFRETS-Y-SAUVAGE", "100 ml", "", 0)],
        verifier="Grandes marques : facture du distributeur et authenticité à confirmer avant publication.",
    ),
    P(
        "zara-black",
        "Zara Black",
        [52],
        "Eau de parfum Zara Black, 100 ml.",
        [("ZARA-BLACK-100", "100 ml", "", 0)],
        verifier="Nom d'une marque tierce (Zara) : origine et fournisseur à confirmer.",
    ),
    P(
        "zr-beauty-deodorant",
        "ZR Beauty, déodorant",
        [8, 38],
        "Déodorants parfumés ZR Beauty numérotés.",
        [("ZR-BEAUTY", "200 ml", "", 0)],
        categorie="deodorants",
        concentration="",
        verifier="Emballage proche de la marque Zara : origine et fournisseur à confirmer.",
    ),
    P(
        "dove-deodorant",
        "Dove, déodorant",
        [58],
        "Déodorants Dove en spray.",
        [("DOVE-DEO", "150 ml", "", 0)],
        categorie="deodorants",
        concentration="",
        verifier="Grande marque : facture du distributeur à confirmer ; références et parfums à lister.",
    ),
    P(
        "element-deodorant-pack",
        "Element, déodorant et cadeau",
        [40],
        "Pack promotionnel déodorant Element avec cadeau.",
        [("ELEMENT-PACK", "Pack", "", 0)],
        categorie="deodorants",
        concentration="",
        verifier="Photo peu lisible : contenu exact du pack et prix à confirmer.",
    ),
    P(
        "sol-de-janeiro-brumes",
        "Sol de Janeiro, brumes",
        [30],
        "Brumes parfumées Sol de Janeiro.",
        [("SDJ-BRUME", "240 ml", "", 0)],
        categorie="brumes",
        concentration="Brume parfumée",
        verifier="Grande marque : facture du distributeur et authenticité à confirmer avant publication.",
    ),
    P(
        "phlur-brumes",
        "Phlur, brumes cheveux et corps",
        [19],
        "Brumes parfumées Phlur pour les cheveux et le corps.",
        gamme(
            "PHLUR", "", 0, ["Vanilla Skin", "Mango Mood", "Caramel Skin", "Moonstone", "Coconut Skin", "Dragon Fruit"]
        ),
        categorie="brumes",
        concentration="Brume parfumée",
        verifier="Marque américaine : facture du distributeur et authenticité à confirmer ; contenance à relever.",
    ),
]

COLLECTIONS = [
    {
        "slug": "parfums-d-orient",
        "nom": "Parfums d'Orient",
        "surtitre": "Collection",
        "accroche": "Oud, ambre et vanille : les maisons orientales du catalogue NÉVARYS.",
        "visuel": 9,
        "alt": "Quatre flacons Bade'e Al Oud de Lattafa devant une lampe orientale en cuivre",
        "mise_en_avant": True,
        "produits": [
            "lattafa-badee-al-oud",
            "lattafa-his-confession",
            "lattafa-hayaati",
            "french-avenue-liquid-brun",
            "afnan-9pm",
            "maison-alhambra-infini-oud-joyous",
            "lattafa-asad",
            "maison-asrar-vanilla-voyage",
        ],
    },
    {
        "slug": "gourmands-et-fruites",
        "nom": "Gourmands et fruités",
        "surtitre": "Collection",
        "accroche": "Vanille, pistache, fruits rouges : des parfums et brumes à petits prix.",
        "visuel": 35,
        "alt": "Rangée de flacons Kaly colorés aux bouchons dorés",
        "mise_en_avant": False,
        "produits": ["kaly", "ama-fac-suger", "parfums-24k", "matelot", "monogotas", "hannas-secret-be-tres"],
    },
]


def alt_photo(produit, index):
    return f"{produit['nom']} — photo {index + 1}" if index else f"{produit['nom']}, flacon et emballage"


class Command(BaseCommand):
    help = "Importe le catalogue de départ réel (création seulement, jamais de mise à jour)."

    def add_arguments(self, parser):
        parser.add_argument("--publier", action="store_true", help="Recette : publie avec prix et stock provisoires.")
        parser.add_argument("--remplacer-demo", action="store_true", help="Archive les contenus de démonstration.")

    def handle(self, *args, **options):
        publier_recette = options["publier"]
        if publier_recette and settings.NEVARYS_ENV == "production":
            raise CommandError("--publier est réservé à la recette : en production, publiez depuis WORKSHOP.")
        marche = marche_actif()
        if marche is None:
            raise CommandError(
                "Aucun marché actif : lancer d'abord nevarys_seed_demo (recette) ou configurer le marché."
            )
        zones = list(ZoneLivraison.objects.livrables(marche))
        crees, publies, refus = [], [], {}
        with transaction.atomic():
            categories = self._categories()
            for d in PRODUITS:
                if Produit.objects.filter(slug=d["slug"]).exists():
                    continue
                produit = self._creer(d, categories, marche, zones, publier_recette)
                crees.append(produit)
            if publier_recette:
                for produit in crees:
                    d = next(x for x in PRODUITS if x["slug"] == produit.slug)
                    if d["verifier"]:
                        continue
                    try:
                        publier(produit, None)
                        publies.append(produit.slug)
                    except PublicationRefusee as erreur:
                        refus[produit.slug] = erreur.manques
            rafraichies = self._rafraichir_photos()
            self._collections()
            if options["remplacer_demo"]:
                self._archiver_demo()
            if crees:
                journaliser(
                    AuditEvent.Action.PRODUIT_CREE,
                    acteur_libelle="ligne de commande (catalogue initial)",
                    produits=len(crees),
                    publies=len(publies),
                )
        for slug, manques in refus.items():
            self.stderr.write(f"Non publié {slug} : {', '.join(manques)}")
        a_verifier = sum(1 for d in PRODUITS if d["verifier"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Catalogue initial : {len(crees)} fiche(s) créée(s), {len(publies)} publiée(s) ; "
                f"{a_verifier} fiche(s) à vérifier restent en brouillon ; "
                f"photos retouchées appliquées à {rafraichies} fiche(s) ou collection(s)."
            )
        )

    def _categories(self):
        resultat = {}
        for slug, (nom, famille, ordre, meta) in CATEGORIES.items():
            categorie, _cree = Categorie.objects.get_or_create(
                slug=slug, defaults={"nom": nom, "famille": famille, "ordre": ordre, "meta_description": meta}
            )
            resultat[slug] = categorie
        return resultat

    def _creer(self, d, categories, marche, zones, publier_recette):
        categorie = categories[d["categorie"]]
        parfum = categorie.famille == Famille.PARFUM
        description = d["accroche"]
        if d["verifier"]:
            description = f"À VÉRIFIER AVANT PUBLICATION : {d['verifier']}\n\n{d['accroche']}"
        elif publier_recette:
            description += (
                "\n\nPrix et stock provisoires de recette, à remplacer par les valeurs réelles dans WORKSHOP."
            )
        produit = Produit.objects.create(
            slug=d["slug"],
            nom=d["nom"],
            categorie=categorie,
            accroche=d["accroche"][:200],
            description=description,
            usage=USAGE_PARFUM if parfum else "Agiter, puis vaporiser à 15 cm des aisselles propres et sèches.",
            fonction="" if parfum else "Déodorant parfumé",
            precautions=PRECAUTIONS_PARFUM
            if parfum
            else ("Aérosol inflammable. Ne pas vaporiser près d'une flamme ni sur une peau irritée. Usage externe."),
            concentration=d["concentration"],
            notes=NOTES if parfum else "",
            matiere_dangereuse=True,
            **A_COMPLETER,
        )
        produit.zones_autorisees.set(zones)
        for ordre, (sku, contenance, declinaison, montant) in enumerate(d["variantes"]):
            variante = Variante.objects.create(
                produit=produit, sku=sku, contenance=contenance, couleur=declinaison, poids_g=400, ordre=ordre
            )
            if montant and not d["verifier"]:
                Prix.objects.create(variante=variante, marche=marche, montant=montant)
                if publier_recette:
                    ajuster(
                        variante.pk,
                        STOCK_RECETTE,
                        TypeMouvement.CORRECTION,
                        "Stock provisoire de recette — à remplacer par l'inventaire réel",
                        auteur_libelle="catalogue initial",
                    )
        self._photos(produit, d)
        return produit

    def _photos(self, produit, d):
        for index, numero in enumerate(d["photos"]):
            chemin = PHOTOS / f"wa{numero:04d}.jpg"
            media = importer(
                chemin.read_bytes(),
                chemin.name,
                alt=alt_photo(d, index),
                source=SOURCE,
                droits=DROITS,
                usage_campagnes=not d["verifier"],
            )
            ImageProduit.objects.create(produit=produit, media=media, ordre=index)

    def _rafraichir_photos(self):
        """Remplace les photos brutes de la première version par les retouchées,
        seulement si tous les visuels de la fiche viennent encore de l'import."""
        from media.services import publier_si_documente

        compte = 0
        for d in PRODUITS:
            produit = Produit.objects.filter(slug=d["slug"]).first()
            if produit is None:
                continue
            images = list(produit.images.select_related("media"))
            if not images or any(i.media.source not in SOURCES_ANCIENNES for i in images):
                continue
            produit.images.all().delete()  # anciens médias : nevarys_medias_orphelins
            self._photos(produit, d)
            if produit.statut == Statut.PUBLIE:
                for image in produit.images.select_related("media"):
                    publier_si_documente(image.media)
            compte += 1
        for c in COLLECTIONS:
            collection = Collection.objects.filter(slug=c["slug"]).select_related("visuel").first()
            if collection is None or collection.visuel is None or collection.visuel.source not in SOURCES_ANCIENNES:
                continue
            chemin = PHOTOS / f"wa{c['visuel']:04d}.jpg"
            collection.visuel = importer(
                chemin.read_bytes(), chemin.name, alt=c["alt"], source=SOURCE, droits=DROITS, usage_campagnes=True
            )
            collection.save(update_fields=["visuel"])
            publier_si_documente(collection.visuel)
            compte += 1
        return compte

    def _collections(self):
        from media.services import publier_si_documente

        for c in COLLECTIONS:
            if Collection.objects.filter(slug=c["slug"]).exists():
                continue
            chemin = PHOTOS / f"wa{c['visuel']:04d}.jpg"
            visuel = importer(
                chemin.read_bytes(), chemin.name, alt=c["alt"], source=SOURCE, droits=DROITS, usage_campagnes=True
            )
            collection = Collection.objects.create(
                slug=c["slug"],
                nom=c["nom"],
                surtitre=c["surtitre"],
                accroche=c["accroche"],
                visuel=visuel,
                statut=Statut.PUBLIE,
                mise_en_avant=c["mise_en_avant"],
            )
            for ordre, slug in enumerate(c["produits"]):
                produit = Produit.objects.filter(slug=slug).first()
                if produit:
                    CollectionProduit.objects.create(collection=collection, produit=produit, ordre=ordre)
            publier_si_documente(visuel)

    def _archiver_demo(self):
        from campaigns.models import Campagne, StatutCampagne
        from campaigns.services import CampagneRefusee, retirer

        for produit in Produit.objects.filter(est_demo=True).exclude(statut=Statut.ARCHIVE):
            produit.statut = Statut.ARCHIVE
            produit.save(update_fields=["statut", "modifie_le"])
            journaliser(AuditEvent.Action.PRODUIT_ARCHIVE, acteur_libelle="catalogue initial", cible=produit)
        Collection.objects.filter(est_demo=True).update(statut=Statut.ARCHIVE, mise_en_avant=False)
        for campagne in Campagne.objects.filter(
            est_demo=True, statut=StatutCampagne.PROGRAMMEE, fin__gt=timezone.now()
        ):
            try:
                retirer(campagne, None, "Remplacée par le catalogue réel")
            except CampagneRefusee:
                pass
