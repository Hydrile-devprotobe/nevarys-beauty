"""P03 V02 F3 / R-150 : GET /api/subscriptions à requêtes constantes, contrat et synchronisation inchangés."""

from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.tests.outils import client_beauty
from boxes.models import Abonnement, Echeance, StatutAbonnement
from customers import services as comptes
from payments import services as paiements
from payments.tests.outils import prestataire_repond

from .test_abonnements import ADRESSE, BaseBox

URL = "/api/subscriptions"


class ListeDesAbonnementsTests(BaseBox):
    def setUp(self):
        super().setUp()
        self.entete = {"HTTP_AUTHORIZATION": f"Bearer {comptes.creer_jeton(self.client_obj)}"}

    def lire(self):
        with CaptureQueriesContext(connection) as requetes:
            reponse = client_beauty().get(URL, **self.entete)
        self.assertEqual(reponse.status_code, 200, reponse.content[:200])
        return reponse.json()["items"], [q["sql"] for q in requetes.captured_queries]

    def ajouter_resilies(self, echeance, nombre):
        """Historique fictif : abonnements résiliés, chacun avec une échéance liée à une commande."""
        for _i in range(nombre):
            a = Abonnement.objects.create(
                client=self.client_obj, formule=self.mensuelle, operateur="mtn", statut="resilie", **ADRESSE(self.zone)
            )
            Echeance.objects.create(
                abonnement=a, numero=1, date_echeance=echeance.date_echeance, commande=echeance.commande
            )

    def test_requetes_constantes_de_1_a_100_elements(self):
        _a, echeance = self.souscrire()
        Abonnement.objects.update(statut=StatutAbonnement.RESILIE)
        _items, une = self.lire()
        self.ajouter_resilies(echeance, 99)
        items, cent = self.lire()
        self.assertEqual(len(items), 100)
        self.assertEqual(len(cent), len(une), f"{len(une)} requêtes pour 1, {len(cent)} pour 100")
        self.assertEqual([s for s in cent if "FOR UPDATE" in s or s.startswith("UPDATE")], [])

    def test_paiement_reussi_applique_a_la_lecture_de_la_liste(self):
        abonnement, echeance = self.souscrire()
        tentative = echeance.commande.tentatives.get()
        paiements.initier(tentative)
        prestataire_repond(tentative, "complete")
        (element,), _s = self.lire()
        self.assertEqual((element["status"], element["payable"]), ("actif", False))
        self.assertIsNotNone(element["nextDueDate"])
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.echeances.count(), 2)

    def test_premier_paiement_perdu_resilie_a_la_lecture_de_la_liste(self):
        _abonnement, echeance = self.souscrire()
        tentative = echeance.commande.tentatives.get()
        paiements.initier(tentative)
        prestataire_repond(tentative, "failed")
        (element,), _s = self.lire()
        self.assertEqual((element["status"], element["canCancel"]), ("resilie", False))

    def test_echeance_payable_la_plus_ancienne(self):
        abonnement, echeance = self.souscrire()
        Echeance.objects.create(
            abonnement=abonnement, numero=2, date_echeance=echeance.date_echeance.replace(year=2031)
        )
        (element,), _s = self.lire()
        self.assertEqual(element["payableFrom"][:4], str(echeance.date_echeance.year))
