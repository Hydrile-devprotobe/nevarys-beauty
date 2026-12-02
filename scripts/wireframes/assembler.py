"""Assemble le dossier « 09 — Wireframes » de NÉVARYS BEAUTY :
planches d'images et contenu commun au PDF et au PowerPoint.

Usage : python3 scripts/wireframes/assembler.py <dossier_build>
Entrées : docs/09-wireframes/ (captures dérivées des pages réelles, variantes, mesures JSON).
Sorties : <dossier_build>/planches/*.png, docs/09-wireframes/contenu.json
"""

import json
import math
import sys
from pathlib import Path

from PIL import Image

RACINE = Path(__file__).resolve().parents[2]
WF = RACINE / "docs/09-wireframes"
BUILD = Path(sys.argv[1])
PL = BUILD / "planches"
PL.mkdir(parents=True, exist_ok=True)
MESURES = json.loads((WF / "07-mesures-structurelles.json").read_text())
DATE = "2 décembre 2026"

OBJECTIFS = {
    "accueil": "Installer la marque premium, montrer la collection du moment et mener au catalogue en un geste.",
    "catalogue": (
        "Parcourir toute l'offre : filtres (catégorie, marque, famille, prix, disponibilité), tri, grille produits."
    ),
    "categorie": "Même gabarit que le catalogue, pré-filtré sur une catégorie (ici : Parfums).",
    "listing": "Liste éditoriale d'une collection : récit court puis grille de produits.",
    "recherche": "Résultats d'une recherche texte, avec les mêmes filtres que le catalogue.",
    "filtres": "Feuille du bas qui porte filtres et tri sur mobile ; fermeture par Échap, voile ou bouton.",
    "fiche-produit": "Décider : galerie, prix FCFA, variantes, stock, ajout au panier, favoris, avis vérifiés.",
    "wishlist": "Retrouver ses favoris (compte client) et les ajouter au panier.",
    "panier": "Vérifier ses articles, appliquer un code promo ou une carte cadeau, voir le total avant livraison.",
    "checkout": "Une page en blocs numérotés : livraison par zone et quartier, coordonnées, Mobile Money, CGV.",
    "confirmation": (
        "Suivi de commande par lien privé : statut du paiement, livraison, reçu, justificatif, après-vente."
    ),
    "secondaire-box": "Découvrir les Box et coffrets (abonnement à renouvellement manuel).",
    "secondaire-compte": "Tableau de bord du compte client : commandes, adresses, favoris, PRIVILÈGE, sécurité.",
    "secondaire-privilege": "Programme de fidélité : points, niveau, récompenses, historique.",
    "secondaire-faq": "Réponses aux questions fréquentes, par thème.",
    "secondaire-contact": "Formulaire de contact avec suivi par lien privé.",
    "secondaire-connexion": "Connexion client (e-mail et mot de passe) et accès à l'inscription.",
    "secondaire-404": "Page introuvable : retour à la boutique et à la recherche.",
    "secondaire-menu": "Menu mobile déplié : recherche, catégories, compte, panier.",
}
FORMATS = {
    "desktop": ("Desktop", "1440 × 900 px"),
    "tablet": ("Tablet", "820 × 1180 px"),
    "mobile": ("Mobile", "390 × 844 px"),
}


def cle(fichier):
    nom = Path(fichier).stem
    return nom.split("-", 1)[1]


def planche_haute(src, h, dst):
    im = Image.open(src)
    im.crop((0, 0, im.width, min(h, im.height))).save(dst, optimize=True)
    return Image.open(dst).size


def vignette(src, largeur, dst, hmax=None):
    im = Image.open(src)
    r = largeur / im.width
    im = im.resize((largeur, max(1, round(im.height * r))), Image.LANCZOS)
    if hmax and im.height > hmax:
        im = im.crop((0, 0, largeur, hmax))
    im.save(dst, optimize=True)
    return im.size


def segments(src, dst, hseg=844, nmax=5, gap=18):
    """Bandes d'un écran de haut, côte à côte ; au-delà de nmax écrans, seuls les premiers sont montrés."""
    im = Image.open(src)
    total = math.ceil(im.height / hseg)
    n = min(nmax, total)
    out = Image.new("RGB", (n * im.width + (n - 1) * gap, hseg), "white")
    for i in range(n):
        part = im.crop((0, i * hseg, im.width, min(im.height, (i + 1) * hseg)))
        out.paste(part, (i * (im.width + gap), 0))
    out.save(dst, optimize=True)
    return out.size, n, total


diapos = []


def ajouter(**d):
    diapos.append(d)


ajouter(
    type="couverture",
    titre="09 — Wireframes",
    soustitre="NÉVARYS BEAUTY — V7 EXISTANT — RÉFÉRENTIEL D'AUDIT",
    note=f"Dossier de wireframes · {DATE} · Représente la V7 en recette, pas la conception de la future V1",
)
ajouter(
    type="sommaire",
    titre="Arborescence du dossier",
    items=[
        ["01", "Méthodologie", "Objectifs · Grilles · Règles · Références"],
        ["02", "Wireframes Desktop", "16 pages (1440 px)"],
        ["03", "Wireframes Tablet", "7 pages (820 px)"],
        ["04", "Wireframes Mobile", "15 écrans (390 px)"],
        [
            "05",
            "Composants wireframes",
            "Header · Footer · Menu · Boutons · Cards · Formulaires · Modales · Navigation",
        ],
        ["06", "Variantes", "3 variantes de page d'accueil et comparaison"],
        ["07", "Tests structurels", "Hiérarchie · Navigation · Contenus · Cohérence · Corrections"],
        ["08", "Versions", "V01 · V02 · V03 · Version de référence"],
        ["09", "Exports", "PNG · JPG · PDF · Présentation"],
    ],
)

# 01 Méthodologie
ajouter(type="intercalaire", num="01", titre="Méthodologie", soustitre="Objectifs, grilles, règles et références")
ajouter(
    type="texte",
    section="01 — Méthodologie",
    titre="Objectifs",
    points=[
        "Donner une vue structurelle, sans couleur ni image, de chaque page clé de la boutique NÉVARYS BEAUTY.",
        (
            "Valider la hiérarchie et les parcours (découverte → fiche → "
            "panier → paiement Mobile Money → suivi) avant tout travail graphique."
        ),
        "Couvrir les trois formats réels d'usage au Cameroun : mobile d'abord, tablette, ordinateur.",
        "Servir de référence commune à la direction, au design et au développement.",
    ],
    encadre=(
        "Méthode : les wireframes sont dérivés des pages réellement implémentées (V7), converties en niveaux de "
        "gris ; les images sont remplacées par des cadres barrés et les zones de premier niveau numérotées (Z1, Z2…). "
        "Ils représentent la V7 existante et servent de référentiel d'audit ; les variantes V02 et V03 de la page "
        "d'accueil sont des propositions non implémentées, soumises au choix du propriétaire."
    ),
)
ajouter(
    type="tableau",
    section="01 — Méthodologie",
    titre="Grilles et points de rupture",
    entetes=["Élément", "Valeur (code réel)"],
    lignes=[
        ["Largeur maximale du contenu", "1 240 px (élargie au-delà de 1 500 px)"],
        ["Gouttière latérale", "16 px, zones sûres iOS/Android respectées"],
        ["Points de rupture", "420 · 600 · 720 · 900 · 1 024 · 1 500 · 1 600 · 2 400 px"],
        ["Grille produits", "2 colonnes mobile · 3 dès 720 px · 4 dès 1 024 px · 5 dès 1 600 px · 6 dès 2 400 px"],
        ["Catalogue avec filtres", "Filtres en colonne dès 900 px ; feuille du bas en dessous"],
        ["Rayons", "4 · 12 (boutons, champs) · 16 (cartes) · 24 px"],
        ["Cibles tactiles", "44 px visés, 24 px minimum"],
    ],
)
ajouter(
    type="texte",
    section="01 — Méthodologie",
    titre="Règles de lecture",
    points=[
        "Gris foncé plein : action principale ; contour seul : action secondaire.",
        "Cadre barré : image, visuel produit ou vidéo (contenu non représenté).",
        "Fond gris clair : carte, panneau ou encart ; fond gris moyen : pied de page.",
        "Pastilles noires Z1, Z2… : zones de premier niveau du contenu principal, dans l'ordre de lecture.",
        (
            "Le texte affiché est le texte réel de la plateforme (données "
            "fictives de recette) : prix en FCFA, opérateurs MTN et Orange."
        ),
    ],
)
ajouter(
    type="texte",
    section="01 — Méthodologie",
    titre="Références",
    points=[
        "29 maquettes Stitch (12 BEAUTY, 17 WORKSHOP) et charte « Imperial Nocturne ».",
        "Décisions métier D01 à D19 validées le 27 novembre 2026 (comptes, avis, Box, fidélité, cartes cadeaux…).",
        "Audit responsive sur 21 dimensions (320 × 568 à 3 840 × 2 160) et règles WCAG 2.2 AA.",
        "Code de la plateforme : branche claude/nevarys-cameroun-b2c-fnskkl, captures réalisées le " + DATE + ".",
    ],
)

# 02-04 Wireframes
for format_, (nom_format, dim) in FORMATS.items():
    num = {"desktop": "02", "tablet": "03", "mobile": "04"}[format_]
    pages = [p for p in MESURES["pages"] if p["format"] == format_]
    ajouter(type="intercalaire", num=num, titre=f"Wireframes {nom_format}", soustitre=f"{len(pages)} pages · {dim}")
    for p in pages:
        src = (
            WF
            / {"desktop": "02-wireframes-desktop", "tablet": "03-wireframes-tablet", "mobile": "04-wireframes-mobile"}[
                format_
            ]
            / Path(p["fichier"]).name
        )
        base = f"{format_}-{Path(p['fichier']).stem}"
        d = dict(
            type="wireframe",
            section=f"{num} — Wireframes {nom_format}",
            format=format_,
            titre=p["titre"],
            url=p["url"],
            objectif=OBJECTIFS.get(cle(p["fichier"]), ""),
            zones=[f"{z['z']} · {z['nom']}" for z in p["zones"]],
            mesures=f"{p['h1']} titre H1 · {p['liens']} liens · {p['champs']} champs · hauteur {p['hauteur']} px",
            source=str(src.relative_to(RACINE)),
        )
        if format_ == "mobile":
            (w, h), n, total = segments(src, PL / f"{base}-segments.png")
            d.update(image=f"planches/{base}-segments.png", iw=w, ih=h, segments=n, ecrans=total)
        else:
            hv = 900 if format_ == "desktop" else 1180
            w, h = planche_haute(src, hv, PL / f"{base}-haut.png")
            tw, th = vignette(src, 300, PL / f"{base}-entier.png")
            d.update(
                image=f"planches/{base}-haut.png", iw=w, ih=h, vignette=f"planches/{base}-entier.png", vw=tw, vh=th
            )
        ajouter(**d)

# 05 Composants
COMP_TEXTE = {
    "header-desktop": "Bandeau d'annonce, logo, navigation par catégorie, recherche, suivi, compte, panier.",
    "header-mobile": "Logo, compte, panier avec compteur, bouton de menu ; recherche dans le menu.",
    "footer": "Réassurance (livraison, Mobile Money, suivi, retours), coordonnées, trois colonnes de liens.",
    "menu-desktop": "Navigation horizontale par catégorie, alimentée par le catalogue.",
    "menu-mobile": "Menu déplié : recherche, catégories, liens de compte et de commande.",
    "boutons": "Bloc d'achat : choix de variante, quantité, ajout au panier, favori.",
    "card-produit": "Visuel, catégorie, nom, format, prix FCFA, ajout rapide ou choix du format, favori.",
    "formulaire": "Checkout en blocs numérotés : livraison, coordonnées, paiement, conditions.",
    "modale-filtres": "Feuille du bas (mobile) : filtres et tri, fermeture accessible.",
    "navigation-barre-achat": "Barre d'achat fixe en bas d'écran (mobile) : total et action principale.",
    "navigation-etapes": (
        "Étapes d'achat (1. Panier · 2. Livraison et paiement · 3. "
        "Suivi) en tête du panier et du checkout ; fil d'Ariane sur les fiches."
    ),
}
ajouter(
    type="intercalaire",
    num="05",
    titre="Composants wireframes",
    soustitre="Header · Footer · Menu · Boutons · Cards · Formulaires · Modales · Navigation",
)
comps = MESURES["composants"]
for i in range(0, len(comps), 2):
    lot = []
    for c in comps[i : i + 2]:
        n = Path(c["fichier"]).stem
        src = WF / "05-composants" / f"{n}.png"
        im = Image.open(src)
        if im.height > 1400:
            im.crop((0, 0, im.width, 1400)).save(PL / f"comp-{n}.png")
        else:
            im.save(PL / f"comp-{n}.png")
        w, h = Image.open(PL / f"comp-{n}.png").size
        lot.append(dict(titre=c["titre"], texte=COMP_TEXTE.get(n, ""), image=f"planches/comp-{n}.png", iw=w, ih=h))
    ajouter(type="composants", section="05 — Composants wireframes", titre="Composants", elements=lot)

# 06 Variantes
ajouter(type="intercalaire", num="06", titre="Variantes", soustitre="Trois structures de page d'accueil (ordinateur)")
VAR = [
    (
        "Variante 01 — Éditoriale (implémentée)",
        (
            "Ouverture en deux colonnes (récit + produit vedette), sélection de "
            "4 produits, univers, atouts. C'est la structure en ligne aujourd'hui."
        ),
    ),
    (
        "Variante 02 — Catalogue d'abord (proposition)",
        (
            "Grande recherche et puces de catégories en tête, meilleures ventes (8), "
            "bandeau promotion, nouveautés. Pour un public qui sait ce qu'il cherche."
        ),
    ),
    (
        "Variante 03 — Rituel et fidélité (proposition)",
        (
            "Visuel plein écran, coffrets et Box, conseils, programme "
            "PRIVILÈGE, avis. Pour pousser l'abonnement et la fidélité."
        ),
    ),
]
for i, (t, txt) in enumerate(VAR, 1):
    w, h = planche_haute(WF / f"06-variantes/variante-0{i}.png", 1100, PL / f"variante-0{i}-haut.png")
    tw, th = vignette(WF / f"06-variantes/variante-0{i}.png", 300, PL / f"variante-0{i}-entier.png")
    ajouter(
        type="variante",
        section="06 — Variantes",
        titre=t,
        texte=txt,
        image=f"planches/variante-0{i}-haut.png",
        iw=w,
        ih=h,
        vignette=f"planches/variante-0{i}-entier.png",
        vw=tw,
        vh=th,
    )
ajouter(
    type="tableau",
    section="06 — Variantes",
    titre="Comparaison des variantes",
    entetes=["Critère", "V01 Éditoriale", "V02 Catalogue", "V03 Rituel"],
    lignes=[
        ["Image de marque premium", "Forte", "Moyenne", "Très forte"],
        ["Accès rapide au produit", "Moyen (1 clic)", "Très rapide", "Moyen"],
        ["Mise en avant Box et fidélité", "Faible", "Faible", "Forte"],
        [
            "Poids sur mobile (3G)",
            "Léger (mesuré en laboratoire le 28/11/2026 : LCP 1,6 s à 390 px)",
            "Moyen (8 visuels)",
            "Lourd (visuel plein écran)",
        ],
        ["Effort de mise en œuvre", "Fait", "Faible (blocs existants)", "Moyen (nouveaux blocs)"],
        ["Recommandation", "Garder comme base", "Ajouter la recherche visible", "Réserver aux campagnes"],
    ],
    note=(
        "Évaluation qualitative ; seule la V01 est mesurée (performance du 28 "
        "novembre 2026). Aucune variante n'est validée par la direction à ce jour."
    ),
)

# 07 Tests structurels
pages = MESURES["pages"]
ajouter(
    type="intercalaire",
    num="07",
    titre="Tests structurels",
    soustitre="Mesurés automatiquement sur les 38 captures (Chromium)",
)
hier = []
for nom in ("01-accueil", "05-fiche-produit", "07-panier", "08-checkout"):
    p = next(x for x in pages if x["format"] == "desktop" and nom in x["fichier"])
    hier.append([p["titre"], " › ".join(("  " * (t["n"] - 1)) + f"H{t['n']} {t['t']}" for t in p["titres"][:7])])
ajouter(
    type="tableau",
    section="07 — Tests structurels",
    titre="Hiérarchie des titres (ordinateur)",
    entetes=["Page", "Titres H1 → H3 dans l'ordre de lecture"],
    lignes=hier,
)
ajouter(
    type="texte",
    section="07 — Tests structurels",
    titre="Navigation",
    points=[
        (
            "En-tête ordinateur : Boutique, Parfums d'Orient, Parfums, "
            "Brumes et colognes, Déodorants · recherche · suivi · compte · panier."
        ),
        "En-tête mobile : compte, panier avec compteur, bouton Menu (recherche et catégories dans le menu).",
        (
            "Parcours d'achat : Accueil → Fiche produit → Panier → Checkout (1 page, 3 "
            "blocs) → Prestataire Mobile Money → Suivi : 5 étapes, sans compte obligatoire."
        ),
        "Mobile : barre d'achat fixe en bas sur la fiche, le panier et le checkout ; filtres en feuille du bas.",
        "Repères présents sur les 38 captures : en-tête, navigation, contenu principal, pied de page.",
    ],
)
ajouter(
    type="tableau",
    section="07 — Tests structurels",
    titre="Contenus par page (ordinateur)",
    entetes=["Page", "Zones", "Liens", "Champs", "Hauteur"],
    lignes=[
        [p["titre"], str(len(p["zones"])), str(p["liens"]), str(p["champs"]), f"{p['hauteur']} px"]
        for p in pages
        if p["format"] == "desktop"
    ],
    petit=True,
)
total = len(pages)
ajouter(
    type="tableau",
    section="07 — Tests structurels",
    titre="Cohérence",
    entetes=["Contrôle", "Résultat sur 38 captures"],
    lignes=[
        ["Un seul titre H1 par page", f"{sum(p['h1'] == 1 for p in pages)}/{total}"],
        [
            "En-tête, navigation, contenu, pied de page présents",
            f"{sum(len(p['reperes']) == 4 for p in pages)}/{total}",
        ],
        ["Aucun défilement horizontal", f"{sum(p['debordement'] <= 0 for p in pages)}/{total}"],
        ["Même en-tête et même pied de page sur tous les gabarits", "Oui (gabarit commun)"],
        [
            "Cibles de moins de 24 px",
            "3 à 5 par page : liens de texte (bandeau, e-mail et téléphone du pied, fil d'Ariane)",
        ],
    ],
)
ajouter(
    type="tableau",
    section="07 — Tests structurels",
    titre="Corrections",
    entetes=["Constat", "Statut", "Correction"],
    lignes=[
        [
            "En-tête à 1 440 px : l'icône panier passe à la ligne (en-tête 200 px au lieu de 166 px)",
            "Constaté le 2/12, à corriger",
            (
                "Réduire l'espacement de la navigation ou passer la "
                "navigation sur une seconde ligne entre 1 280 et 1 500 px"
            ),
        ],
        [
            "Liens de 19 px : bandeau promotionnel, e-mail et téléphone du pied de page",
            "Proposé",
            "Hauteur minimale de 24 px (zone cliquable)",
        ],
        [
            "Styles en ligne bloqués par la sécurité (barres, graphiques)",
            "Corrigé (V7)",
            "Classes CSS, garde-fou automatique",
        ],
        ["Liens « Se connecter / Créer un compte » qui se chevauchaient à 320 px", "Corrigé (V7)", "Boutons séparés"],
        ["En-tête qui débordait avec le texte agrandi à 200 %", "Corrigé (V7)", "Passage à la ligne"],
    ],
)

# 08 Versions
ajouter(type="intercalaire", num="08", titre="Versions", soustitre="Historique de la structure")
ajouter(
    type="frise",
    section="08 — Versions",
    titre="Versions de la structure",
    etapes=[
        [
            "V01",
            "27/11/2026",
            "Charte Imperial Nocturne (Stitch V5)",
            "Accueil, catalogue, fiche, panier, paiement, suivi ; achat sans compte.",
        ],
        [
            "V02",
            "27/11/2026",
            "Complétude des interfaces (V6)",
            "Collections, aide, légal, états vides et erreurs, réglages.",
        ],
        [
            "V03",
            "28/11/2026",
            "Plateforme V7",
            "Comptes, favoris, avis, Box et coffrets, PRIVILÈGE, cartes cadeaux, messagerie, contenus, reçu.",
        ],
        [
            "Réf.",
            "02/12/2026",
            "Version de référence",
            "État en ligne en recette (V7) : référentiel d'audit. N'est pas la conception cible de la V1.",
        ],
    ],
    note=(
        "Ce dossier est un référentiel d'audit de la V7 existante. Il n'est pas la conception de la future V1 : "
        "les wireframes cibles (minimalistes) seront conçus au LOT 01, après les décisions du propriétaire."
    ),
)

# 09 Exports
ajouter(
    type="tableau",
    section="09 — Exports",
    titre="Exports",
    entetes=["Format", "Contenu", "Emplacement"],
    lignes=[
        ["PNG", "38 wireframes pleine page, 11 composants, 3 variantes", "docs/09-wireframes/02 à 06"],
        ["JPG", "Mêmes images, compressées pour le partage", "docs/09-wireframes/09-exports/jpg"],
        ["PDF", "Ce dossier, format paysage 16:9", "docs/09-wireframes/09-exports/pdf"],
        ["Présentation", "Ce dossier en PowerPoint modifiable", "docs/09-wireframes/09-exports/presentation"],
        ["Données", "Mesures structurelles (JSON)", "docs/09-wireframes/07-mesures-structurelles.json"],
    ],
)

(WF / "contenu.json").write_text(json.dumps({"date": DATE, "diapos": diapos}, ensure_ascii=False, indent=1))
print(len(diapos), "diapositives")
