"""LOT R2 V04 — contrat de la boutique B02 : filtres réels, composants indisponibles non cliquables."""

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
            "nv3-tete",
            "nv3-cats",
            "nv3-barre-filtres",
            "nv3-ligne-compte",
            "nv3-bascule",
            "nv3-pagi2",
            "nv3-bas",
        ):
            self.assertIn(repere, page)
        self.assertIn('class="nv3 beauty nv4-b02', page)

    def test_menus_filtres_reels_ouvrent_le_tiroir_et_collection_mene_a_sa_page(self):
        page = self.page()
        self.assertIn('data-nv3="filtres"', page)
        self.assertIn('data-champ="prix_min"', page)
        self.assertIn('data-champ="dispo"', page)
        self.assertIn('href="/collections/"', page)
        self.assertIn('id="filtres-catalogue"', page)

    def test_note_et_liste_sont_indisponibles_et_non_cliquables(self):
        page = self.page()
        note = page.split("nv3-pilule--ferme", 1)[1].split("</span></span>", 1)[0]
        self.assertNotIn("<a ", note)
        self.assertIn("indisponible", note)
        bascule = page.split('class="nv3-bascule"', 1)[1].split("</div>", 1)[0]
        self.assertNotIn("<a ", bascule)
        self.assertNotIn("<button", bascule)

    def test_pagination_honnete_sans_faux_total(self):
        page = self.page()
        bloc = page.split('class="nv3-pagi2"', 1)[1].split("</nav>", 1)[0]
        self.assertNotIn("<a ", bloc)
        self.assertNotIn("<button", bloc)
        self.assertNotRegex(bloc, r"\b13\b")  # aucun « … 13 » inventé
        self.assertIn("une seule page", bloc)

    def test_prix_en_fcfa_et_filtre_prix_serveur(self):
        page = self.page("/boutique/?prix_min=20000")
        self.assertIn('href="/produit/ambre/"', page)
        self.assertNotIn('href="/produit/serum/"', page)
        self.assertRegex(page, r"\d[\d\s\u202f\xa0]*FCFA")
        self.assertNotRegex(page, r"€|\bEUR\b")

    def test_compteur_reel(self):
        self.assertRegex(self.page(), r"2\s+articles")
        self.assertRegex(self.page("/boutique/?cat=soins"), r"1\s+article")
