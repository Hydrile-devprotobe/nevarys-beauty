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
            self.assertNotIn('media="not all"', quiet, chemin)
            attendu = ref.replace(' media="not all"', "", 1)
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
