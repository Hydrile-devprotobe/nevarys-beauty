"""LOT R2 (V03) : contrat de la couche visuelle reconstruite — coques par hôte et par route, CSS bornée à .nv3 / .nw,
superpositions sans régression (repli sans JavaScript), budget d'octets, isolation d'A06 et second facteur sur les
écrans protégés. Remplace la vérification de l'ancienne couche nevarys-r2.css / r2.js / .nv-r1 (supprimée en V03)."""

import gzip
import re
from pathlib import Path

from django.test import SimpleTestCase, TestCase

from accounts.roles import DIRECTION
from accounts.tests.outils import MOT_DE_PASSE, client_beauty, client_workshop, connecter, creer_compte
from affiliation.tests.outils import MDP, actif, ouvrir

RACINE = Path(__file__).resolve().parents[2]
CSS_FEUILLES = [RACINE / "static" / "css" / n for n in ("nv3.css", "nv3-w.css", "nv4.css", "nv4-b02.css")]
JS = RACINE / "static" / "js" / "nv3.js"
PREFIXES = (
    ".nv3",
    ".nv4",
    "body.nv3.nv4",
    "body.nv3",
    "html:has(body.nv3",
    ".nw",
    "body.nw",
    "dialog.nv-sup",
    "body.nv-sup-ouverte",
    ".nv-",
    "from",
    "to",
)


def selecteurs(texte):
    """Sélecteurs de premier niveau (et de @media/@supports) de la feuille, commentaires retirés."""
    texte = re.sub(r"/\*.*?\*/", "", texte, flags=re.S)
    sortie, profondeur, tampon = [], 0, ""
    for c in texte:
        if c == "{":
            prelude = tampon.strip()
            tampon = ""
            profondeur += 1
            if not prelude.startswith("@"):
                sortie.extend(s.strip() for s in prelude.split(",") if s.strip())
        elif c == "}":
            profondeur -= 1
            tampon = ""
        elif c == ";" and profondeur == 0:
            tampon = ""
        else:
            tampon += c
    return sortie


class CoucheCssBornee(SimpleTestCase):
    def test_aucun_selecteur_global(self):
        for feuille in CSS_FEUILLES:
            hors = [s for s in selecteurs(feuille.read_text("utf-8")) if not s.startswith(PREFIXES)]
            self.assertEqual(
                hors, [], f"{feuille.name} : tout sélecteur doit être borné à .nv3 / .nw (retour arrière par couche)"
            )

    def test_pas_de_ressource_externe_ni_import(self):
        for feuille in CSS_FEUILLES:
            css = feuille.read_text("utf-8")
            self.assertNotRegex(css, r"@import|https?://")
            for url in re.findall(r"url\(([^)]+)\)", css):
                self.assertRegex(url.strip("\"'"), r"^\.\./(fonts|v3)/", "ressources locales uniquement")
            for m in re.finditer(r"[^{}]*\{[^{}]*!important[^{}]*\}", css):
                self.assertIn("animation", m.group(0), "!important réservé à la coupure du mouvement")

    def test_budget_octets_ajoutes(self):
        taille = sum(len(gzip.compress(f.read_bytes(), 9)) for f in (*CSS_FEUILLES, JS))
        self.assertLess(taille, 35 * 1024, f"budget R2 : CSS+JS ajoutés ≤ 35 Kio gzip, mesuré {taille} o")

    def test_javascript_sans_api_dangereuse(self):
        js = JS.read_text("utf-8")
        for interdit in (
            "innerHTML",
            "outerHTML",
            "insertAdjacentHTML",
            "document.write",
            "eval(",
            "new Function",
            "XMLHttpRequest",
        ):
            self.assertNotIn(interdit, js)
        self.assertNotRegex(js, r"https?://")  # aucun appel hors de l'origine
        self.assertNotIn(
            'setAttribute("style"', js
        )  # CSP : aucun attribut style ; seules les propriétés CSSOM (variables) sont posées
        self.assertNotIn("cssText", js)

    def test_ancienne_couche_supprimee(self):
        for ancien in ("static/css/nevarys-r2.css", "static/js/r2.js"):
            self.assertFalse((RACINE / ancien).exists(), f"{ancien} doit être supprimé (V03)")


class ThemesParRoute(TestCase):
    def test_beauty_entree_noir_or_et_boutique_rose(self):
        n = client_beauty()
        accueil = n.get("/").content.decode()
        # V03 : l'ancien jeu d'attributs data-nv-theme/data-nv-scene est remplacé par les classes du nouveau shell.
        self.assertRegex(accueil, r'<body class="nv3 beauty nv3-accueil[ "]')
        boutique = n.get("/boutique/").content.decode()
        self.assertRegex(boutique, r'<body class="nv3 beauty nv4-b02[ "]')  # V04 : la boutique porte la classe de B02
        self.assertNotIn("nv3-accueil", boutique.split("<body", 1)[1].split(">", 1)[0])

    def test_affiliation_sur_beauty_et_workshop_sur_son_hote(self):
        ouvrir()
        self.assertIn(
            "nv3-affil", client_beauty().get("/affilies/").content.decode().split("<body", 1)[1].split(">", 1)[0]
        )
        self.assertIn(
            "nw-gw", client_workshop().get("/comptes/connexion/").content.decode().split("<body", 1)[1].split(">", 1)[0]
        )

    def test_feuille_et_script_charges_sur_beauty_seulement_pour_les_superpositions(self):
        self.assertContains(client_beauty().get("/boutique/"), "js/nv3.js")
        self.assertNotContains(client_workshop().get("/comptes/connexion/"), "js/nv3.js")
        self.assertContains(client_workshop().get("/comptes/connexion/"), "css/nv3-w.css")


class SuperpositionsRepliSansJs(TestCase):
    def test_le_html_serveur_porte_les_reperes_reels(self):
        page = client_beauty().get("/boutique/").content.decode()
        self.assertIn('id="filtres-catalogue"', page)  # filtres latéraux réels (repli sans JS)
        self.assertIn('data-nv3="filtres"', page)
        self.assertIn('class="nv3-bas"', page)
        for chemin in ('href="/"', 'href="/boutique/"', 'href="/assistant/"'):
            self.assertIn(chemin, page.split('class="nv3-bas"', 1)[1])
        self.assertIn('href="/panier/"', page)  # le panier reste une vraie page
        self.assertNotRegex(page, r"€|\bEUR\b")  # montants en FCFA/XAF uniquement


class IsolationEtSecondFacteur(TestCase):
    def test_a06_absente_de_beauty_et_ecran_w_refuse_sans_second_facteur(self):
        direction = creer_compte(email="r2.direction@nevarys.test", role=DIRECTION)
        ouvrir()
        affilie = actif(direction)
        nav = client_beauty()
        nav.post("/affilies/connexion/", {"email": affilie.email, "mot_de_passe": MDP})
        for chemin in ("/affilies/liste/", "/affilies/anomalies/", "/finance/commissions/"):
            self.assertEqual(nav.get(chemin).status_code, 404, chemin)  # aucune vue d'administration sur BEAUTY
        # Mot de passe seul (second facteur non validé) : les écrans WORKSHOP restent fermés, A06 comprise.
        w = client_workshop()
        w.post("/comptes/connexion/", {"username": direction.email, "password": MOT_DE_PASSE})
        for chemin in ("/", "/affilies/", "/finance/", "/securite/", "/catalogue/"):
            r = w.get(chemin)
            self.assertEqual(r.status_code, 302, chemin)
            self.assertIn("/comptes/", r["Location"])
        connecter(w, direction)  # puis code TOTP : accès accordé
        self.assertEqual(w.get("/affilies/").status_code, 200)


class RessourcesCssPresentes(SimpleTestCase):
    def test_toute_url_de_feuille_existe(self):
        """Le stockage à manifeste de la production échoue si une url() désigne un fichier supprimé."""
        manquantes = []
        for feuille in CSS_FEUILLES:
            for url in re.findall(r"url\(([^)]+)\)", feuille.read_text("utf-8")):
                cible = (feuille.parent / url.strip("\"'")).resolve()
                if not cible.exists():
                    manquantes.append(f"{feuille.name} -> {url}")
        self.assertEqual(manquantes, [])
