"""E02 V02 §6 (R-114) : plafond de commandes impayées retenant du stock, par contact. Inactif tant que sa valeur
n'est pas arbitrée (NEVARYS_COMMANDES_IMPAYEES_MAX=0). Données fictives, aucun paiement réel."""

import threading

from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings

from orders import services as commandes
from orders.models import Commande
from payments.tests.outils import catalogue, passer_commande, prestataire_repond

AUTRE_TEL = "+237677000111"


class Inactif(TestCase):
    def test_valeur_par_defaut_aucun_plafond(self):
        from nevarys.settings import base

        self.assertEqual(base.NEVARYS_COMMANDES_IMPAYEES_MAX, 0)

    def test_sans_reglage_le_comportement_est_inchange(self):
        marche, _z, variante = catalogue(stock=10)
        for _i in range(4):
            passer_commande(marche)
        variante.refresh_from_db()
        self.assertEqual(variante.stock_reserve, 4)


@override_settings(NEVARYS_COMMANDES_IMPAYEES_MAX=2)
class Plafond(TestCase):
    def setUp(self):
        self.marche, _z, self.variante = catalogue(stock=10)

    def refus(self, **options):
        with self.assertRaises(commandes.CommandeRefusee) as contexte:
            passer_commande(self.marche, **options)
        self.assertEqual(contexte.exception.code, "plafond")

    def reserve(self):
        self.variante.refresh_from_db()
        return self.variante.stock_reserve

    def test_la_commande_en_trop_est_refusee_sans_reserver(self):
        passer_commande(self.marche)
        passer_commande(self.marche)
        self.refus()
        self.assertEqual((self.reserve(), Commande.objects.count()), (2, 2))

    def test_meme_adresse_e_mail_avec_un_autre_numero(self):
        passer_commande(self.marche)
        passer_commande(self.marche)
        self.refus(telephone=AUTRE_TEL)

    def test_une_commande_payee_ne_compte_plus(self):
        _c, tentative = passer_commande(self.marche)
        passer_commande(self.marche)
        prestataire_repond(tentative, "complete")
        passer_commande(self.marche)
        self.assertEqual(Commande.objects.count(), 3)

    def test_une_commande_refusee_par_le_prestataire_ne_compte_plus(self):
        _c, tentative = passer_commande(self.marche)
        passer_commande(self.marche)
        prestataire_repond(tentative, "failed")
        passer_commande(self.marche)


@override_settings(NEVARYS_COMMANDES_IMPAYEES_MAX=2, NEVARYS_LIMITES_ACTIVES=False)
class Concurrence(TransactionTestCase):
    """Même contact, références différentes : aucun verrou de stock commun, seul le verrou de contact protège."""

    def test_commandes_paralleles_du_meme_contact(self):
        from catalog.tests.fabriques import produit_complet

        marche, _z, _v = catalogue(stock=10, sku="REF-0")
        for i in range(1, 6):
            produit = produit_complet(slug=f"ref-{i}", sku=f"REF-{i}", montant=14500, stock=10)
            produit.statut = "publie"
            produit.save()
        depart, resultats = threading.Barrier(6), []

        def commander(i):
            try:
                depart.wait(timeout=10)
                passer_commande(marche, sku=f"REF-{i}", initier=False)
                resultats.append("creee")
            except commandes.CommandeRefusee as refus:
                resultats.append(refus.code)
            finally:
                connection.close()

        fils = [threading.Thread(target=commander, args=(i,)) for i in range(6)]
        for f in fils:
            f.start()
        for f in fils:
            f.join(timeout=30)
        self.assertEqual(sorted(resultats), ["creee", "creee", "plafond", "plafond", "plafond", "plafond"])
        self.assertEqual(Commande.objects.count(), 2)
