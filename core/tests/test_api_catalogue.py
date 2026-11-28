"""API mobile v1 — catalogue : accueil, filtres, liste, fiche, collections (mêmes règles de visibilité que le web)."""

from django.test import TestCase

from accounts.tests.outils import client_beauty
from catalog.models import Collection, CollectionProduit, Produit, Statut
from payments.tests.outils import catalogue


class CatalogueApiTests(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=5)
        self.produit = self.variante.produit
        self.api = client_beauty()

    def test_liste_paginee_avec_prix_et_disponibilite(self):
        r = self.api.get("/api/products").json()
        self.assertEqual((r["total"], r["page"], r["pages"]), (1, 1, 1))
        item = r["items"][0]
        self.assertEqual(
            (item["slug"], item["priceFrom"], item["currency"], item["available"]),
            (self.produit.slug, 14500, "XAF", True),
        )

    def test_recherche_filtre_et_tri(self):
        self.assertEqual(self.api.get("/api/products?q=zzzz").json()["total"], 0)
        self.assertEqual(self.api.get(f"/api/products?q={self.produit.nom[:4]}").json()["total"], 1)
        self.assertEqual(self.api.get("/api/products?minPrice=20000").json()["total"], 0)
        self.assertEqual(
            self.api.get("/api/products?minPrice=20000&maxPrice=1000").json()["total"], 1
        )  # bornes inversées
        self.assertEqual(self.api.get("/api/products?category=inconnue").json()["items"], [])
        self.assertEqual(self.api.get("/api/products?sort=prix-desc").json()["sort"], "prix-desc")
        self.assertEqual(self.api.get("/api/products?sort=n_importe_quoi").json()["sort"], "selection")

    def test_pagination_bornee(self):
        r = self.api.get("/api/products?perPage=9999&page=77").json()
        self.assertEqual((r["page"], r["pages"]), (1, 1))

    def test_fiche_produit_variantes_zones_avis(self):
        r = self.api.get(f"/api/products/{self.produit.slug}").json()
        self.assertEqual(r["variants"][0]["sku"], "SERUM-30")
        self.assertEqual(r["variants"][0]["amount"], 14500)
        self.assertEqual(r["reviews"]["count"], 0)
        self.assertEqual(r["deliveryZones"][0]["id"], self.zone.slug)

    def test_produit_brouillon_ou_inconnu_introuvable(self):
        self.assertEqual(self.api.get("/api/products/inconnu").status_code, 404)
        Produit.objects.filter(pk=self.produit.pk).update(statut=Statut.BROUILLON)
        self.assertEqual(self.api.get(f"/api/products/{self.produit.slug}").status_code, 404)
        self.assertEqual(self.api.get("/api/products").json()["total"], 0)

    def test_stock_epuise_signale_indisponible(self):
        self.variante.stock_physique = 0
        self.variante.save()
        self.assertFalse(self.api.get("/api/products").json()["items"][0]["available"])
        self.assertFalse(self.api.get(f"/api/products/{self.produit.slug}").json()["variants"][0]["available"])

    def test_accueil_filtres_et_collections(self):
        collection = Collection.objects.create(nom="Rituel du soir", slug="rituel-du-soir", statut=Statut.PUBLIE)
        CollectionProduit.objects.create(collection=collection, produit=self.produit, ordre=1)
        accueil = self.api.get("/api/home").json()
        self.assertEqual(accueil["collections"][0]["slug"], "rituel-du-soir")
        self.assertEqual(len(accueil["newArrivals"]), 1)
        self.assertTrue(self.api.get("/api/filters").json()["sorts"])
        detail = self.api.get("/api/collections/rituel-du-soir").json()
        self.assertEqual(detail["items"][0]["slug"], self.produit.slug)
        self.assertEqual(self.api.get("/api/collections/absente").status_code, 404)

    def test_recommandations_exigent_un_jeton(self):
        self.assertEqual(self.api.get("/api/recommendations").status_code, 401)
