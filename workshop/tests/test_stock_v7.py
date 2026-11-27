"""V7 L6 — vues de stock : filtres bas/rupture, mouvements globaux, réservations, lots (W040–W045)."""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_workshop, connecter, creer_compte
from catalog import publication
from catalog.models import Variante
from catalog.tests.fabriques import marche_cm, produit_complet, zone
from inventory import services
from inventory.models import LotFournisseur, TypeMouvement
from payments.tests.outils import catalogue, passer_commande


def connecte(role, email):
    client = client_workshop()
    connecter(client, creer_compte(email=email, role=role))
    return client


class FiltresStockTests(TestCase):
    def setUp(self):
        marche = marche_cm()
        zone(marche)
        self.ok = produit_complet(slug="serum-ok", sku="OK-1", stock=50)
        self.bas = produit_complet(slug="serum-bas", sku="BAS-1", stock=3)
        self.rupture = produit_complet(slug="serum-rupture", sku="RUP-1", stock=0)
        Variante.objects.filter(sku="BAS-1").update(seuil_alerte=5)
        for p in (self.ok, self.bas, self.rupture):
            publication.publier(p, None)
        self.client_ = connecte(LOGISTIQUE, "l@nevarys.test")

    def test_filtre_stock_bas(self):
        html = self.client_.get("/stock/?filtre=bas").content.decode()
        self.assertIn("BAS-1", html)
        self.assertNotIn("OK-1", html)
        self.assertNotIn("RUP-1", html)

    def test_filtre_rupture(self):
        html = self.client_.get("/stock/?filtre=rupture").content.decode()
        self.assertIn("RUP-1", html)
        self.assertNotIn("OK-1", html)
        self.assertNotIn("BAS-1", html)

    def test_onglets_des_vues_de_stock(self):
        html = self.client_.get("/stock/").content.decode()
        for lien in ("/stock/mouvements/", "/stock/reservations/", "/stock/lots/"):
            self.assertIn(f'href="{lien}"', html)


class VuesGlobalesStockTests(TestCase):
    def setUp(self):
        self.marche, _zone, self.variante = catalogue(stock=10)
        services.ajuster(self.variante.pk, -1, TypeMouvement.CASSE, "Flacon cassé à la réception")
        self.commande, _t = passer_commande(self.marche)
        self.logistique = connecte(LOGISTIQUE, "l@nevarys.test")

    def test_mouvements_globaux_avec_filtre_et_motif(self):
        html = self.logistique.get("/stock/mouvements/").content.decode()
        self.assertIn("Flacon cassé à la réception", html)
        self.assertIn("Stock de test", html)  # le mouvement initial figure dans le journal global
        filtre = self.logistique.get("/stock/mouvements/?type=casse").content.decode()
        self.assertIn("Flacon cassé", filtre)
        self.assertNotIn("Stock de test", filtre)  # mouvement initial exclu par le filtre
        self.assertEqual(self.logistique.get("/stock/mouvements/?type=nimporte").status_code, 200)

    def test_reservations_actives_sans_donnee_personnelle(self):
        html = self.logistique.get("/stock/reservations/").content.decode()
        self.assertIn(self.commande.reference, html)
        self.assertIn(f'href="/commandes/{self.commande.reference}/"', html)  # Logistique voit les commandes
        self.assertNotIn(self.commande.telephone, html)
        self.assertNotIn(self.commande.email, html)
        self.assertNotIn(
            self.commande.reference, self.logistique.get("/stock/reservations/?statut=liberee").content.decode()
        )

    def test_reservations_sans_lien_commande_pour_un_role_sans_droit(self):
        # Le rôle Catalogue n'a pas voir_stock : refus total (pas de fuite par cette vue).
        catalogue_client = connecte(CATALOGUE, "c@nevarys.test")
        for url in ("/stock/mouvements/", "/stock/reservations/", "/stock/lots/"):
            self.assertEqual(catalogue_client.get(url).status_code, 403, url)

    def test_lots_globaux_restants_et_expires(self):
        services.recevoir_lot(
            self.variante.pk, "LOT-A", 5, "Fournisseur A", peremption=timezone.localdate() + timedelta(days=200)
        )
        services.recevoir_lot(
            self.variante.pk, "LOT-B", 4, "Fournisseur B", peremption=timezone.localdate() - timedelta(days=3)
        )
        html = self.logistique.get("/stock/lots/").content.decode()
        self.assertIn("LOT-A", html)
        self.assertIn("LOT-B", html)
        self.assertIn("Expiré", html)
        expires = self.logistique.get("/stock/lots/?filtre=expires").content.decode()
        self.assertIn("LOT-B", expires)
        self.assertNotIn("LOT-A", expires)
        LotFournisseur.objects.filter(numero="LOT-A").update(quantite_restante=0)
        self.assertNotIn("LOT-A", self.logistique.get("/stock/lots/").content.decode())
        self.assertIn("LOT-A", self.logistique.get("/stock/lots/?filtre=tous").content.decode())

    def test_direction_voit_tout_et_lecture_seule(self):
        direction = connecte(DIRECTION, "d@nevarys.test")
        for url in ("/stock/mouvements/", "/stock/reservations/", "/stock/lots/"):
            self.assertEqual(direction.get(url).status_code, 200, url)
        self.assertEqual(direction.post("/stock/mouvements/", {}).status_code, 405)  # aucune écriture
