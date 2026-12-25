"""V6 — complétude des interfaces : Réglages, création de collection, visuel de collection,
liens des aperçus, administration des catégories. Données réelles uniquement, permissions serveur."""

from unittest import mock

from django.conf import settings
from django.test import TestCase, override_settings

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from campaigns.tests.test_campagnes import campagne, collection_publiee, douala
from catalog import publication
from catalog.models import Categorie, Collection, Statut
from catalog.tests.fabriques import marche_cm, produit_complet, visuel, zone
from operations.models import AuditEvent
from orders.models import Politique


def connecte(role, email):
    client = client_workshop()
    connecter(client, creer_compte(email=email, role=role))
    return client


class ReglagesTests(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        self.zone = zone(self.marche, slug="douala-centre", frais=1500)
        zone(self.marche, slug="yaounde-test", frais=2000, validee=False)
        Politique.objects.create(marche=self.marche, type="cgv", version="2026-11", titre="CGV", contenu="…")

    def test_direction_voit_marche_zones_et_textes(self):
        page = connecte(DIRECTION, "d@nevarys.test").get("/reglages/")
        self.assertEqual(page.status_code, 200)
        html = page.content.decode()
        for attendu in (
            "Marché actif",
            "Cameroun",
            "Africa/Douala",
            "Douala",
            "1 500\xa0FCFA",
            "À valider",
            "Provisoire",
        ):
            self.assertIn(attendu, html)
        self.assertIn(f"/admin/catalog/zonelivraison/{self.zone.pk}/change/", html)
        self.assertNotIn("arrive au lot", html.lower())

    @override_settings(NEVARYS_PAIEMENT_ADAPTATEUR="notchpay", NOTCHPAY_PUBLIC_KEY="pk_test.CLE-PUBLIQUE-FICTIVE")
    def test_aucun_secret_affiche_seulement_le_mode(self):
        html = connecte(DIRECTION, "d@nevarys.test").get("/reglages/").content.decode()
        self.assertIn("Clés de test", html)
        self.assertNotIn("CLE-PUBLIQUE-FICTIVE", html)

    def test_catalogue_et_logistique_refuses(self):
        self.assertEqual(connecte(CATALOGUE, "c@nevarys.test").get("/reglages/").status_code, 403)
        self.assertEqual(connecte(LOGISTIQUE, "l@nevarys.test").get("/reglages/").status_code, 403)

    def test_module_disponible_au_tableau_de_bord(self):
        html = connecte(DIRECTION, "d@nevarys.test").get("/").content.decode()
        self.assertNotIn("Arrive au lot", html)
        self.assertIn('href="/reglages/"', html)


class NouvelleCollectionTests(TestCase):
    def setUp(self):
        zone(marche_cm())
        self.catalogue = connecte(CATALOGUE, "c@nevarys.test")

    def test_creation_en_brouillon_tracee_et_invisible_sur_beauty(self):
        self.assertContains(self.catalogue.get("/collections/"), 'href="/collections/nouvelle/"')
        reponse = self.catalogue.post("/collections/nouvelle/", {"nom": "Rituel du soir", "surtitre": "Collection"})
        obj = Collection.objects.get(nom="Rituel du soir")
        self.assertRedirects(reponse, f"/collections/{obj.pk}/", fetch_redirect_response=False)
        self.assertEqual((obj.statut, obj.slug), (Statut.BROUILLON, "rituel-du-soir"))
        self.assertTrue(AuditEvent.objects.filter(action="collection_creee", cible_id=str(obj.pk)).exists())
        self.assertEqual(client_beauty().get("/collection/rituel-du-soir/").status_code, 404)
        self.catalogue.post("/collections/nouvelle/", {"nom": "Rituel du soir", "surtitre": "Collection"})
        self.assertTrue(Collection.objects.filter(slug="rituel-du-soir-2").exists())

    def test_nom_obligatoire(self):
        reponse = self.catalogue.post("/collections/nouvelle/", {"nom": "", "surtitre": "Collection"})
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(Collection.objects.exists())

    def test_logistique_refusee(self):
        client = connecte(LOGISTIQUE, "l@nevarys.test")
        self.assertEqual(client.get("/collections/nouvelle/").status_code, 403)
        self.assertEqual(client.post("/collections/nouvelle/", {"nom": "X"}).status_code, 403)

    def test_visuel_choisi_parmi_les_visuels_documentes(self):
        documente = visuel()
        obj = Collection.objects.create(nom="Éclat", slug="eclat")
        page = self.catalogue.get(f"/collections/{obj.pk}/").content.decode()
        self.assertIn(f'value="{documente.pk}"', page)
        self.catalogue.post(
            f"/collections/{obj.pk}/",
            {
                "nom": "Éclat",
                "surtitre": "Collection",
                "visuel": documente.pk,
                "produits-TOTAL_FORMS": 0,
                "produits-INITIAL_FORMS": 0,
            },
        )
        obj.refresh_from_db()
        self.assertEqual(obj.visuel, documente)


class ApercuLiensTests(TestCase):
    def test_liens_de_l_apercu_vers_beauty(self):
        zone(marche_cm())
        objet = campagne(collection_publiee(), douala(2027, 2, 1), douala(2027, 2, 8))
        html = connecte(CATALOGUE, "c@nevarys.test").get(f"/campagnes/{objet.pk}/apercu/").content.decode()
        apercu = html[html.index("cadre-apercu") :]
        self.assertNotIn('href="/produit/', apercu)
        self.assertNotIn('href="/boutique/', apercu)
        self.assertIn(f'href="{settings.NEVARYS_BEAUTY_URL}/produit/', apercu)
        self.assertIn('target="_blank" rel="noopener"', apercu)

    def test_liens_de_l_ouverture_sur_la_fiche_campagne_vers_beauty(self):
        zone(marche_cm())
        objet = campagne(collection_publiee(), douala(2027, 2, 1), douala(2027, 2, 8))
        html = connecte(CATALOGUE, "c@nevarys.test").get(f"/campagnes/{objet.pk}/").content.decode()
        self.assertNotIn('href="/collection/', html)
        self.assertNotIn('href="/boutique/', html)
        self.assertIn(f'href="{settings.NEVARYS_BEAUTY_URL}/collection/rituel-eclat/"', html)

    def test_liens_de_l_apercu_fiche_vers_beauty(self):
        zone(marche_cm())
        produit = produit_complet(slug="serum-eclat")
        html = connecte(CATALOGUE, "c@nevarys.test").get(f"/catalogue/{produit.pk}/apercu/").content.decode()
        apercu = html[html.index("cadre-apercu") :]
        self.assertNotIn('href="/boutique/', apercu)


class AdministrationCategorieTests(TestCase):
    def test_edition_d_une_categorie_utilisee(self):
        zone(marche_cm())
        publication.publier(produit_complet(slug="serum-eclat"), None)
        categorie = Categorie.objects.get(slug="soins")
        page = connecte(DIRECTION, "d@nevarys.test").get(f"/admin/catalog/categorie/{categorie.pk}/change/")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "soins")  # slug affiché en lecture seule


class ListesCompletesTests(TestCase):
    """Les listes ne masquent plus silencieusement des commandes au-delà d'un plafond."""

    def setUp(self):
        from payments.tests.outils import catalogue, passer_commande

        self.marche, _z, _v = catalogue(stock=200)
        self.passer = passer_commande

    def test_commandes_paginees_avec_filtres_conserves(self):
        for _ in range(55):
            self.passer(self.marche)
        client = connecte(LOGISTIQUE, "l@nevarys.test")
        page1 = client.get("/commandes/?file=attente").content.decode()
        self.assertIn("Page 1 sur 3", page1)  # E02-I : vingt commandes par page
        self.assertIn("?file=attente&amp;page=2", page1)
        page3 = client.get("/commandes/?file=attente&page=3").content.decode()
        self.assertIn("Page 3 sur 3", page3)

    def test_rapprochement_totaux_et_export_sur_toute_la_periode(self):
        from payments.tests.outils import prestataire_repond
        from workshop import commandes

        for _ in range(3):
            _commande, tentative = self.passer(self.marche)
            prestataire_repond(tentative, "complete")
        client = connecte(DIRECTION, "d@nevarys.test")
        with mock.patch.object(commandes, "AFFICHAGE_RAPPROCHEMENT", 2):
            html = client.get("/rapprochement/").content.decode()
            export = client.get("/rapprochement/?export=csv").content.decode()
        self.assertIn("3 paiements sur la période", html)
        self.assertEqual(len(export.strip().splitlines()), 4)  # en-tête + 3 lignes, malgré l'affichage limité
