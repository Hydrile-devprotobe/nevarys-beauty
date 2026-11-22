"""BEAUTY et GET /catalog : seuls les produits publiés du marché actif."""

from django.test import TestCase

from accounts.roles import CATALOGUE, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from catalog import publication
from catalog.models import Famille, Marche, Prix, Statut, Variante, ZoneLivraison
from catalog.tests.fabriques import marche_cm, produit_complet, zone
from media.templatetags.medias import url_derive


class VisibiliteTests(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        zone(self.marche)
        self.produit = produit_complet(slug="serum-eclat")

    def _api(self):
        reponse = client_beauty().get("/api/catalog")
        self.assertEqual(reponse.status_code, 200)
        return reponse.json()

    def test_brouillon_invisible_jusqu_a_la_publication(self):
        beauty = client_beauty()
        self.assertEqual(beauty.get("/produit/serum-eclat/").status_code, 404)
        self.assertNotContains(beauty.get("/boutique/"), "Serum Eclat")
        self.assertEqual(self._api()["products"], [])
        image = self.produit.images.get().media
        self.assertEqual(beauty.get(url_derive(image, 640, "nevarys.urls_beauty")).status_code, 404)
        publication.publier(self.produit, None)
        self.assertEqual(beauty.get("/produit/serum-eclat/").status_code, 200)
        self.assertContains(beauty.get("/boutique/"), "Serum Eclat")
        self.assertEqual([p["id"] for p in self._api()["products"]], ["serum-eclat"])
        reponse = beauty.get(url_derive(image, 640, "nevarys.urls_beauty"))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "image/webp")
        self.assertIn("immutable", reponse["Cache-Control"])

    def test_archive_et_variante_inactive_retires(self):
        publication.publier(self.produit, None)
        Variante.objects.create(produit=self.produit, sku="SERUM-50", contenance="50 ml", actif=False)
        self.assertNotIn("SERUM-50", str(self._api()))
        publication.archiver(self.produit, None)
        self.assertEqual(client_beauty().get("/produit/serum-eclat/").status_code, 404)
        self.assertEqual(self._api()["products"], [])

    def test_tarifs_hors_marche_actif_exclus(self):
        gabon = Marche.objects.create(code="GA", nom="Gabon", devise="XAF", actif=False)
        publication.publier(self.produit, None)
        Prix.objects.create(variante=self.produit.variantes.get(), marche=gabon, montant=99999)
        seulement_ga = produit_complet(slug="baume-ga", sku="BAUME-GA")
        Prix.objects.filter(variante__produit=seulement_ga).update(marche=gabon)
        Statut_publie = Statut.PUBLIE
        seulement_ga.statut = Statut_publie
        seulement_ga.save()
        api = self._api()
        self.assertEqual([p["id"] for p in api["products"]], ["serum-eclat"])
        self.assertNotIn("99999", str(api))
        self.assertEqual(client_beauty().get("/produit/baume-ga/").status_code, 404)

    def test_contrat_mobile(self):
        publication.publier(self.produit, None)
        ZoneLivraison.objects.create(
            marche=self.marche, slug="non-validee", libelle="Kribi", frais=3000, delai="72 h", validee=False
        )
        api = self._api()
        self.assertEqual(api["currency"], "XAF")
        self.assertEqual(api["country"], "CM")
        produit = api["products"][0]
        self.assertEqual(set(produit) >= {"id", "name", "category", "description", "imageUrl", "variants"}, True)
        self.assertTrue(produit["imageUrl"].startswith("http"))
        self.assertEqual(
            produit["variants"], [{"sku": "SERUM-30", "label": "30 ml", "amount": 14500, "available": True}]
        )
        self.assertEqual([z["id"] for z in api["zones"]], ["douala-test"])
        self.assertEqual(api["zones"][0]["fee"], 1500)
        self.assertIsInstance(api["zones"][0]["fee"], int)

    def test_parfum_zones_autorisees_exposees(self):
        parfum = produit_complet(slug="ambre", famille=Famille.PARFUM, sku="AMBRE-30")
        zone(self.marche, slug="yaounde-test", frais=2000)
        publication.publier(parfum, None)
        produit = next(p for p in self._api()["products"] if p["id"] == "ambre")
        self.assertEqual(produit["zoneIds"], ["douala-test"])
        page = client_beauty().get("/produit/ambre/")
        self.assertContains(page, "Douala")
        self.assertNotContains(page, "Yaounde")

    def test_rupture_et_choix_de_variante(self):
        publication.publier(self.produit, None)
        Variante.objects.create(produit=self.produit, sku="SERUM-50", contenance="50 ml")
        Prix.objects.create(variante=Variante.objects.get(sku="SERUM-50"), marche=self.marche, montant=22000)
        page = client_beauty().get("/produit/serum-eclat/?variante=SERUM-50")
        self.assertContains(page, "Rupture de stock pour 50 ml")
        self.assertContains(page, "22 000 FCFA")
        self.assertContains(page, '<meta name="robots" content="noindex">')
        self.assertContains(page, "Indisponible")
        page = client_beauty().get("/produit/serum-eclat/")
        self.assertContains(page, "14 500 FCFA")
        self.assertContains(page, "En stock")

    def test_titre_description_et_categories_vendues_uniquement(self):
        publication.publier(self.produit, None)
        produit_complet(slug="foulard", famille=Famille.TEXTILE, sku="FOULARD-M")  # brouillon
        page = client_beauty().get("/produit/serum-eclat/")
        self.assertContains(page, "<title>Serum Eclat — Soins · NÉVARYS BEAUTY</title>", html=False)
        self.assertContains(page, '<meta name="description" content="Description courte de test.">')
        self.assertEqual(client_beauty().get("/boutique/?cat=vestiaire").status_code, 404)
        self.assertNotContains(client_beauty().get("/boutique/"), "Vestiaire")
        self.assertContains(client_beauty().get("/boutique/?cat=soins"), "Serum Eclat")

    def test_robots(self):
        contenu = client_beauty().get("/robots.txt").content.decode()
        for chemin in ("/panier", "/commande", "/suivi", "/api/"):
            self.assertIn(f"Disallow: {chemin}", contenu)


class MediasWorkshopTests(TestCase):
    def test_visuel_de_brouillon_reserve_a_l_equipe_catalogue(self):
        produit = produit_complet()
        url = url_derive(produit.images.get().media, 320, "nevarys.urls_workshop")
        self.assertEqual(client_workshop().get(url).status_code, 302)  # anonyme → connexion
        catalogue = client_workshop()
        connecter(catalogue, creer_compte(email="c@nevarys.test", role=CATALOGUE))
        reponse = catalogue.get(url)
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("no-store", reponse["Cache-Control"])
        logistique = client_workshop()
        connecter(logistique, creer_compte(email="l@nevarys.test", role=LOGISTIQUE))
        self.assertEqual(logistique.get(url).status_code, 404)
