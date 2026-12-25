"""E02-G — BEAUTY immersif : les fenêtres et les effets restent des vues d'un contenu réel, rendu par le serveur."""

import re
from html.parser import HTMLParser
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase

from accounts.tests.outils import client_beauty
from catalog import publication
from catalog.models import Famille, ImageProduit, Variante
from catalog.tests.fabriques import marche_cm, produit_complet, visuel, zone
from inventory.models import TypeMouvement
from inventory.services import ajuster

RACINE = Path(settings.BASE_DIR)


class Commandes(HTMLParser):
    """Relève les liens sans destination et les boutons sans effet : ce que l'œil prendrait pour une commande."""

    def __init__(self):
        super().__init__()
        self.formulaires = 0
        self.inertes = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.formulaires += 1
        if tag == "a" and (a.get("href") or "").strip() in ("", "#", "javascript:void(0)"):
            self.inertes.append(self.get_starttag_text())
        if tag == "button":
            geste = any(n.startswith("data-") for n in a) or "popovertarget" in a or "aria-controls" in a
            envoi = a.get("type", "submit") == "submit" and (self.formulaires or "form" in a)
            if not (geste or envoi):
                self.inertes.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if tag == "form":
            self.formulaires -= 1


class Socle(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        zone(self.marche)
        self.produit = produit_complet(slug="ambre", sku="AMB-50", famille=Famille.PARFUM, montant=25000)
        publication.publier(self.produit, None)
        self.client = client_beauty()

    def page(self, url, statut=200):
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, statut, url)
        return reponse.content.decode()


class NavigationTests(Socle):
    ENTREES = ("Accueil", "Boutique", "Univers", "Concierge", "Mon espace")

    def test_cinq_entrees_dans_l_ordre_et_page_active_annoncee(self):
        pages = {"/boutique/": 1, "/produit/ambre/": 1, "/univers/": 2, "/assistant/": 3, "/compte/connexion/": 4}
        for url, rang in pages.items():
            with self.subTest(url=url):
                nav = re.search(r'<nav class="nb-nav".*?</nav>', self.page(url), re.S)[0]
                liens = re.findall(r"<a [^>]*>.*?</a>", nav, re.S)
                self.assertEqual([re.sub(r"<[^>]+>", "", lien).strip() for lien in liens], list(self.ENTREES))
                self.assertEqual([i for i, lien in enumerate(liens) if "aria-current=" in lien], [rang])

    def test_le_sac_est_un_lien_reel_sur_chaque_page(self):
        for url in ("/", "/boutique/", "/produit/ambre/", "/univers/", "/assistant/"):
            with self.subTest(url=url):
                self.assertRegex(
                    self.page(url),
                    r'<a [^>]*href="/panier/"[^>]*data-nb="sac"|<a [^>]*data-nb="sac"[^>]*href="/panier/"',
                )

    def test_aucun_lien_vide_ni_bouton_inerte(self):
        self.client.post("/panier/ajouter/", {"sku": "AMB-50", "quantite": 1})
        urls = "/ /boutique/ /boutique/?q=ambre /produit/ambre/ /panier/ /commande/ /univers/ /assistant/".split()
        for url in [*urls, "/recherche/?q=ambre", "/compte/connexion/"]:
            with self.subTest(url=url):
                lecteur = Commandes()
                lecteur.feed(self.page(url))
                self.assertEqual(lecteur.inertes, [])


class FenetresTests(Socle):
    def test_les_fenetres_affichent_des_fragments_des_memes_donnees(self):
        self.client.post("/panier/ajouter/", {"sku": "AMB-50", "quantite": 2})
        for url in ("/panier/?fenetre=1", "/recherche/resultats/?q=ambre", "/produit/ambre/apercu/"):
            with self.subTest(url=url):
                fragment = self.page(url)
                self.assertNotIn("<html", fragment)
                self.assertRegex(fragment, r"25[\s\u202f\xa0]000|50[\s\u202f\xa0]000")

    def test_apercu_refuse_un_produit_non_publie(self):
        produit_complet(slug="secret", sku="SEC-1", famille=Famille.PARFUM)
        self.page("/produit/secret/apercu/", 404)
        self.page("/produit/inconnu/apercu/", 404)

    def test_recherche_echappe_la_saisie(self):
        for url in ("/recherche/", "/recherche/resultats/"):
            page = self.client.get(url, {"q": "<img src=x onerror=1>"}).content.decode()
            self.assertNotIn("<img src=x", page)

    def test_recherches_recentes_en_session_ouverte_seulement_et_effacables(self):
        self.page("/recherche/?q=ambre")
        self.assertNotIn(settings.SESSION_COOKIE_NAME, self.client.cookies)
        self.client.post("/panier/ajouter/", {"sku": "AMB-50", "quantite": 1})
        for terme in ("ambre", "oud", "AMBRE", "rose", "musc", "iris"):
            self.page(f"/recherche/?q={terme}")
        recentes = self.client.session["recherches"]
        self.assertEqual(recentes, ["iris", "musc", "rose", "AMBRE"])
        self.assertEqual(self.client.get("/recherche/oublier/").status_code, 405)
        self.client.post("/recherche/oublier/")
        self.assertNotIn("recherches", self.client.session)


class FicheTests(Socle):
    def test_une_seule_photo_aucune_commande_de_galerie(self):
        page = self.page("/produit/ambre/")
        self.assertNotIn("nb-galerie__rail", page)

    def test_vues_reelles_comptees_sans_faux_360_ni_video(self):
        for _ in range(2):
            ImageProduit.objects.create(produit=self.produit, media=visuel())
        page = self.page("/produit/ambre/")
        self.assertEqual(len(re.findall(r'<figure class="visuel" id="vue-\d+"', page)), 3)
        self.assertIn("Image 3 sur 3", page)
        self.assertNotRegex(page, r"360|<video|Produit authentique")

    def test_contenance_epuisee_garde_son_prix_et_ne_s_ajoute_pas(self):
        ajuster(Variante.objects.get(sku="AMB-50").pk, -5, TypeMouvement.CORRECTION, "Rupture de test")
        self.assertEqual(Variante.objects.get(sku="AMB-50").disponible, 0)
        page = self.page("/produit/ambre/")
        self.assertRegex(page, r"nb-prix num[^<]*\">25[\s\u202f\xa0]000")
        self.client.post("/panier/ajouter/", {"sku": "AMB-50", "quantite": 1})
        self.assertEqual(self.client.session.get("panier", {}), {})


class RenduTests(Socle):
    def test_portrait_principal_precharge_avec_l_adresse_de_la_feuille(self):
        css = "".join((RACINE / "static/css" / f).read_text("utf-8") for f in ("nb.css", "nv4.css"))
        for url, visuel_page in (("/", "b01-portrait"), ("/boutique/", "b02-modele")):
            with self.subTest(url=url):
                self.assertRegex(
                    self.page(url), rf'<link rel="preload" as="image" href="/static/v3/{visuel_page}[^"]*\.webp"'
                )
                self.assertIn(f"../v3/{visuel_page}.webp", css)

    def test_frais_ecrits_dans_la_ligne_livraison(self):
        """La ville choisie met à jour la ligne Livraison : le premier [data-frais] de la page est un bouton radio."""
        js = (RACINE / "static/js/beauty.js").read_text("utf-8")
        self.assertIn('querySelector("dd[data-frais]")', js)
        self.client.post("/panier/ajouter/", {"sku": "AMB-50", "quantite": 1})
        page = self.page("/commande/")
        self.assertEqual(len(re.findall(r"<dd[^>]*data-frais", page)), 1)

    def test_pages_d_indisponibilite_ont_une_issue(self):
        for nom in ("indisponible", "maintenance"):
            page = (RACINE / f"deploy/caddy/{nom}.html").read_text("utf-8")
            self.assertRegex(page, r'<a class="agir" href="">Réessayer</a>')
            self.assertNotRegex(page, r"<script|https?://")


class ApercuAuDoigt(SimpleTestCase):
    def test_aucune_regle_ne_masque_l_apercu_sur_ecran_tactile(self):
        """Constaté à l'écran : une règle « hover:none » rendait le bouton invisible aux téléphones (P2-22)."""
        css = (Path(__file__).resolve().parents[2] / "static" / "css" / "nb.css").read_text("utf-8")
        self.assertNotRegex(css, r"\.nb-oeil[^{}]*\{[^{}]*visibility:\s*hidden")
        self.assertNotRegex(css, r"\.nb-oeil[^{}]*\{[^{}]*display:\s*none")
