"""Intégration Imperial Nocturne (Stitch, V5) : la nouvelle présentation n'affiche que des données
réelles du catalogue et réutilise les vues existantes (panier, stock) ; rien n'est simulé."""

from django.test import TestCase

from accounts.roles import CATALOGUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from campaigns.tests.test_campagnes import campagne, collection_publiee, douala
from catalog import publication
from catalog.models import Collection, CollectionProduit, Famille, Prix, Statut, Variante
from catalog.tests.fabriques import marche_cm, produit_complet, zone
from orders.models import Panier


class VitrineImperialNocturneTests(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        zone(self.marche)
        self.serum = produit_complet(slug="serum-eclat")
        self.creme = produit_complet(slug="creme-nuit", sku="CREME-50", montant=9000)
        self.ambre = produit_complet(slug="ambre", famille=Famille.PARFUM, sku="AMBRE-50", montant=25000)
        for produit in (self.serum, self.creme, self.ambre):
            publication.publier(produit, None)

    def test_univers_une_tuile_par_categorie_vendue(self):
        page = client_beauty().get("/").content.decode()
        self.assertIn("Nos univers", page)
        self.assertIn('href="/boutique/?cat=soins"', page)
        self.assertIn('href="/boutique/?cat=parfums"', page)
        self.assertIn("2 articles", page)  # soins : sérum et crème
        self.assertIn("1 article", page)  # parfums : ambre

    def test_panier_vide_au_singulier(self):
        # En français, zéro s'accorde au singulier : « 0 article ».
        page = client_beauty().get("/panier/")
        self.assertContains(page, "<p>0 article</p>", html=True)
        self.assertNotContains(page, "Panier, 0 articles")

    def test_ajout_rapide_pour_une_variante_unique_en_stock(self):
        beauty = client_beauty()
        page = beauty.get("/boutique/")
        self.assertContains(page, 'name="sku" value="SERUM-30"')
        self.assertContains(page, 'action="/panier/ajouter/"')
        self.assertContains(page, "csrfmiddlewaretoken")
        reponse = beauty.post("/panier/ajouter/", {"sku": "SERUM-30"})
        self.assertRedirects(reponse, "/panier/", fetch_redirect_response=False)
        self.assertEqual(Panier.objects.get().lignes.get().variante.sku, "SERUM-30")

    def test_plusieurs_formats_renvoient_a_la_fiche(self):
        variante = Variante.objects.create(produit=self.serum, sku="SERUM-50", contenance="50 ml")
        Prix.objects.create(variante=variante, marche=self.marche, montant=22000)
        page = client_beauty().get("/boutique/").content.decode()
        self.assertNotIn('value="SERUM-30"', page)
        self.assertIn("Choisir un format", page)
        self.assertIn("2 formats", page)

    def test_rupture_sans_bouton_d_ajout(self):
        publication.publier(produit_complet(slug="baume", sku="BAUME-1", stock=0), None)
        page = client_beauty().get("/boutique/").content.decode()
        self.assertNotIn('value="BAUME-1"', page)
        self.assertIn("Rupture de stock", page)

    def test_fiche_completez_votre_rituel_meme_categorie(self):
        page = client_beauty().get("/produit/serum-eclat/")
        self.assertContains(page, "Vous aimerez aussi")  # titre de la maquette B03
        self.assertContains(page, "/produit/creme-nuit/")
        self.assertNotContains(page, "/produit/ambre/")

    def test_vedette_de_l_ouverture_prix_et_stock_reels(self):
        collection = Collection.objects.create(
            nom="Rituel", slug="rituel", statut=Statut.PUBLIE, mise_en_avant=True, visuel=self.serum.images.get().media
        )
        CollectionProduit.objects.create(collection=collection, produit=self.serum)
        page = client_beauty().get("/").content.decode()
        self.assertIn('<a class="vedette nv4-vedette" href="/produit/serum-eclat/">', page)
        self.assertIn("En stock", page)
        self.assertIn("14\u202f500", page)

    def test_ouverture_sobre_sans_vedette(self):
        page = client_beauty().get("/").content.decode()
        self.assertIn("ouverture--sobre", page)
        self.assertNotIn('class="vedette"', page)

    def test_aucune_saisie_de_code_secret(self):
        beauty = client_beauty()
        beauty.post("/panier/ajouter/", {"sku": "SERUM-30"})
        page = beauty.get("/commande/").content.decode().lower()
        self.assertIn("ne demande jamais votre code secret", page)
        self.assertNotIn('name="pin"', page)
        self.assertNotIn('autocomplete="one-time-code"', page)


class ApercuWorkshopTests(TestCase):
    def test_apercu_campagne_sans_formulaire_d_achat(self):
        zone(marche_cm())
        objet = campagne(collection_publiee(), douala(2027, 2, 1), douala(2027, 2, 8))
        catalogue = client_workshop()
        connecter(catalogue, creer_compte(email="c@nevarys.test", role=CATALOGUE))
        apercu = catalogue.get(f"/campagnes/{objet.pk}/apercu/").content.decode()
        self.assertIn('aria-disabled="true"', apercu)
        self.assertNotIn("/panier/ajouter/", apercu)
