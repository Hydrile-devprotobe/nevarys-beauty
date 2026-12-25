"""E02-D : jetons de design et de mouvement, composants communs, feuilles allégées."""

import csv
import json
import math
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings

from core.composants import REGISTRE
from core.stockage import alleger
from scripts.jetons import fiches, generer

RACINE = Path(settings.BASE_DIR)
CSS = RACINE / "static" / "css"


def rgb(couleur):
    if couleur.startswith("#"):
        return (*(int(couleur[i : i + 2], 16) for i in (1, 3, 5)), 1.0)
    r, g, b, a = re.fullmatch(r"rgba\((\d+), ?(\d+), ?(\d+), ?([\d.]+)\)", couleur).groups()
    return int(r), int(g), int(b), float(a)


def poser(dessus, dessous):
    """Couleur résultante d'un texte, filet ou teinte, transparence comprise, sur un fond opaque."""
    *c, a = rgb(dessus)
    return tuple(a * x + (1 - a) * y for x, y in zip(c, dessous, strict=True))


def luminance(c):
    v = [x / 255 / 12.92 if x / 255 <= 0.04045 else ((x / 255 + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def contraste(texte, fond):
    fond = rgb(fond)[:3]
    a, b = sorted((luminance(poser(texte, fond)), luminance(fond)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def oklab(couleur):
    r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in (x / 255 for x in rgb(couleur)[:3]))
    cones = (
        0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b,
        0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b,
        0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b,
    )
    x, y, z = (v ** (1 / 3) for v in cones)
    return (
        0.2104542553 * x + 0.7936177850 * y - 0.0040720468 * z,
        1.9779984951 * x - 2.4285922050 * y + 0.4505937099 * z,
        0.0259040371 * x + 0.7827717662 * y - 0.8086757660 * z,
    )


def themes():
    """(thème, plateforme) -> jetons sémantiques résolus en couleurs littérales, comme le navigateur les voit."""
    d, t = generer.design(), generer.lire("themes.json")
    table = d["primitive"] | d["semantic"]
    for nom in t["plateformes"]:
        yield ("imperial", nom), d["semantic"] | t["imperial"]["commun"] | t["imperial"][nom]
        quiet = generer.quiet_commun(d, t) | generer.quiet_plateforme(d, t, nom)
        yield ("quiet", nom), {k: generer.resoudre(v, table) for k, v in quiet.items()}


FONDS = ("surface-page", "surface-raised", "surface-overlay", "panel-from", "panel-to")
TEXTES = ("text-primary", "text-secondary", "text-muted", "text-accent", "action-secondary-fg")
STATUTS = ("status-success", "status-error", "status-warning", "status-info")
TONS = ("tone-or", "tone-violet", "tone-magenta", "tone-bleu", "tone-vert", "tone-rouge")


def paires():
    """Toutes les paires vérifiées : (thème, plateforme, premier plan, fond, rapport, seuil)."""
    for (theme, plateforme), j in themes():
        for f in FONDS:
            for t in TEXTES + STATUTS:
                yield theme, plateforme, t, f, contraste(j[t], j[f]), 4.5
            for t in TONS + ("border-focus",):
                yield theme, plateforme, t, f, contraste(j[t], j[f]), 3.0
        for f in ("surface-page", "surface-raised"):  # un champ repose sur ces deux fonds
            yield theme, plateforme, "border-strong", f, contraste(j["border-strong"], j[f]), 3.0
        for f in ("action-primary-bg", "action-shine-from", "action-shine-to"):
            yield theme, plateforme, "action-primary-fg", f, contraste(j["action-primary-fg"], j[f]), 4.5
        yield (
            theme,
            plateforme,
            "text-on-inverse",
            "surface-inverse",
            contraste(j["text-on-inverse"], j["surface-inverse"]),
            4.5,
        )


class SourcesTests(SimpleTestCase):
    def test_172_feuilles_design_et_61_jetons_mouvement(self):
        self.assertEqual(
            {k: len(v) for k, v in generer.design().items()},
            {"primitive": 87, "semantic": 43, "component": 26, "themes": 16},
        )
        self.assertEqual(sum(len(v) for v in generer.design().values()), 172)
        self.assertEqual(len(generer.mouvement()), 61)

    def test_generation_idempotente_et_sans_derive(self):
        self.assertEqual((generer.generer_css(), generer.generer_ts()), (generer.generer_css(), generer.generer_ts()))
        self.assertEqual(
            generer.CIBLE_CSS.read_text(encoding="utf-8"), generer.generer_css(), "relancer scripts/jetons/generer.py"
        )
        self.assertEqual(
            generer.CIBLE_TS.read_text(encoding="utf-8"), generer.generer_ts(), "relancer scripts/jetons/generer.py"
        )

    def test_deux_espaces_separes_et_tout_est_emis(self):
        css = generer.generer_css()
        for nom in generer.mouvement():
            self.assertIn(f"--nvm-{nom}:", css)
        d = generer.design()
        for nom in [*d["primitive"], *d["semantic"], *d["component"]]:
            (self.assertNotIn if nom in generer.DOCUMENTAIRES else self.assertIn)(f"--nv-{nom}:", css)
        # Aucun jeton de design ne renvoie à l'espace mouvement, ni l'inverse.
        for espace, autre in (("nv", "nvm"), ("nvm", "nv")):
            for valeur in re.findall(rf"--{espace}-[\w-]+:([^;]+);", css):
                self.assertNotIn(f"var(--{autre}-", valeur)

    def test_references_toutes_definies(self):
        definis = set(re.findall(r"(--nvm?-[\w-]+):", generer.generer_css())) | {"--nv-min"}
        for f in ("nv-jetons.css", "nv-composants.css", "nv-catalogue.css"):
            utilises = set(re.findall(r"var\((--nvm?-[\w-]+)", (CSS / f).read_text(encoding="utf-8")))
            self.assertEqual(utilises - definis, set(), f)

    def test_imperial_reste_le_defaut(self):
        self.assertEqual(generer.lire("themes.json")["defaut"], "imperial")
        racine = generer.generer_css().split("\n")[1]
        self.assertIn("--nv-surface-page:#120A18;", racine)
        self.assertIn("--nv-action-primary-bg:#E6C477;", racine)

    def test_valeurs_mobiles_identiques_au_web(self):
        web = (CSS / "nevarys.css").read_text(encoding="utf-8")
        mobile = generer.lire("themes.json")["couleurs-mobile"]
        for cle, variable in {
            "nocturne": "nocturne",
            "card": "carte",
            "imperial": "imperial",
            "plum": "prune",
            "gold": "or",
            "magenta": "magenta",
        }.items():
            self.assertRegex(web, rf"--nx-{variable}: {mobile[cle]};")
        theme = (RACINE / "mobile/src/theme.tsx").read_text(encoding="utf-8")
        self.assertIn("from './jetons'", theme)


class ContrastesTests(SimpleTestCase):
    def test_anneau_du_theme_cible_voisins_distincts(self):
        """R-138 : segments voisins à au moins 15 (ΔE OKLab) et à 3:1 des fonds, avec 2 à 5 parts."""
        css = generer.CIBLE_QUIET.read_text(encoding="utf-8")
        jetons = dict(re.findall(r"(--nv-[\w-]+):([^;}]+)", css))

        def teinte(ton):
            regle = re.search(rf'\.nv-anneau \[data-ton="{ton}"\]\{{--ton:var\((--nv-[\w-]+)\)', css)
            valeur = jetons[regle[1] if regle else f"--nv-tone-{ton}"]
            while valeur.startswith("var("):
                valeur = jetons[valeur[4:-1]]
            return valeur

        a, b, c, d, e = (teinte(t) for t in ("violet", "or", "magenta", "bleu", "vert"))
        for x, y in ((a, b), (b, c), (c, a), (c, d), (d, a), (d, e), (e, a)):
            self.assertGreaterEqual(100 * math.dist(oklab(x), oklab(y)), 15, f"{x} / {y}")
        for (theme, plateforme), j in themes():
            if theme == "quiet":
                for x in (a, b, c, d, e):
                    for fond in ("surface-page", "surface-raised", "panel-from"):
                        self.assertGreaterEqual(contraste(x, j[fond]), 3, f"{plateforme} {x} sur {fond}")

    def test_toutes_les_paires(self):
        faibles = [f"{t}/{p} {a} sur {f} : {r:.2f} < {s}" for t, p, a, f, r, s in paires() if r < s]
        self.assertEqual(faibles, [])
        self.assertGreater(len(list(paires())), 600)

    def test_calcul_connu(self):
        self.assertAlmostEqual(contraste("#FFFFFF", "#000000"), 21.0, places=2)
        self.assertAlmostEqual(contraste("#777777", "#FFFFFF"), 4.48, places=2)


class FeuillesTests(SimpleTestCase):
    def test_composants_sans_couleur_ni_duree_litterale(self):
        css = re.sub(r"/\*.*?\*/", "", (CSS / "nv-composants.css").read_text(encoding="utf-8"), flags=re.S)
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", css), [])
        self.assertEqual(re.findall(r"\b\d*\.?\d+m?s\b", css), [])

    def test_police_declaree_une_seule_fois(self):
        """Une même face (famille, graisse, style, fichier) n'est déclarée qu'une fois par feuille (C02 : un fichier
        d'origine sert de repli à plusieurs graisses), et seules les feuilles prévues en déclarent. Depuis R-157, les
        originaux sont recopiés par le générateur dans la feuille que chaque famille de pages charge déjà ; qu'une page
        n'en reçoive qu'un exemplaire est vérifié par test_polices."""
        feuilles = {}
        for f in CSS.glob("*.css"):
            for bloc in re.findall(r"@font-face\s*\{([^}]*)\}", f.read_text(encoding="utf-8")):
                champs = dict(
                    (c.split(":", 1)[0].strip(), c.split(":", 1)[1].strip()) for c in bloc.split(";") if ":" in c
                )
                face = tuple(champs.get(n, "") for n in ("font-family", "font-weight", "font-style", "src"))
                feuilles.setdefault(f.name, []).append(face)
        self.assertEqual(set(feuilles), {"nb.css", "nv4.css", "nv-espaces.css", "nv-polices.css"})
        for nom, faces in feuilles.items():
            self.assertEqual(len(faces), len(set(faces)), nom)
        self.assertEqual(feuilles["nv-espaces.css"], feuilles["nv-polices.css"])
        self.assertLessEqual(set(feuilles["nv-polices.css"]), set(feuilles["nb.css"]))

    def test_allegement_conserve_chaines_et_calculs(self):
        source = (
            """/* à retirer */ a::after { content: "/* gardé */  ; {"; width: calc(100% - 24px); }\n"""
            """.a  .b > c , .d{ color: red ; background:url( "x y.png" ) }"""
        )
        attendu = (
            """a::after{content:"/* gardé */  ; {";width:calc(100% - 24px)}"""
            """.a .b > c ,.d{color:red;background:url( "x y.png" )}"""
        )
        self.assertEqual(alleger(source), attendu)
        for f in CSS.glob("*.css"):
            css = f.read_text(encoding="utf-8")
            self.assertEqual(alleger(alleger(css)), alleger(css), f.name)

    def test_allegement_des_valeurs_sans_changer_le_sens(self):
        """C02 : couleurs hexadécimales en minuscules et zéros de tête ôtés dans les seules déclarations ; sélecteurs
        d'identifiant, chaînes et url() inchangés."""
        source = (
            "#Contenu > .a ~ .b { color: #E6C477; margin: 0.5em -0.25em 10.5px; }\n"
            ".d { width: calc(100% - 0.5px) !important; }\n"
            '@media (min-width: 600px) { .c::after { content: "0.5 > #ABC"; background: url(#Grad); } }'
        )
        self.assertEqual(
            alleger(source),
            "#Contenu > .a ~ .b{color:#e6c477;margin:.5em -.25em 10.5px}.d{width:calc(100% - .5px)!important}"
            '@media (min-width:600px){.c::after{content:"0.5 > #ABC";background:url(#Grad)}}',
        )
        self.assertEqual(alleger(alleger(source)), alleger(source))

    def test_collecte_reelle_allegee_et_complete(self):
        """La collecte de production livre des feuilles allégées, aux mêmes empreintes d'une fois sur l'autre."""
        manifestes = []
        for _ in range(2):
            with TemporaryDirectory() as dossier:
                stockages = {**settings.STORAGES, "staticfiles": {"BACKEND": "core.stockage.StatiquesAllegees"}}
                with override_settings(STATIC_ROOT=dossier, STORAGES=stockages):
                    call_command("collectstatic", interactive=False, verbosity=0)
                manifeste = json.loads((Path(dossier) / "staticfiles.json").read_text(encoding="utf-8"))["paths"]
                livree = (Path(dossier) / manifeste["css/nevarys.css"]).read_text(encoding="utf-8")
                self.assertTrue((Path(dossier) / (manifeste["css/nevarys.css"] + ".gz")).exists())
                polices = (Path(dossier) / manifeste["css/nv-polices.css"]).read_text(encoding="utf-8")
                manifestes.append(manifeste)
        self.assertEqual(*manifestes)
        source = (CSS / "nevarys.css").read_text(encoding="utf-8")
        self.assertNotIn("/*", livree)
        self.assertLess(len(livree), 0.85 * len(source))
        self.assertRegex(polices, r'url\("\.\./fonts/manrope-latin-wght\.[0-9a-f]{12}\.woff2"\)')
        self.assertEqual(livree.count("{"), re.sub(r"/\*.*?\*/", "", source, flags=re.S).count("{"))


@override_settings(NEVARYS_CATALOGUE_COMPOSANTS=True)
class CatalogueTests(SimpleTestCase):
    databases = {"default"}

    def page(self, suite=""):
        return self.client.get("/composants/" + suite, HTTP_HOST="beauty.localhost")

    def test_33_composants_et_leurs_etats(self):
        html = self.page().content.decode()
        self.assertEqual(len(REGISTRE), 33)
        self.assertEqual(len({c.cle for c in REGISTRE}), 33)
        for c in REGISTRE:
            section = re.search(rf'<section class="[^"]*" id="{c.cle}">(.*?)</section>', html, re.S)
            self.assertIsNotNone(section, c.cle)
            self.assertTrue(all((c.nom, c.usage, c.clavier, c.mobile)), c.cle)
            for etat in c.etats:
                self.assertIn(f'data-etat-demo="{etat}"', section[1], f"{c.cle} : {etat}")
        self.assertNotRegex(html, r'\sstyle="|\son\w+="')

    def test_fiches_a_jour(self):
        with open(fiches.CIBLE, encoding="utf-8", newline="") as f:
            self.assertEqual([tuple(x) for x in csv.reader(f, delimiter=";")], [tuple(x) for x in fiches.lignes()])

    def test_plateforme_et_theme_en_liste_fermee(self):
        html = self.page("?plateforme=workshop&theme=quiet").content.decode()
        self.assertIn('data-nv-plateforme="workshop" data-nv-theme="quiet"', html)
        html = self.page('?plateforme="><script>&theme=autre').content.decode()
        self.assertIn('data-nv-plateforme="beauty">', html)
        self.assertNotIn("<script>&", html)

    def test_introuvable_quand_le_reglage_est_absent(self):
        with override_settings(NEVARYS_CATALOGUE_COMPOSANTS=False):
            self.assertEqual(self.page().status_code, 404)
        for f in ("base.py", "production.py", "build.py"):
            texte = (RACINE / "nevarys/settings" / f).read_text(encoding="utf-8")
            self.assertNotIn("NEVARYS_CATALOGUE_COMPOSANTS = True", texte)
            self.assertNotIn('env_bool("NEVARYS_CATALOGUE', texte)


class MatriceTests(SimpleTestCase):
    def test_24_maquettes_route_role_etat_format(self):
        with open(RACINE / "docs/e02/partie02_v01/MATRICE_24.csv", encoding="utf-8", newline="") as f:
            lignes = list(csv.DictReader(f, delimiter=";"))
        self.assertEqual(len({x["id"] for x in lignes}), 24)
        ecrans = json.loads((RACINE / "scripts/e02/visuel/ecrans.json").read_text(encoding="utf-8"))
        for x in lignes:
            self.assertRegex(x["sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual([int(x["largeur"]), int(x["hauteur"])], ecrans[x["id"]]["taille"])
            self.assertEqual(x["route"], ecrans[x["id"]]["url"])
            self.assertTrue(all(x[c] for c in ("role", "etat", "statut_au_depart")))
