"""WORKSHOP : bloc financier (W104–W116), tableau SAV (W117), files de livraison (W050–W056), collections (B016)."""

from django.test import TestCase

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from orders.models import DemandeSAV, StatutSAV
from payments.models import Remboursement
from payments.tests.outils import catalogue, passer_commande, prestataire_repond

PAGES = (
    "/finance/",
    "/finance/transactions/",
    "/finance/remboursements/",
    "/finance/versements/",
    "/finance/historique/",
)


class FinanceTests(TestCase):
    def setUp(self):
        self.marche, _z, self.variante = catalogue(stock=5)
        self.commande, self.tentative = passer_commande(self.marche)
        prestataire_repond(self.tentative, "complete")

    def _client(self, role, email):
        client = client_workshop()
        connecter(client, creer_compte(email=email, role=role))
        return client

    def test_pages_accessibles_a_la_direction(self):
        direction = self._client(DIRECTION, "fin-d@nevarys.test")
        for url in PAGES + (f"/finance/transactions/{self.tentative.pk}/",):
            with self.subTest(url=url):
                self.assertEqual(direction.get(url).status_code, 200)

    def test_pages_fermees_aux_autres_roles(self):
        for i, role in enumerate((LOGISTIQUE, CATALOGUE)):
            client = self._client(role, f"fin-r{i}@nevarys.test")
            for url in PAGES:
                with self.subTest(role=role, url=url):
                    self.assertEqual(client.get(url).status_code, 403)

    def test_transaction_filtrable_sans_donnee_personnelle(self):
        direction = self._client(DIRECTION, "fin-d2@nevarys.test")
        page = direction.get(f"/finance/transactions/?q={self.tentative.reference_marchande}")
        self.assertContains(page, self.tentative.reference_marchande)
        self.assertNotContains(page, "+237699000000")
        self.assertNotContains(
            direction.get("/finance/transactions/?statut=echouee"), self.tentative.reference_marchande
        )

    def test_historique_csv_reconcilie_avec_le_tableau(self):
        direction = self._client(DIRECTION, "fin-d3@nevarys.test")
        csv = direction.get("/finance/historique/?format=csv")
        self.assertEqual(csv["Content-Type"], "text/csv; charset=utf-8")
        lignes = csv.content.decode().strip().splitlines()
        self.assertEqual(len(lignes), 2)
        champs = lignes[1].split(";")
        self.assertEqual(int(champs[1]), 1)
        self.assertEqual(int(champs[5]), self.commande.total)
        page = direction.get("/finance/")
        self.assertContains(page, "Réconcilié")

    def test_remboursement_visible_dans_la_liste_et_l_historique(self):
        direction = self._client(DIRECTION, "fin-d4@nevarys.test")
        direction.post(
            f"/commandes/{self.commande.reference}/",
            {
                "action": "rembourser",
                "rem-montant": "5000",
                "rem-motif": "Pot fêlé",
                "rem-mode": "manuel",
                "rem-moyen": "Transfert MoMo",
                "rem-preuve": "MoMo 1",
            },
        )
        self.assertEqual(Remboursement.objects.count(), 1)
        self.assertContains(direction.get("/finance/remboursements/"), "Pot fêlé")
        champs = direction.get("/finance/historique/?format=csv").content.decode().strip().splitlines()[1].split(";")
        self.assertEqual(int(champs[6]), 5000)

    def test_files_de_livraison(self):
        logistique = self._client(LOGISTIQUE, "fin-l@nevarys.test")
        url = f"/commandes/{self.commande.reference}/"
        for file, attendu in (("enpreparation", False), ("enroute", False)):
            self.assertNotContains(logistique.get(f"/commandes/?file={file}"), self.commande.reference)
            self.assertTrue(attendu is False)
        logistique.post(url, {"action": "preparer"})
        self.assertContains(logistique.get("/commandes/?file=enpreparation"), self.commande.reference)
        logistique.post(url, {"action": "expedier", "exp-transporteur": "Coursier", "exp-numero_suivi": "CT-9"})
        self.assertContains(logistique.get("/commandes/?file=enroute"), self.commande.reference)
        logistique.post(url, {"action": "livrer"})
        self.assertContains(logistique.get("/commandes/?file=livrees"), self.commande.reference)

    def test_file_preparations_bloquees(self):
        logistique = self._client(LOGISTIQUE, "fin-l2@nevarys.test")
        self.assertNotContains(logistique.get("/commandes/?file=bloquees"), self.commande.reference)
        self.commande.statut_logistique = "bloquee"
        self.commande.save(update_fields=["statut_logistique"])
        self.assertContains(logistique.get("/commandes/?file=bloquees"), self.commande.reference)

    def test_tableau_sav(self):
        DemandeSAV.objects.create(numero="SAV-T1", commande=self.commande, type="retour", message="x")
        direction = self._client(DIRECTION, "fin-d5@nevarys.test")
        page = direction.get("/sav/tableau/")
        self.assertContains(page, "Tableau SAV")
        self.assertContains(page, "Ouvertes")
        self.assertEqual(DemandeSAV.objects.exclude(statut=StatutSAV.CLOTUREE).count(), 1)
        self.assertEqual(self._client(CATALOGUE, "fin-c@nevarys.test").get("/sav/tableau/").status_code, 403)

    def test_index_public_des_collections(self):
        page = client_beauty().get("/collections/")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Collections")
