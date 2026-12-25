"""C02 (V02) : polices — sources d'origine intactes, sous-ensembles reproductibles, noms réservés, budgets, couverture.

Sans fontTools ici (outil de construction seulement) : le manifeste écrit par `scripts/e02/polices/generer.py` fait foi,
et ses empreintes sont recalculées sur les fichiers réels."""

import csv
import hashlib
import math
import re
import string
from pathlib import Path

from django.conf import settings
from django.middleware.gzip import GZipMiddleware
from django.test import SimpleTestCase, TestCase
from django.utils.text import compress_string

from accounts.tests.outils import client_beauty, client_workshop

RACINE = Path(settings.BASE_DIR)
POLICES = RACINE / "static" / "fonts"
MANIFESTE = POLICES / "EMPREINTES_POLICES.csv"
# Ordre de la cascade de la boutique BEAUTY : ses originaux puis ses sous-ensembles (nb.css), puis l'accueil. La
# dernière déclaration est essayée la première ; l'original, déclaré avant, ne sert qu'aux caractères que le
# sous-ensemble n'a pas.
FEUILLES = [RACINE / "static" / "css" / n for n in ("nb.css", "nv4.css")]
# Feuilles des pages hors boutique : la partagée (sans police) et celles qui déclarent les seuls originaux.
ORIGINAUX_SEULS = ("nv-espaces", "nv-polices")
PARTAGEES = [RACINE / "static" / "css" / f"{n}.css" for n in ("nevarys", *ORIGINAUX_SEULS)]
# Exigence : lettres, chiffres, français, ponctuation d'interface, monnaie (FCFA, €) — écrite ici indépendamment du
# corpus du générateur.
PONCTUATION = " .,;:!?'’\"«»()-–—…·/%+&@_°€\u00a0\u202f"
COURANT = set(string.ascii_letters + string.digits + "àâçèéêëîïôùûüœÀÇÈÉÊÎÔŒ" + PONCTUATION)


def lignes():
    with MANIFESTE.open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter=";"))


def points(plage):
    """Points de code d'une plage unicode-range."""
    s = set()
    for morceau in filter(None, (m.strip()[2:] for m in plage.split(","))):
        debut, _, fin = morceau.partition("-")
        s.update(range(int(debut, 16), int(fin or debut, 16) + 1))
    return s


def blocs():
    """Corps des règles @font-face des trois feuilles, dans l'ordre de la cascade."""
    return [b for f in FEUILLES for b in re.findall(r"@font-face\s*\{([^}]*)\}", f.read_text(encoding="utf-8"))]


def champ(bloc, nom, defaut=""):
    trouve = re.search(nom + r"\s*:\s*([^;]+)", bloc)
    return trouve[1].strip() if trouve else defaut


def faces():
    """Déclarations @font-face des feuilles : (famille, graisse, style, fichier, plage)."""
    for bloc in blocs():
        yield (
            champ(bloc, "font-family").strip("\"'"),
            champ(bloc, "font-weight", "400"),
            champ(bloc, "font-style", "normal"),
            re.search(r"url\([\"']?\.\./fonts/([\w.-]+)", bloc)[1],
            champ(bloc, "unicode-range"),
        )


class PolicesTests(SimpleTestCase):
    def test_les_metriques_globales_sont_celles_de_la_source(self):
        # Chrome en déduit la largeur par défaut des champs de saisie (A06 : colonnes décalées sinon) ;
        # « gasp » et « prep » règlent le lissage sous Windows.
        for ligne in lignes():
            self.assertEqual(ligne["metriques_sortie"], ligne["metriques_source"], ligne["sortie"])

    def test_empreintes_des_sources_et_des_sorties(self):
        rangs = lignes()
        self.assertTrue(rangs)
        for r in rangs:
            for role in ("source", "sortie"):
                contenu = (POLICES / r[role]).read_bytes()
                self.assertEqual(hashlib.sha256(contenu).hexdigest(), r[f"sha256_{role}"], r[role])
        declares = {f[3] for f in faces()}
        produits = {r["sortie"] for r in rangs}
        self.assertLessEqual(produits, declares, "sous-ensemble produit mais jamais déclaré")
        self.assertEqual({f.name for f in POLICES.glob("nv-*.woff2")}, produits, "fichier nv- hors manifeste")

    def test_aucune_famille_reservee_sur_un_sous_ensemble(self):
        """OFL : « Playfair Display » est un nom réservé ; un sous-ensemble (version modifiée) ne le porte pas."""
        for r in lignes():
            for champ in ("sortie", "famille_interne", "famille_css"):
                self.assertNotRegex(r[champ], r"(?i)playfair", r["sortie"])
        for famille, _, _, fichier, _ in faces():
            self.assertNotEqual(famille, "Playfair Display", fichier)

    def test_faces_beauty_sous_60_ko(self):
        """B01 télécharge au plus ces huit fichiers ; l'en-tête HTTP de chacun est compté (0,5 Ko)."""
        titres = [(g, v) for g in ("affiche", "cormorant") for v in ("titres-400", "titres-400i")]
        b01 = {("manrope", "courant"), ("affiche", "500"), ("affiche", "500i"), ("cormorant", "500"), *titres}
        fichiers = {(r["groupe"], r["variante"]): POLICES / r["sortie"] for r in lignes()}
        self.assertLessEqual(b01, set(fichiers))
        total = sum(fichiers[c].stat().st_size + 512 for c in b01)
        self.assertLessEqual(total, 60 * 1024, f"{total / 1024:.1f} Ko")

    def test_b01_garde_une_marge_face_au_remplissage_du_laboratoire(self):
        """Le profil de mesure compresse aussi les polices (GZipMiddleware) et ajoute à chaque réponse 1 à
        max_random_bytes octets tirés au hasard. La somme des huit polices de l'accueil, en-têtes compris (450 octets
        au plus), reste sous 60 Kio jusqu'à trois écarts-types au-dessus du remplissage moyen."""
        noms = ["manrope-courant", "affiche-500", "affiche-500i", "affiche-titres-400", "affiche-titres-400i"]
        noms += ["cormorant-500", "cormorant-titres-400", "cormorant-titres-400i"]
        fichiers = [(RACINE / "static" / "fonts" / f"nv-{n}.woff2").read_bytes() for n in noms]
        n, m = len(fichiers), GZipMiddleware.max_random_bytes
        fixe = sum(len(compress_string(f)) + 450 for f in fichiers)
        remplissage = n * (m + 1) / 2 + 3 * math.sqrt(n * (m * m - 1) / 12)
        self.assertLessEqual(fixe + remplissage, 60 * 1024)

    def test_chaque_face_reduite_a_son_repli_complet(self):
        """Un caractère de l'original absent d'un sous-ensemble est servi par l'original, de même graisse et style,
        déclaré avant le sous-ensemble (celui-ci est essayé le premier)."""
        toutes = list(enumerate(faces()))
        reduites = [(i, f) for i, f in toutes if f[3].startswith("nv-") and not re.search("titres|signes", f[3])]
        self.assertEqual(len(reduites), 4, reduites)
        for rang, (famille, graisse, style, fichier, _) in reduites:
            origines = [(i, f) for i, f in toutes if not f[3].startswith("nv-")]
            replis = [(i, f) for i, f in origines if f[:3] == (famille, graisse, style)]
            self.assertEqual(len(replis), 1, fichier)
            avant, repli = replis[0]
            self.assertLess(avant, rang, fichier)
            if repli[4]:
                temoins = {ord(c) for c in "ABCabc012éàçœßøåñÿ€’«»"} - ({0x20AC} if "cormorant" in fichier else set())
                self.assertLessEqual(temoins, points(repli[4]), fichier)

    def test_faces_reduites_jamais_optional(self):
        """Une face réduite « optional » arrivée trop tard est abandonnée et le navigateur demande aussi l'original
        (mesuré sur B01 : 38 Ko de trop) : les faces réduites sont en « swap »."""
        for bloc in blocs():
            if "../fonts/nv-" in bloc:
                self.assertIn("font-display:swap", bloc.replace(" ", ""), bloc)

    def test_pas_de_telechargement_inutile_du_repli_courant(self):
        """L'espace fine insécable (prix en FCFA) et ⌘ manquent dans Manrope : le repli ne doit pas être demandé
        pour eux (il ne pourrait pas les afficher)."""
        repli = [f for f in faces() if f[0] == "Manrope" and f[1] == "200 800" and not f[3].startswith("nv-")]
        self.assertEqual(len(repli), 1)
        self.assertFalse({0x202F, 0x2318} & points(repli[0][4]))
        self.assertTrue(repli[0][4])

    def test_feuille_partagee_sans_face_propre_a_la_boutique(self):
        """WORKSHOP et AFFILIER ne paient pas les sous-ensembles de BEAUTY, Manrope compris.

        Les seuls originaux tenaient leur budget ; une face réduite arrivée tard leur faisait refaire la mise en page de
        tout le texte (W08, processeur ×4 : 218 à 251 ms de mise en page, 105 à 146 ms avec l'original seul)."""
        for partagee in PARTAGEES:
            self.assertNotIn("fonts/nv-", partagee.read_text(encoding="utf-8"), partagee.name)
        self.assertNotIn("@font-face", PARTAGEES[0].read_text(encoding="utf-8"))

    def test_caracteres_des_gabarits_couverts(self):
        """Les titres fixes servis par les familles « titres » sont entièrement couverts par leur sous-ensemble."""
        titres = {r["variante"] + "/" + r["groupe"]: set(r["texte"]) for r in lignes() if "titres" in r["variante"]}
        accueil = (RACINE / "storefront/templates/storefront/_accueil_contenu.html").read_text(encoding="utf-8")
        entete = (RACINE / "storefront/templates/storefront/base.html").read_text(encoding="utf-8")
        h2 = re.findall(r'class="nv4-h2[^"]*"[^>]*>(.*?)</h[23]>', accueil, re.S)
        self.assertGreaterEqual(len(h2), 6)
        html = "".join(h2)
        ecrits = "".join(re.findall(r'translate "([^"]+)"', html)) + re.sub(r"<[^>]+>|\{%.*?%\}", "", html)
        self.assertLessEqual(set(ecrits) - {"\n"}, titres["titres-400/cormorant"])
        self.assertLessEqual(set("Collection"), titres["titres-400i/cormorant"])
        self.assertIn('{% translate "Collection" %}', accueil)
        motif = r'class="nv4-hero__mot"[^>]*>([^<]+)<.*?translate "([^"]+)".*?translate "([^"]+)"'
        heros = re.search(motif, accueil, re.S)
        logo = re.search(r'class="nv4-logo"[^>]*>([^<]+)<span class="sr-only">([^{]+)\{% translate "([^"]+)"', entete)
        self.assertLessEqual(set(heros[1] + heros[2] + logo[1]), titres["titres-400/affiche"])
        nv4 = (RACINE / "static/css/nv4.css").read_text(encoding="utf-8")
        self.assertRegex(nv4, r"\.nv4-logo \.sr-only \{ font-family: system-ui; \}")  # texte masqué : sans police
        self.assertLessEqual(set(heros[3]), titres["titres-400i/affiche"])

    def test_courant_couvre_le_francais_et_la_monnaie(self):
        """Manrope : le fichier courant et son fichier de signes rares se complètent."""
        courants = [r for r in lignes() if r["groupe"] == "manrope"]
        self.assertEqual(len(courants), 2)
        couverts = set("".join(r["texte"] + r["absents_source"] for r in courants))
        self.assertEqual(COURANT - couverts, set())
        # « … » : les noms longs sont tronqués (text-overflow: ellipsis), ce qui demande le signe à la police.
        noms = set(string.ascii_letters + string.digits + "àâçèéêëîïôùûœÉ '’-&.,()…")
        for r in lignes():
            if r["variante"] in ("500", "500i"):
                self.assertEqual(noms - set(r["texte"]) - set(r["absents_source"]), set(), r["sortie"])


def feuilles_liees(html):
    """Feuilles de style du projet liées par la page (hors <noscript>), sans l'empreinte de collecte."""
    html = re.sub(r"<noscript>.*?</noscript>", "", html, flags=re.S)
    motif = r'<link rel="stylesheet" href="[^"]*/css/([a-z0-9-]+)(?:\.[0-9a-f]{12})?\.css"'
    return re.findall(motif, html)


def faces_de(feuille):
    """(famille, fichier) de chaque @font-face d'une feuille."""
    texte = (RACINE / "static" / "css" / f"{feuille}.css").read_text(encoding="utf-8")
    for bloc in re.findall(r"@font-face\s*\{([^}]*)\}", texte):
        yield champ(bloc, "font-family").strip("\"'"), re.search(r"url\([\"']?\.\./fonts/([\w.-]+)", bloc)[1]


class ArriveeDesPolicesTests(TestCase):
    """R-157 : le navigateur peut mettre la page en page avant que toutes ses feuilles soient arrivées (évènement de
    saisie ou de focus pendant le chargement). Il demande alors la police complète d'une famille dont la face réduite
    est déclarée dans une feuille pas encore là. Une famille réduite doit donc arriver d'un bloc, avec ses replis."""

    PAGES = (
        (client_beauty, "/"),
        (client_beauty, "/boutique/"),
        (client_beauty, "/affilies/"),
        (client_workshop, "/comptes/connexion/"),
    )

    def test_une_famille_reduite_arrive_d_une_seule_feuille(self):
        for client, adresse in self.PAGES:
            with self.subTest(adresse=adresse):
                feuilles = feuilles_liees(client().get(adresse).content.decode("utf-8"))
                lieux, reduites = {}, set()
                for feuille in feuilles:
                    for famille, fichier in faces_de(feuille):
                        lieux.setdefault(famille, set()).add(feuille)
                        if fichier.startswith("nv-"):
                            reduites.add(famille)
                self.assertIn("Manrope", lieux, feuilles)
                for famille in sorted(reduites):
                    self.assertEqual(len(lieux[famille]), 1, f"{famille} répartie sur {sorted(lieux[famille])}")

    def test_une_page_recoit_un_seul_exemplaire_de_chaque_original(self):
        for client, adresse in self.PAGES:
            with self.subTest(adresse=adresse):
                feuilles = feuilles_liees(client().get(adresse).content.decode("utf-8"))
                declares = [x for x in feuilles if any(not n.startswith("nv-") for _, n in faces_de(x))]
                self.assertEqual(len(declares), 1, f"originaux déclarés par {declares}")

    def test_chaque_page_garde_les_memes_replis_complets(self):
        """Boutique ou non, les originaux déclarés sont les mêmes (aucun caractère rare ne perd son repli)."""
        originaux = {}
        for client, adresse in self.PAGES:
            feuilles = feuilles_liees(client().get(adresse).content.decode("utf-8"))
            originaux[adresse] = {(f, n) for x in feuilles for f, n in faces_de(x) if not n.startswith("nv-")}
        self.assertEqual(len({frozenset(v) for v in originaux.values()}), 1, originaux)
        self.assertIn(("Manrope", "manrope-latin-wght.woff2"), originaux["/boutique/"])

    def test_tout_gabarit_hors_boutique_lie_une_feuille_d_originaux(self):
        """Gabarits de base (dont erreurs et paiement simulé, hors tête commune) : aucun ne reste sans police."""
        liens = tuple(f"'css/{n}.css'" for n in ORIGINAUX_SEULS)
        bases = []
        for gabarit in RACINE.glob("**/templates/**/*.html"):
            source = gabarit.read_text(encoding="utf-8")
            commun = '{% include "includes/tete.html" %}' in source
            if commun or "'css/nevarys.css'" in source and "includes/tete.html" not in str(gabarit):
                bases.append(gabarit)
                self.assertTrue(any(x in source for x in liens), f"{gabarit.relative_to(RACINE)} : aucune police")
        self.assertGreaterEqual(len(bases), 7, bases)


class PrechargementTests(TestCase):
    def test_chaque_plateforme_precharge_la_police_qu_elle_declare(self):
        """Une police préchargée mais non déclarée serait téléchargée pour rien."""
        cas = (
            (client_beauty(), "/boutique/", "nv-manrope-courant", "manrope-latin-wght"),
            (client_beauty(), "/affilies/", "manrope-latin-wght", "nv-manrope-courant"),
            (client_workshop(), "/comptes/connexion/", "manrope-latin-wght", "nv-manrope-courant"),
        )
        for client, adresse, attendue, exclue in cas:
            with self.subTest(adresse=adresse):
                page = client.get(adresse).content.decode("utf-8")
                motif = r'<link rel="preload" href="[^"]*/fonts/([a-z0-9-]+)(?:\.[0-9a-f]{12})?\.woff2"'
                prechargees = set(re.findall(motif, page))
                self.assertIn(attendue, prechargees)
                self.assertNotIn(exclue, prechargees)
