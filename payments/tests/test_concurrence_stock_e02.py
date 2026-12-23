"""E02-A A03 — stock sous concurrence RÉELLE (PostgreSQL, une connexion par fil) : aucune survente, aucun stock négatif,
aucune double libération, quel que soit l'ordre des événements de paiement."""

from datetime import timedelta

from django.db.models import Sum
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from catalog.models import Variante
from orders import services as cs
from orders.models import Commande, StatutReservation
from payments import services as paiements
from payments.models import TentativePaiement
from reservations.tests.test_concurrence import sans_interblocage, simultanement

from .outils import TEL, catalogue, coordonnees, prestataire_repond


class StockSousConcurrenceTests(TransactionTestCase):
    def acheter(self, marche, quantite=1, sku="SERUM-30", cle=None):
        return cs.creer_commande(
            marche,
            [cs.LigneDemandee(sku, quantite)],
            coordonnees(TEL),
            "mtn",
            "web",
            fournisseur="simule",
            cle_idempotence=cle,
            empreinte_requete=cle or "",
        )

    def verifier_stock(self, variante, physique, reserve):
        v = Variante.objects.get(pk=variante.pk)
        self.assertEqual((v.stock_physique, v.stock_reserve), (physique, reserve))
        self.assertGreaterEqual(v.stock_reserve, 0)
        self.assertGreaterEqual(v.stock_physique, v.stock_reserve)
        actives = v.reservations.filter(statut=StatutReservation.ACTIVE).aggregate(n=Sum("quantite"))["n"] or 0
        self.assertEqual(v.stock_reserve, actives, "le stock réservé égale la somme des réservations actives")

    def test_rafale_vingt_acheteurs_cinq_unites(self):
        marche, _z, variante = catalogue(stock=5)
        sorties = simultanement(*[lambda: self.acheter(marche) for _ in range(20)])
        sans_interblocage(sorties)
        refus = [e for _r, e in sorties if e]
        self.assertEqual(len(refus), 15)
        self.assertTrue(all(isinstance(e, cs.CommandeRefusee) and e.code == "stock" for e in refus), refus)
        self.assertEqual(Commande.objects.count(), 5)
        self.verifier_stock(variante, 5, 5)

    def test_quantites_melangees_jamais_au_dela_du_stock(self):
        marche, _z, variante = catalogue(stock=7)
        sorties = simultanement(*[lambda q=1 + i % 3: self.acheter(marche, q) for i in range(12)])
        sans_interblocage(sorties)
        vendu = sum(1 + i % 3 for i, (_r, e) in enumerate(sorties) if e is None)
        self.assertLessEqual(vendu, 7)
        self.verifier_stock(variante, 7, vendu)

    def _payable(self, stock=3):
        marche, _z, variante = catalogue(stock=stock)
        commande = self.acheter(marche)
        return marche, variante, commande, paiements.initier(commande.tentatives.get())

    def test_double_liberation_concurrente(self):
        """Échec notifié, relecture et réconciliation simultanés : le stock n'est rendu qu'une fois."""
        _m, variante, commande, t = self._payable()
        prestataire_repond(t, "failed", notifier=False)
        sorties = simultanement(*[lambda: paiements.verifier(TentativePaiement.objects.get(pk=t.pk)) for _ in range(6)])
        sans_interblocage(sorties)
        self.assertEqual([e for _r, e in sorties if e], [])
        self.verifier_stock(variante, 3, 0)
        self.assertEqual(commande.reservations.filter(statut=StatutReservation.LIBEREE).count(), 1)

    def test_paiement_confirme_en_double_ne_sort_le_stock_qu_une_fois(self):
        _m, variante, commande, t = self._payable()
        prestataire_repond(t, "complete", notifier=False)
        sorties = simultanement(*[lambda: paiements.verifier(TentativePaiement.objects.get(pk=t.pk)) for _ in range(6)])
        sans_interblocage(sorties)
        self.assertEqual([e for _r, e in sorties if e], [])
        self.verifier_stock(variante, 2, 0)
        self.assertEqual(variante.mouvements.filter(type="vente").count(), 1)

    @override_settings(NEVARYS_PAIEMENT_DELAI_VERIFICATION=0)
    def test_paiement_tardif_contre_expiration(self):
        """La réservation expire pendant que le prestataire confirme : soit vendu, soit rendu, jamais les deux."""
        _m, variante, commande, t = self._payable()
        Commande.objects.filter(pk=commande.pk).update(reservation_expire_le=timezone.now() - timedelta(minutes=1))
        prestataire_repond(t, "complete", notifier=False)
        sorties = simultanement(
            paiements.reconcilier,
            lambda: paiements.verifier(TentativePaiement.objects.get(pk=t.pk)),
            paiements.reconcilier,
        )
        sans_interblocage(sorties)
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, "paye")
        self.verifier_stock(variante, 2, 0)

    def test_achats_et_liberations_entremeles(self):
        """Le stock rendu par un échec est revendable, sans dérive après la rafale."""
        marche, variante, _c, t = self._payable(stock=2)
        prestataire_repond(t, "failed", notifier=False)
        sorties = simultanement(
            lambda: paiements.verifier(TentativePaiement.objects.get(pk=t.pk)),
            *[lambda: self.acheter(marche) for _ in range(6)],
        )
        sans_interblocage(sorties)
        reussies = sum(1 for r, e in sorties[1:] if e is None)
        self.assertIn(reussies, (1, 2))  # selon que la libération passe avant ou après les achats
        self.verifier_stock(variante, 2, reussies)
