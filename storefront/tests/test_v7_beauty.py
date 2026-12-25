"""V7 L1/L2 — BEAUTY : nouveautés (B018) et bandeau de connexion perdue (B122)."""

import re
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.tests.outils import client_beauty
from catalog import publication
from catalog.models import Produit
from catalog.tests.fabriques import marche_cm, produit_complet, zone


class NouveautesTests(TestCase):
    def setUp(self):
        zone(marche_cm())
        maintenant = timezone.now()
        for slug, sku, jours in (("ancien", "ANC-1", 30), ("recent", "REC-1", 1), ("milieu", "MIL-1", 10)):
            produit = produit_complet(slug=slug, sku=sku)
            publication.publier(produit, None)
            Produit.objects.filter(pk=produit.pk).update(publie_le=maintenant - timedelta(days=jours))

    def test_tri_nouveautes_plus_recent_d_abord(self):
        html = client_beauty().get("/boutique/?tri=nouveautes").content.decode()
        positions = [html.index(f'href="/produit/{s}/"') for s in ("recent", "milieu", "ancien")]
        self.assertEqual(positions, sorted(positions))

    def test_option_proposee_et_page_non_indexee(self):
        html = client_beauty().get("/boutique/?tri=nouveautes").content.decode()
        self.assertIn('<option value="nouveautes" selected>Nouveautés</option>', html)
        self.assertIn('<meta name="robots" content="noindex, follow">', html)

    def test_tri_inconnu_retombe_sur_la_selection(self):
        self.assertEqual(client_beauty().get("/boutique/?tri=nimporte").status_code, 200)


class BandeauReseauTests(TestCase):
    def test_bandeau_present_masque_par_defaut_sur_les_pages_beauty(self):
        zone(marche_cm())
        for url in ("/", "/boutique/", "/panier/", "/suivi/", "/aide/"):
            html = client_beauty().get(url).content.decode()
            self.assertIn('role="status" data-reseau hidden', html, url)
            self.assertIn("Connexion perdue.", html)
            self.assertIn("data-reseau-recharger", html)

    def test_script_ecoute_les_evenements_reseau_sans_succes_fictif(self):
        with open("static/js/beauty.js", encoding="utf-8") as f:
            js = f.read()
        self.assertIn('"offline"', js)
        self.assertIn('"online"', js)
        self.assertNotIn("fetch(", js.split("Connexion perdue")[1])  # aucune action rejouée


class VisionneuseTests(TestCase):
    """B025 / T024 : amélioration progressive de la galerie (le comportement est vérifié dans Chromium)."""

    def test_galerie_servie_sans_bouton_inerte_et_avec_srcset_pour_l_agrandissement(self):
        zone(marche_cm())
        publication.publier(produit_complet(slug="serum-eclat"), None)
        html = client_beauty().get("/produit/serum-eclat/").content.decode()
        galerie = html[html.index('class="galerie nb-galerie"') :]
        self.assertNotIn("visuel-bouton", html)  # les boutons sont ajoutés par JavaScript
        self.assertIn("srcset=", galerie)
        for bouton in re.findall(r"<button[^>]*>", galerie.split("nb-onglets", 1)[0]):
            if "data-nb-" in bouton:
                self.assertIn(" hidden", bouton)  # sans JavaScript, aucun bouton inerte n'est montré

    def test_script_de_la_visionneuse(self):
        with open("static/js/beauty.js", encoding="utf-8") as f:
            js = f.read()
        for attendu in ("showModal", "ArrowLeft", "ArrowRight", "aria-pressed", "srcset", "Agrandir l’image"):
            self.assertIn(attendu, js)
