"""C02 (V02) : génère les sous-ensembles WOFF2, leur manifeste et les déclarations @font-face.

    <venv isolé>/bin/python scripts/e02/polices/generer.py            # écrit
    <venv isolé>/bin/python scripts/e02/polices/generer.py --verifier # échoue si le dépôt diffère

Les fichiers d'origine de static/fonts/ ne sont jamais modifiés ; ils restent déclarés comme repli complet.
Sortie reproductible : versions épinglées (requirements.txt), horodatage de la police conservé."""

import csv
import hashlib
import io
import re
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.ttLib.woff2 import WOFF2FlavorData
from fontTools.varLib import instancer

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus  # noqa: E402

RACINE = Path(__file__).resolve().parents[3]
POLICES = RACINE / "static" / "fonts"
# Boutique BEAUTY : les originaux puis les faces réduites, Manrope compris ; titres fixes de l'accueil. Hors boutique,
# originaux seuls : WORKSHOP et AFFILIER tiennent leur budget ainsi (une face réduite de plus, demandée en cours de
# rendu, leur faisait refaire la mise en page de tout le texte).
# R-157 : une famille arrive d'un seul bloc, jamais répartie entre deux feuilles. Le navigateur peut mettre la page en
# page avant que toutes soient là (saisie ou focus pendant le chargement) ; avec les originaux dans la feuille partagée
# (nevarys.css), la boutique les demandait en plus de ses faces réduites. Les originaux vont donc dans une feuille que
# les espaces chargent déjà (WORKSHOP et AFFILIER : nv-espaces), sans requête de plus : W08 n'avait pas la marge d'un
# fichier séparé. Connexion et pages autonomes (erreurs, paiement simulé, catalogue des composants) : nv-polices.
ORIGINAUX_SEULS = ("nv-espaces", "nv-polices")
FEUILLES = {n: RACINE / "static" / "css" / f"{n}.css" for n in (*ORIGINAUX_SEULS, "nb", "nv4")}
DEBUT, FIN = "/* polices:debut — généré par scripts/e02/polices/generer.py */\n", "/* polices:fin */\n"
MANROPE = "manrope-latin-wght.woff2"
PF, PFI = "playfair-display-latin-wght.woff2", "playfair-display-latin-wght-italic.woff2"
CG = "cormorant-garamond-latin-{}.woff2"
# Fonctions OpenType conservées : crénage et ligatures appliqués par défaut, chiffres alignés ; tabulaires où le
# site les demande. Écartées, sans effet sur le rendu en français ou en anglais : locl (turc, néerlandais…), ccmp,
# mark et mkmk (aucun signe combinant dans ces sous-ensembles : le repli complet les sert), frac, numr, dnom, pnum
# (jamais activées par les feuilles du site).
FONCTIONS = ["kern", "liga", "clig", "calt", "rlig", "lnum"]
AVEC_TABULAIRES = {("manrope", "courant"), ("manrope", "courant-signes")}
# Noms conservés dans chaque fichier : copyright, famille, style, nom complet, PostScript, adresse de la licence.
NOMS_GARDES = [0, 1, 2, 4, 6, 14]

# Sous-ensembles limités à ce que les 24 écrans emploient : Manrope (toutes graisses), Playfair 500 (noms et titres),
# Cormorant 500 (rubriques) et les titres fixes de l'accueil. Les autres graisses gardent leurs fichiers d'origine.
# groupe, variante, source, axe de graisse (None : fichier déjà statique), famille CSS, graisse CSS, style,
# nom interne court, feuille qui le déclare
SORTIES = [
    ("manrope", "courant", MANROPE, (200, 800), "Manrope", "200 800", "normal", "NVM", "nb"),
    ("manrope", "courant-signes", MANROPE, (200, 800), "Manrope", "200 800", "normal", "NVM", "nb"),
    ("affiche", "500", PF, 500, "NV Affiche", "500", "normal", "NVA", "nb"),
    ("affiche", "500i", PFI, 500, "NV Affiche", "500", "italic", "NVA", "nb"),
    ("affiche", "500i-signes", PFI, 500, "NV Affiche", "500", "italic", "NVA", "nb"),
    ("cormorant", "500", CG.format("500-normal"), None, "Cormorant Garamond", "500", "normal", "NVC", "nb"),
    ("affiche", "titres-400", PF, 400, "NV Titres", "400", "normal", "NVT", "nv4"),
    ("affiche", "titres-400i", PFI, 400, "NV Titres", "400", "italic", "NVT", "nv4"),
    ("cormorant", "titres-400", CG.format("400-normal"), None, "NV Titres CG", "400", "normal", "NVT", "nv4"),
    ("cormorant", "titres-400i", CG.format("400-italic"), None, "NV Titres CG", "400", "italic", "NVT", "nv4"),
]
# Fichiers d'origine, déclarés en repli. Les graisses du Playfair sont disjointes pour que la face
# réduite de 500 s'ajoute à son original (mêmes descripteurs, déclarée après : essayée la première).
ORIGINAUX = [
    ("NV Affiche", source, graisse, style)
    for source, style in ((PF, "normal"), (PFI, "italic"))
    for graisse in ("400", "500", "501 900")
] + [
    ("Cormorant Garamond", CG.format(n), g, s)
    for g, s, n in (
        ("300", "normal", "300-normal"),
        ("400", "normal", "400-normal"),
        ("400", "italic", "400-italic"),
        ("500", "normal", "500-normal"),
        ("500", "italic", "500-italic"),
        ("600", "normal", "600-normal"),
        ("600", "italic", "600-italic"),
        ("700", "normal", "700-normal"),
    )
]
# Affichage des polices : inchangé par famille et style (R-60 : « optional » pour le Playfair droit).
# Les titres de l'accueil sont préchargés (2,4 Ko) : leur repli est une police système, qui ne déclenche aucun autre
# téléchargement, et la police de marque s'affiche toujours.
AFFICHAGE = {("NV Affiche", "normal"): "optional"}


# Métriques globales : le navigateur s'en sert hors du dessin des lettres (largeur par défaut des champs).
METRIQUES = [
    ("OS/2", "xAvgCharWidth"),
    ("hhea", "advanceWidthMax"),
    ("hhea", "minLeftSideBearing"),
    ("hhea", "minRightSideBearing"),
    ("hhea", "xMaxExtent"),
    ("head", "xMin"),
    ("head", "yMin"),
    ("head", "xMax"),
    ("head", "yMax"),
]


def metriques(police):
    """Métriques globales, puis tables de lissage présentes (lues par Windows)."""
    valeurs = [str(getattr(police[table], nom)) for table, nom in METRIQUES]
    return " ".join(valeurs + [t for t in ("gasp", "prep") if t in police])


def sha(octets):
    return hashlib.sha256(octets).hexdigest()


def renommer(police, famille, style, graisse):
    """Nom interne court pour chaque version modifiée : obligatoire pour Playfair Display (nom réservé par l'OFL),
    et il allège aussi les autres fichiers. Le copyright et l'adresse de la licence restent dans le fichier."""
    nom = police["name"]
    sous = graisse.split()[0] + ("i" if style == "italic" else "")
    ps = f"{famille}-{sous}"
    for rang in (1, 2, 3, 4, 6, 16, 17, 18, 21, 22, 25):
        nom.removeNames(nameID=rang)
    for rang, valeur in ((1, famille), (2, sous), (4, ps), (6, ps)):
        nom.setName(valeur, rang, 3, 1, 0x409)


def fabriquer(source, axe, texte, famille_interne, style, graisse, tabulaires=False):
    police = TTFont(POLICES / source, recalcTimestamp=False)
    if axe is not None:
        instancer.instantiateVariableFont(police, {"wght": axe}, inplace=True)
        tampon = io.BytesIO()
        police.flavor = None
        police.save(tampon)
        tampon.seek(0)
        police = TTFont(tampon, recalcTimestamp=False)
    # Les instances nommées d'une police variable ne servent qu'aux menus des logiciels de mise en page : le CSS
    # choisit la graisse sur l'axe. Sans elles (et leurs noms), l'accueil garde une marge sous 60 Kio (R-141).
    if "fvar" in police:
        police["fvar"].instances = []
    options = subset.Options()
    options.layout_features = FONCTIONS + (["tnum"] if tabulaires else [])
    options.hinting = True  # aucun glyphe instruit dans les sources : ne garde que « prep »
    options.name_IDs = NOMS_GARDES
    # HVAR est facultative pour des contours TrueType (les chasses variables sont aussi dans gvar).
    options.drop_tables += ["DSIG", "FFTM", "meta", "HVAR"] + ([] if isinstance(axe, tuple) else ["STAT"])
    options.recalc_timestamp = False
    taille = subset.Subsetter(options)
    taille.populate(text=texte)
    taille.subset(police)
    renommer(police, famille_interne, style, graisse)
    origine = TTFont(POLICES / source)
    for table, nom in METRIQUES:
        setattr(police[table], nom, getattr(origine[table], nom))
    police.recalcBBoxes = False  # sinon fontTools les recalcule sur les seuls glyphes gardés
    police.flavor = "woff2"
    police.flavorData = WOFF2FlavorData(transformedTables={"glyf", "loca", "hmtx"})  # transformations sans perte
    tampon = io.BytesIO()
    police.save(tampon)
    return tampon.getvalue(), {chr(c) for c in police.getBestCmap()}


def plage_sauf(caracteres):
    """unicode-range couvrant tout l'Unicode sauf ces caractères."""
    debut, morceaux = 0, []
    for c in sorted(map(ord, caracteres)):
        if c > debut:
            morceaux.append(f"U+{debut:X}-{c - 1:X}")
        debut = c + 1
    return ",".join(morceaux + [f"U+{debut:X}-10FFFF"])


def plage(caracteres):
    """unicode-range compact : suites de points de code consécutifs."""
    suites = []
    for c in sorted(o for o in map(ord, caracteres) if o >= 0x20):  # sans caractères de contrôle
        if suites and c == suites[-1][1] + 1:
            suites[-1][1] = c
        else:
            suites.append([c, c])
    return ",".join(f"U+{a:X}" if a == b else f"U+{a:X}-{b:X}" for a, b in suites)


def face(famille, fichier, graisse, style, unicodes=""):
    # « optional » pour le Playfair droit d'origine seul (R-60). Une face réduite reste en « swap » : en « optional »,
    # arrivée trop tard, elle ferait demander aussi l'original déclaré avant elle.
    affichage = "swap" if fichier.startswith("nv-") else AFFICHAGE.get((famille, style), "swap")
    suite = f";unicode-range:{unicodes}" if unicodes else ""
    italique = ";font-style:italic" if style == "italic" else ""  # « normal » est la valeur par défaut
    return (
        f'@font-face{{font-family:"{famille}";src:url("../fonts/{fichier}");'
        f"font-weight:{graisse}{italique};font-display:{affichage}{suite}}}\n"
    )


def produire():
    fichiers, rangs, css = {}, [], {nom: [] for nom in FEUILLES}
    # Repli de Manrope, déclaré avant ses sous-ensembles : demandé seulement pour un caractère qu'ils n'ont pas.
    replis = [face("Manrope", MANROPE, "200 800", "normal", plage_sauf(corpus.ABSENTS_CONNUS))]
    replis += [face(famille, source, graisse, style) for famille, source, graisse, style in ORIGINAUX]
    for feuille in ORIGINAUX_SEULS:
        css[feuille] += replis
    css["nb"] += replis  # avant les faces réduites : celles-ci, déclarées après, sont essayées les premières
    for groupe, variante, source, axe, famille, graisse, style, interne, feuille in SORTIES:
        voulu = corpus.texte(groupe, variante)
        octets, presents = fabriquer(source, axe, voulu, interne, style, graisse, (groupe, variante) in AVEC_TABULAIRES)
        sortie = f"nv-{groupe}-{variante}.woff2"
        fichiers[sortie] = octets
        rangs.append(
            {
                "groupe": groupe,
                "variante": variante,
                "source": source,
                "sha256_source": sha((POLICES / source).read_bytes()),
                "sortie": sortie,
                "sha256_sortie": sha(octets),
                "octets": len(octets),
                "famille_interne": interne,
                "famille_css": famille,
                "graisse": graisse,
                "style": style,
                "texte": "".join(sorted(presents)),
                "absents_source": "".join(sorted(set(voulu) - presents)),
                "metriques_source": metriques(TTFont(POLICES / source)),
                "metriques_sortie": metriques(TTFont(io.BytesIO(octets))),
            }
        )
        # Seuls les fichiers de signes ont une plage : ils ne sont demandés que si une page les emploie.
        unicodes = plage(presents) if variante.endswith("-signes") else ""
        css[feuille].append(face(famille, sortie, graisse, style, unicodes))
    manifeste = io.StringIO()
    ecrivain = csv.DictWriter(manifeste, fieldnames=list(rangs[0]), delimiter=";", lineterminator="\n")
    ecrivain.writeheader()
    ecrivain.writerows(rangs)
    fichiers["EMPREINTES_POLICES.csv"] = manifeste.getvalue().encode()
    bloc = re.compile(re.escape(DEBUT) + ".*?" + re.escape(FIN), re.S)
    feuilles = {}
    for nom, faces in css.items():
        chemin = FEUILLES[nom]
        avant = chemin.read_text(encoding="utf-8")
        if not bloc.search(avant):
            raise SystemExit(f"repères de génération absents de {chemin.name}")
        feuilles[chemin] = bloc.sub(lambda _m, f=faces: DEBUT + "".join(f) + FIN, avant)
    return fichiers, feuilles


def main():
    verifier = "--verifier" in sys.argv[1:]
    fichiers, feuilles = produire()
    ecarts = [n for n, o in fichiers.items() if not (POLICES / n).exists() or (POLICES / n).read_bytes() != o]
    ecarts += [c.name for c, texte in feuilles.items() if c.read_text(encoding="utf-8") != texte]
    ecarts += [f.name for f in POLICES.glob("nv-*.woff2") if f.name not in fichiers]
    if verifier:
        print("identique" if not ecarts else f"ÉCARTS : {ecarts}")
        raise SystemExit(bool(ecarts))
    for nom, octets in fichiers.items():
        (POLICES / nom).write_bytes(octets)
    for chemin, texte in feuilles.items():
        chemin.write_text(texte, encoding="utf-8")
    for f in POLICES.glob("nv-*.woff2"):
        if f.name not in fichiers:
            f.unlink()
    for nom, octets in fichiers.items():
        print(f"{nom:36s} {len(octets) / 1024:6.1f} Ko")


if __name__ == "__main__":
    main()
