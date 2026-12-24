"""E02-E : variante d'étude Quiet Luxury — valeurs, contrastes par matière, choix validé par le serveur."""

import re
from pathlib import Path

from django.conf import settings
from django.test import TestCase, override_settings

from core.context_processors import THEMES, theme_choisi
from core.tests.test_jetons import CSS, contraste, poser, rgb, themes
from scripts.jetons import generer

RACINE = Path(settings.BASE_DIR)
BOUTIQUE = {"HTTP_HOST": "beauty.localhost"}


def couleurs(valeur):
    return re.findall(r"#[0-9A-Fa-f]{6}\b|rgba\([^)]*\)", valeur)


def extremes(matiere):
    """Toutes les couleurs que peut prendre le fond : chaque voile translucide posé sur chaque teinte pleine."""
    teintes = couleurs(matiere)
    pleines = [t for t in teintes if t.startswith("#")]
    voiles = [t for t in teintes if not t.startswith("#")]
    for p in pleines:
        yield p
        for v in voiles:
            fond = rgb(p)[:3]
            for w in (None, *voiles):  # deux voiles au plus se superposent
                c = poser(v, poser(w, fond) if w else fond)
                yield "#" + "".join(f"{round(x):02X}" for x in c)


class MatieresTests(TestCase):
    def test_six_couleurs_du_mandat(self):
        p = generer.design()["primitive"]
        attendu = {
            "color-noir-imperial": "#121113",
            "color-anthracite": "#242326",
            "color-prune-fumee": "#38303B",
            "color-taupe": "#81766D",
            "color-champagne": "#C4AE89",
            "color-ivoire": "#F1ECE3",
        }
        self.assertEqual({k: p[k] for k in attendu}, attendu)

    def test_texte_lisible_sur_les_cinq_matieres(self):
        d = generer.design()
        table = d["primitive"] | d["semantic"]
        faibles, n = [], 0
        for (theme, plateforme), j in themes():
            for m in ("metal", "satin", "pierre", "obsidienne"):
                texte = j["matiere-metal-texte"] if m == "metal" else j["text-primary"]
                fond = re.sub(r"\{([^}]+)\}", lambda x: generer.resoudre(x[0], table), j[f"matiere-{m}"])
                for f in extremes(fond):
                    n += 1
                    if (r := contraste(texte, f)) < 4.5:
                        faibles.append(f"{theme}/{plateforme} {m} {f} : {r:.2f}")
            # Verre fumé : le pire arrière-plan possible est une photo entièrement blanche (texte clair).
            for arriere in ("#FFFFFF", "#000000"):
                c = poser(j["verre-fume"], rgb(arriere)[:3])
                f = "#" + "".join(f"{round(x):02X}" for x in c)
                for t in ("text-primary", "text-secondary", "text-accent"):
                    n += 1
                    if (r := contraste(j[t], f)) < 4.5:
                        faibles.append(f"{theme}/{plateforme} verre sur {arriere} {t} : {r:.2f}")
        self.assertEqual(faibles, [])
        self.assertGreater(n, 300)

    def test_affilier_chiffres_a_sept_pour_un(self):
        for (theme, plateforme), j in themes():
            if plateforme == "affilier":
                for f in ("surface-page", "surface-raised"):
                    self.assertGreaterEqual(contraste(j["text-primary"], j[f]), 7.0, theme)

    def test_quatre_plateformes_distinctes(self):
        accents = {
            p: tuple(j.get(f"platform-{x}") for x in ("accent", "secondary", "surface-tint"))
            for (t, p), j in themes()
            if t == "quiet"
        }
        self.assertEqual(len(accents), 4)
        self.assertEqual(len({accents[p] for p in ("beauty", "affilier", "workshop")}), 3)

    def test_aucun_mouvement_et_repli_opaque(self):
        composants = (CSS / "nv-composants.css").read_text(encoding="utf-8")
        for texte in (
            composants[composants.index("/* Matières") :],
            (CSS / "nv-quiet.css").read_text(encoding="utf-8"),
        ):
            self.assertNotRegex(texte, r"animation|@keyframes|infinite|url\(")
        self.assertIn(
            "@media (prefers-reduced-transparency:reduce)"
            "{.nv-matiere--verre{background-color:var(--nv-surface-overlay);backdrop-filter:none}}",
            composants,
        )
        # Le bouton de bascule reste habillé quand la feuille d'étude n'est pas appliquée.
        self.assertIn(".nv-etude{min-height:24px", composants)
        self.assertNotIn(".nv-etude", (CSS / "nv-quiet.css").read_text(encoding="utf-8"))
        self.assertLess(
            composants.index(".nv-matiere--verre{background-color:var(--nv-surface-overlay)}"),
            composants.index("@supports (backdrop-filter"),
        )


def chroma(hexa):
    """Saturation perçue (CIELAB C*, D65) d'une couleur #RRGGBB."""
    r, v, b = (((c / 255 + 0.055) / 1.055) ** 2.4 if c / 255 > 0.04045 else c / 255 / 12.92 for c in rgb(hexa)[:3])
    x, y, z = (
        (0.4124 * r + 0.3576 * v + 0.1805 * b) / 0.95047,
        0.2126 * r + 0.7152 * v + 0.0722 * b,
        (0.0193 * r + 0.1192 * v + 0.9505 * b) / 1.08883,
    )
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116  # noqa: E731
    return ((500 * (f(x) - f(y))) ** 2 + (200 * (f(y) - f(z))) ** 2) ** 0.5


class CaracteresTests(TestCase):
    """C03 : quatre caractères (P2-03), tous plus calmes qu'Imperial Nocturne."""

    def setUp(self):
        self.jeux = dict(themes())

    def test_le_theme_cible_desature_chaque_plateforme(self):
        for plateforme in ("beauty", "affilier", "workshop", "mobile"):
            imperial, quiet = self.jeux["imperial", plateforme], self.jeux["quiet", plateforme]
            for nom in ("surface-page", "surface-raised", "surface-overlay", "text-accent", "action-primary-bg"):
                self.assertLess(chroma(quiet[nom]), chroma(imperial[nom]), f"{plateforme} {nom}")
            for halo in ("halo-rose", "halo-or"):
                self.assertLess(rgb(quiet[halo])[3], rgb(imperial[halo])[3], f"{plateforme} {halo}")

    def test_beauty_et_mobile_gardent_la_prune_affilier_et_workshop_non(self):
        for plateforme in ("beauty", "mobile"):
            r, v, b = rgb(self.jeux["quiet", plateforme]["surface-page"])[:3]
            self.assertTrue(r > v and b > v, f"{plateforme} : la prune d'Imperial doit rester ({r},{v},{b})")
        for plateforme in ("affilier", "workshop"):
            self.assertLess(chroma(self.jeux["quiet", plateforme]["surface-page"]), 3, plateforme)
        pages = {p: self.jeux["quiet", p]["surface-raised"] for p in ("beauty", "affilier", "workshop")}
        self.assertEqual(len(set(pages.values())), 3, pages)

    def test_feuilles_separees_et_autonomes(self):
        base, quiet = (CSS / "nv-jetons.css").read_text("utf-8"), (CSS / "nv-quiet.css").read_text("utf-8")
        self.assertNotIn('data-nv-theme="quiet"', base)  # le défaut ne porte pas le poids du thème cible
        definis = set(re.findall(r"(--nvm?-[\w-]+):", quiet)) | {"--nv-min"}
        utilises = set(re.findall(r"var\((--nvm?-[\w-]+)", quiet))
        self.assertEqual(utilises - definis, set())
        # Elle remplace la feuille en service : tout jeton lu quelque part doit y être.
        lus = set()
        for f in [*CSS.glob("*.css"), *(RACINE / "static/js").glob("*.js"), *RACINE.glob("**/templates/**/*.html")]:
            if f.name not in ("nv-jetons.css", "nv-quiet.css") and "node_modules" not in f.parts:
                lus |= set(re.findall(r"var\((--nvm?-[\w-]+)", f.read_text("utf-8")))
        self.assertEqual((lus & set(re.findall(r"(--nvm?-[\w-]+):", base))) - definis, set())

    def test_les_filtres_du_theme_ne_visent_ni_produit_ni_etat(self):
        regles = re.sub(r"/\*.*?\*/", "", (RACINE / "jetons/quiet.css").read_text("utf-8"), flags=re.S)
        cibles = [s for s, corps in re.findall(r"([^{}]+)\{([^{}]*)\}", regles) if "filter:" in corps]
        self.assertTrue(cibles)
        for selecteur in cibles:
            self.assertNotRegex(selecteur, r"produit|carte|pastille|badge|statut|montant|\bbody\b|\bimg\b|\*")
        # Une règle qui repeint un fond en une fois efface aussi son image : le trophée WORKSHOP doit rester.
        self.assertNotRegex(regles, r"\.nw-lateral[^{}]*\{[^}]*background:")

    def test_lotus_attenue_et_jamais_supprime(self):
        regles = (RACINE / "jetons/quiet.css").read_text("utf-8")
        self.assertRegex(regles, r"body\[data-nv-theme=\"quiet\"\]\.nb::after[^{}]*\{[^}]*opacity:\.\d")
        self.assertNotRegex(regles, r"::after[^{}]*\{[^}]*(display:none|background:none|opacity:0[;}])")


class MobileAdouciTests(TestCase):
    """C03 : « Imperial adouci » mobile, mêmes clés qu'Imperial, plus calme, lisible."""

    def setUp(self):
        t = generer.lire("themes.json")
        self.imperial, self.adouci = t["couleurs-mobile"], t["couleurs-mobile-adouci"]

    def test_memes_cles_et_marques_des_operateurs_intactes(self):
        self.assertEqual(list(self.adouci), list(self.imperial))
        for marque in ("mtn", "orange"):
            self.assertEqual(self.adouci[marque], self.imperial[marque])
        for nom in ("nocturne", "card", "imperial", "plum", "gold", "magenta"):
            self.assertLess(chroma(self.adouci[nom]), chroma(self.imperial[nom]), nom)

    def test_textes_lisibles(self):
        c = self.adouci
        faibles = [
            f"{t} sur {f} : {contraste(c[t], c[f]):.2f}"
            for t in ("text", "muted", "mauve", "gold", "goldLight", "ok", "error")
            for f in ("nocturne", "surface", "card", "surface2", "surface3", "imperial")
            if contraste(c[t], c[f]) < 4.5
        ]
        faibles += [
            f"onGold sur {f} : {contraste(c['onGold'], c[f]):.2f}"
            for f in ("gold", "champagneHaut", "champagneBas")
            if contraste(c["onGold"], c[f]) < 4.5
        ]
        self.assertEqual(faibles, [])

    def test_application_imperial_par_defaut(self):
        theme = (RACINE / "mobile/src/theme.tsx").read_text(encoding="utf-8")
        self.assertIn("process.env.EXPO_PUBLIC_THEME_CIBLE === '1'", theme)
        self.assertIn("themeAdouci ? couleursAdouci : couleursImperial", theme)


class ActivationTests(TestCase):
    """P2-03 : activation par plateforme, en local et en recette seulement, toujours réversible."""

    def theme(self, chemin, temoin=None, hote="beauty.localhost"):
        self.client.cookies.clear()
        if temoin:
            self.client.cookies["nv_theme"] = temoin
        reponse = self.client.get(chemin, HTTP_HOST=hote)
        self.assertEqual(reponse.status_code, 200, chemin)  # une redirection vide passerait pour « imperial »
        return "quiet" if ' data-nv-theme="quiet"' in reponse.content.decode() else "imperial"

    @override_settings(NEVARYS_THEMES_ETUDE=True, NEVARYS_THEMES_CIBLE=["affilier"])
    def test_seule_la_plateforme_activee_change(self):
        self.assertEqual(self.theme("/affilies/"), "quiet")
        self.assertEqual(self.theme("/boutique/"), "imperial")
        self.assertEqual(self.theme("/comptes/connexion/", hote="workshop.localhost"), "imperial")

    @override_settings(NEVARYS_THEMES_ETUDE=True, NEVARYS_THEMES_CIBLE=["beauty", "workshop"])
    def test_le_choix_de_la_personne_prime(self):
        self.assertEqual(self.theme("/boutique/"), "quiet")
        self.assertEqual(self.theme("/comptes/connexion/", hote="workshop.localhost"), "quiet")
        self.assertEqual(self.theme("/boutique/", "imperial"), "imperial")
        self.assertEqual(self.theme("/affilies/"), "imperial")

    @override_settings(NEVARYS_THEMES_CIBLE=["beauty", "affilier", "workshop"])
    def test_sans_etude_l_activation_reste_sans_effet(self):
        self.assertEqual(self.theme("/boutique/"), "imperial")

    def test_aucune_activation_par_defaut_ni_en_production(self):
        self.assertEqual(settings.NEVARYS_THEMES_CIBLE, [])
        prod = (RACINE / "nevarys/settings/production.py").read_text(encoding="utf-8")
        self.assertIn('NEVARYS_THEMES_CIBLE = env_list("NEVARYS_THEMES_CIBLE") if NEVARYS_THEMES_ETUDE else []', prod)


class ChoixTests(TestCase):
    def test_valeur_validee_contre_la_liste_fermee(self):
        class Requete:
            COOKIES = {}

        for valeur, attendu in (
            ("quiet", "quiet"),
            ("imperial", "imperial"),
            ("", "imperial"),
            ('"><script>', "imperial"),
            ("QUIET", "imperial"),
        ):
            Requete.COOKIES = {"nv_theme": valeur}
            self.assertEqual(theme_choisi(Requete), attendu)
        self.assertEqual(THEMES[0], generer.lire("themes.json")["defaut"])

    def page(self, theme=None, chemin="/boutique/"):
        self.client.cookies.clear()
        if theme:
            self.client.cookies["nv_theme"] = theme
        return self.client.get(chemin, **BOUTIQUE).content.decode()

    def test_absent_par_defaut_meme_avec_un_temoin(self):
        html = self.page("quiet")
        for mot in ("data-nv-theme", "nv-quiet.css", "nv-etude"):
            self.assertNotIn(mot, html)
        self.assertFalse(settings.NEVARYS_THEMES_ETUDE)
        prod = (RACINE / "nevarys/settings/production.py").read_text(encoding="utf-8")
        self.assertIn(
            'NEVARYS_THEMES_ETUDE = NEVARYS_ENV == "recette" and env_bool("NEVARYS_THEMES_ETUDE", False)', prod
        )

    @override_settings(NEVARYS_THEMES_ETUDE=True)
    def test_meme_page_a_l_attribut_pres(self):
        """Ni l'ordre, ni les libellés, ni les actions, ni le lotus, ni le logo ne changent."""
        sans_csrf = lambda h: re.sub(r'(csrfmiddlewaretoken" value|data-jeton)="[^"]+"', "", h)  # noqa: E731
        for chemin in ("/", "/boutique/", "/panier/", "/affilies/", "/compte/connexion/"):
            ref, quiet = (sans_csrf(self.page(t, chemin)) for t in ("imperial", "quiet"))
            self.assertIn(' data-nv-theme="quiet"', quiet, chemin)
            # La feuille d'étude n'est appliquée, donc bloquante, que si le thème est choisi.
            self.assertEqual(ref.count(' media="not all" data-nv-feuille="quiet"'), 1, chemin)
            # Choisi, le thème remplace la feuille en service : une seule des deux est bloquante.
            self.assertEqual(quiet.count(' media="not all" data-nv-feuille="base"'), 1, chemin)
            self.assertEqual(quiet.count('media="not all"'), 1, chemin)
            attendu = ref.replace(' media="not all" data-nv-feuille="quiet"', ' data-nv-feuille="quiet"', 1)
            attendu = attendu.replace(' data-nv-feuille="base"', ' media="not all" data-nv-feuille="base"', 1)
            self.assertEqual(quiet.replace(' data-nv-theme="quiet"', "", 1), attendu, chemin)
            self.assertEqual(ref.count("lotus"), quiet.count("lotus"))

    @override_settings(NEVARYS_THEMES_ETUDE=True)
    def test_n_ouvre_aucun_droit(self):
        for theme in ("imperial", "quiet"):
            self.client.cookies.clear()
            self.client.cookies["nv_theme"] = theme
            self.assertEqual(self.client.get("/commandes/", HTTP_HOST="workshop.localhost").status_code, 302)
            self.assertEqual(self.client.get("/affilies/espace/", **BOUTIQUE).status_code, 302)

    @override_settings(NEVARYS_THEMES_ETUDE=True)
    def test_temoin_pose_par_le_serveur_seulement(self):
        """Aucun script n'écrit de cookie : le serveur valide la valeur et la rend illisible au JavaScript."""
        reponse = self.client.post("/affichage/theme/", {"theme": "quiet"}, **BOUTIQUE)
        self.assertEqual(reponse.status_code, 204)
        self.assertTrue(reponse.cookies["nv_theme"]["httponly"])
        self.assertEqual(self.client.post("/affichage/theme/", {"theme": "x"}, **BOUTIQUE).status_code, 400)
        self.assertEqual(self.client.get("/affichage/theme/", **BOUTIQUE).status_code, 405)

    def test_route_d_etude_introuvable_en_production(self):
        self.assertEqual(self.client.post("/affichage/theme/", {"theme": "quiet"}, **BOUTIQUE).status_code, 404)
