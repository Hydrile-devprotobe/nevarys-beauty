"""Stock : ajustements motivés, lots, cohérence et concurrence (PostgreSQL)."""

import threading

from django.core.exceptions import ValidationError
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase

from catalog.tests.fabriques import produit_complet
from inventory import services
from inventory.models import LotFournisseur, MouvementStock, TypeMouvement


class AjustementTests(TestCase):
    def setUp(self):
        self.variante = produit_complet(stock=5).variantes.get()

    def test_stock_coherent_apres_ajustements(self):
        services.ajuster(self.variante.pk, 7, TypeMouvement.CORRECTION, "Inventaire")
        services.ajuster(self.variante.pk, -2, TypeMouvement.CASSE, "Flacon cassé")
        self.variante.refresh_from_db()
        self.assertEqual(self.variante.stock_physique, 10)
        self.assertTrue(services.coherent(self.variante))
        dernier = MouvementStock.objects.filter(variante=self.variante).first()
        self.assertEqual((dernier.quantite, dernier.stock_apres, dernier.motif), (-2, 10, "Flacon cassé"))

    def test_motif_obligatoire(self):
        with self.assertRaisesMessage(ValidationError, "motif est obligatoire"):
            services.ajuster(self.variante.pk, 1, TypeMouvement.CORRECTION, "  ")

    def test_sortie_superieure_au_stock_refusee(self):
        with self.assertRaisesMessage(ValidationError, "Stock insuffisant"):
            services.ajuster(self.variante.pk, -6, TypeMouvement.CASSE, "Erreur")
        self.variante.refresh_from_db()
        self.assertEqual(self.variante.stock_physique, 5)
        self.assertTrue(services.coherent(self.variante))

    def test_stock_reserve_protege(self):
        type(self.variante).objects.filter(pk=self.variante.pk).update(stock_reserve=4)
        with self.assertRaises(ValidationError):
            services.ajuster(self.variante.pk, -2, TypeMouvement.CASSE, "Casse")

    def test_reception_de_lot_trace(self):
        lot = services.recevoir_lot(self.variante.pk, "L-2611", 12, "Fournisseur A")
        self.variante.refresh_from_db()
        self.assertEqual(self.variante.stock_physique, 17)
        self.assertEqual(lot.quantite_restante, 12)
        self.assertEqual(MouvementStock.objects.get(lot=lot).type, TypeMouvement.RECEPTION)
        with self.assertRaisesMessage(ValidationError, "existe déjà"):
            services.recevoir_lot(self.variante.pk, "L-2611", 3, "Fournisseur A")
        self.assertEqual(LotFournisseur.objects.count(), 1)


class ConcurrenceTests(TransactionTestCase):
    def test_deux_sorties_simultanees_du_dernier_article(self):
        variante = produit_complet(stock=1).variantes.get()
        resultats, depart = [], threading.Barrier(2)

        def sortir():
            depart.wait()
            try:
                services.ajuster(variante.pk, -1, TypeMouvement.CASSE, "Sortie concurrente")
                resultats.append("ok")
            except ValidationError:
                resultats.append("refus")
            finally:
                close_old_connections()

        fils = [threading.Thread(target=sortir) for _ in range(2)]
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        self.assertEqual(sorted(resultats), ["ok", "refus"])
        variante.refresh_from_db()
        self.assertEqual(variante.stock_physique, 0)
        self.assertTrue(services.coherent(variante))
