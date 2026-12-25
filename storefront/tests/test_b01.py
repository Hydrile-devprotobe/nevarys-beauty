"""LOT R2 V04 — contrat de l'accueil B01 : données réelles, états honnêtes, aucune action trompeuse."""

import re

from django.test import TestCase, override_settings

from accounts.tests.outils import client_beauty
from catalog import publication
from catalog.models import Famille
from catalog.tests.fabriques import marche_cm, produit_complet, zone


class AccueilB01Tests(TestCase):
    def setUp(self):
        zone(marche_cm())
        self.serum = produit_complet(slug="serum-eclat")
        self.ambre = produit_complet(slug="ambre", famille=Famille.PARFUM, sku="AMBRE-50", montant=25000)
        for p in (self.serum, self.ambre):
            publication.publier(p, None)

    def page(self):
        return client_beauty().get("/").content.decode()

    def test_structure_de_la_maquette_et_liens_reels(self):
        page = self.page()
        for repere in ("nv4-pill", "nv4-hero", "nv4-coll", "nv4-filtres", "nv4-selection", "nv4-duo"):
            self.assertIn(repere, page)
        nav = page.split('class="nv4-nav"', 1)[1].split("</nav>", 1)[0]
        for chemin in ('href="/"', 'href="/boutique/"', 'href="/assistant/"', 'href="/compte/connexion/"'):
            self.assertIn(chemin, nav)
        self.assertIn('href="/panier/"', page)  # le sac reste une vraie page (repli sans JS)
        self.assertIn(
            'href="/recherche/" data-nb="recherche"', page
        )  # la loupe mène à la recherche réelle (repli sans JS)

    def test_cartes_produit_reelles_sans_prix_fictif(self):
        page = self.page()
        self.assertEqual(len(re.findall(r'class="nv4-carte"', page)), 2)
        self.assertIn('href="/produit/serum-eclat/"', page)
        self.assertRegex(page, r"\d[\d\s\u202f\xa0]*FCFA")
        self.assertNotRegex(page, r"€|\bEUR\b")

    def test_favori_est_un_post_protege(self):
        page = self.page()
        self.assertIn('action="/compte/favoris/basculer/"', page)
        self.assertIn("csrfmiddlewaretoken", page)
        sans_jeton = client_beauty().post("/compte/favoris/basculer/", {"produit": "serum-eclat"})
        self.assertIn(sans_jeton.status_code, (302, 403))

    def test_concierge_indisponible_n_est_pas_un_lien_trompeur(self):
        with override_settings(NEVARYS_ASSISTANT_FOURNISSEUR=""):
            page = self.page()
        bloc = page.split('aria-labelledby="t-concierge"', 1)[1].split("</section>", 1)[0]
        self.assertNotIn("<a ", bloc)
        self.assertIn("indisponible", bloc)

    def test_privilege_visiteur_renvoie_a_la_connexion(self):
        bloc = self.page().split('aria-labelledby="t-privilege"', 1)[1].split("</section>", 1)[0]
        self.assertIn('href="/compte/connexion/"', bloc)

    def test_etat_vide_honnete_sans_produit(self):
        from catalog.models import Produit, Statut

        Produit.objects.update(statut=Statut.BROUILLON)
        page = self.page()
        self.assertIn("La boutique se prépare", page)
        self.assertNotIn('class="nv4-carte"', page)
