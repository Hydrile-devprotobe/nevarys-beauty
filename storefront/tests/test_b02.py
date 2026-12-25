"""E02-G — contrat de la boutique B02 et des filtres B08 : filtres réels, rien d'inerte, compteurs du serveur."""

import re

from django.test import TestCase

from accounts.tests.outils import client_beauty
from catalog import publication
from catalog.models import Famille
from catalog.tests.fabriques import marche_cm, produit_complet, zone


class BoutiqueB02Tests(TestCase):
    def setUp(self):
        zone(marche_cm())
        for slug, sku, fam, montant in (
            ("serum", "SER-30", Famille.COSMETIQUE, 9000),
            ("ambre", "AMB-50", Famille.PARFUM, 25000),
        ):
            publication.publier(produit_complet(slug=slug, sku=sku, famille=fam, montant=montant), None)

    def page(self, url="/boutique/"):
        return client_beauty().get(url).content.decode()

    def test_composants_de_la_maquette_presents(self):
        page = self.page()
        for repere in (
            "nb-entete",
            "nb-cats",
            "nb-barre",
            "nb-tri",
            "nb-compte-ligne",
            "nb-vues",
            "nb-grille",
            "nb-nav",
        ):
            self.assertRegex(page, rf'class="[^"]*\b{repere}\b')

    def test_menus_filtres_reels_ouvrent_les_filtres_et_collection_mene_a_sa_page(self):
        page = self.page()
        # Chaque raccourci est un lien vers un vrai champ du formulaire : il fonctionne sans JavaScript.
        raccourcis = re.findall(r'<a href="#([^"]+)" class="nb-pilule[^"]*" data-nb="filtres"', page)
        self.assertLessEqual({"nb-filtres", "f-prix-min", "f-dispo"}, set(raccourcis))
        for ancre in raccourcis:
            self.assertIn(f'id="{ancre}"', page)
        self.assertIn('href="/collections/"', page)

    def test_note_absente_tant_qu_aucun_produit_n_est_note(self):
        page = self.page()
        self.assertNotIn("#f-note", page)
        self.assertNotIn('id="f-note"', page)

    def test_modes_grille_et_liste_reels(self):
        page = self.page()
        bascule = page.split('class="nb-vues"', 1)[1].split("</nav>", 1)[0]
        self.assertEqual(len(re.findall(r'<a href="[^"#]+"', bascule)), 2)
        self.assertEqual(bascule.count('aria-current="true"'), 1)
        self.assertNotIn("nb-grille--liste", page)
        self.assertIn("nb-grille--liste", self.page("/boutique/?vue=liste"))

    def test_pagination_absente_sur_une_seule_page(self):
        self.assertNotIn('class="nb-pages"', self.page())  # aucun « … 13 » inventé

    def test_prix_en_fcfa_et_filtre_prix_serveur(self):
        page = self.page("/boutique/?prix_min=20000")
        self.assertIn('href="/produit/ambre/"', page)
        self.assertNotIn('href="/produit/serum/"', page)
        self.assertRegex(page, r"\d[\d\s\u202f\xa0]*FCFA")
        self.assertNotRegex(page, r"€|\bEUR\b")

    def test_compteur_reel(self):
        self.assertRegex(self.page(), r"2\s+produits")
        self.assertRegex(self.page("/boutique/?cat=soins"), r"1\s+produit<")
