"""WORKSHOP : logistique, anomalies, remboursements, rapprochement, SAV."""

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_workshop, connecter, creer_compte
from catalog.models import Variante
from inventory.models import MouvementStock, TypeMouvement
from operations.models import OutboxMessage
from orders.models import Commande, DemandeSAV, StatutSAV
from payments.models import Remboursement
from payments.tests.outils import catalogue, passer_commande, prestataire_repond


class CommandesWorkshopTests(TestCase):
    def setUp(self):
        self.marche, _z, self.variante = catalogue(stock=3)
        self.commande, self.tentative = passer_commande(self.marche)
        prestataire_repond(self.tentative, "complete")

    def _client(self, role, email):
        client = client_workshop()
        connecter(client, creer_compte(email=email, role=role))
        return client

    def test_flux_logistique_et_courriels(self):
        client = self._client(LOGISTIQUE, "l@nevarys.test")
        url = f"/commandes/{self.commande.reference}/"
        page = client.get(url)
        self.assertContains(page, "+237699000000")  # Logistique voit les coordonnées
        client.post(url, {"action": "preparer"})
        self.assertContains(
            client.post(url, {"action": "expedier", "exp-transporteur": ""}, follow=True), "Indiquez le transporteur"
        )
        client.post(url, {"action": "expedier", "exp-transporteur": "Coursier test", "exp-numero_suivi": "CT-1"})
        client.post(url, {"action": "livrer"})
        self.commande.refresh_from_db()
        self.assertEqual((self.commande.statut_logistique, self.commande.numero_suivi), ("livree", "CT-1"))
        types = set(OutboxMessage.objects.values_list("type", flat=True))
        self.assertEqual(types, {"recu", "expedition", "livraison"})
        self.assertEqual(client.post(url, {"action": "rembourser"}).status_code, 403)  # Logistique ne rembourse pas

    def test_preparation_impossible_sans_paiement_confirme(self):
        commande, _t = passer_commande(self.marche)
        client = self._client(LOGISTIQUE, "l2@nevarys.test")
        reponse = client.post(f"/commandes/{commande.reference}/", {"action": "preparer"}, follow=True)
        self.assertContains(reponse, "paiement non confirmé")
        commande.refresh_from_db()
        self.assertEqual(commande.statut_logistique, "aucune")

    def test_catalogue_exclu_des_commandes_et_coordonnees(self):
        client = self._client(CATALOGUE, "c@nevarys.test")
        for url in ("/commandes/", f"/commandes/{self.commande.reference}/", "/rapprochement/", "/sav/"):
            with self.subTest(url=url):
                self.assertEqual(client.get(url).status_code, 403)

    def test_succes_tardif_resolution_par_la_direction(self):
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "expired")
        prestataire_repond(tentative, "complete")
        logistique = self._client(LOGISTIQUE, "l3@nevarys.test")
        page = logistique.get(f"/commandes/{commande.reference}/")
        self.assertContains(page, "Ne pas préparer")
        self.assertEqual(
            logistique.post(f"/commandes/{commande.reference}/", {"action": "reaffecter"}).status_code, 403
        )
        direction = self._client(DIRECTION, "d@nevarys.test")
        direction.post(f"/commandes/{commande.reference}/", {"action": "reaffecter"})
        commande.refresh_from_db()
        self.assertEqual((commande.statut_paiement, commande.statut_logistique), ("paye", "a_preparer"))

    def test_cloture_refusee_si_le_prestataire_indique_un_succes(self):
        commande, tentative = passer_commande(self.marche, telephone="+237699000009")  # à vérifier
        direction = self._client(DIRECTION, "d2@nevarys.test")
        direction.post(f"/commandes/{commande.reference}/", {"action": "cloturer", "motif": "Vérifié chez Notch"})
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, "expire")
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_reserve, 0)

    def test_remboursement_manuel_depuis_workshop(self):
        direction = self._client(DIRECTION, "d3@nevarys.test")
        url = f"/commandes/{self.commande.reference}/"
        self.assertContains(direction.get(url), "capacité non validée")
        reponse = direction.post(
            url,
            {
                "action": "rembourser",
                "rem-montant": "5000",
                "rem-motif": "Pot fêlé",
                "rem-mode": "manuel",
                "rem-moyen": "Transfert MoMo",
                "rem-preuve": "",
            },
            follow=True,
        )
        self.assertContains(reponse, "preuve est obligatoire")
        direction.post(
            url,
            {
                "action": "rembourser",
                "rem-montant": "5000",
                "rem-motif": "Pot fêlé",
                "rem-mode": "manuel",
                "rem-moyen": "Transfert MoMo",
                "rem-preuve": "MoMo 778899",
            },
        )
        self.assertEqual(Remboursement.objects.get().statut, "execute")

    def test_rapprochement_import_et_export(self):
        direction = self._client(DIRECTION, "d4@nevarys.test")
        csv = (
            "reference_versement,date,reference,montant,commission\n"
            f"VRS-9,2026-11-24,{self.tentative.reference_marchande},16000,320\n"
        ).encode()
        direction.post(
            "/rapprochement/",
            {"fournisseur": "simule", "fichier": SimpleUploadedFile("v.csv", csv, content_type="text/csv")},
        )
        page = direction.get("/rapprochement/")
        self.assertContains(page, "Rapproché")
        export = direction.get("/rapprochement/?export=csv").content.decode()
        self.assertIn(self.tentative.reference_marchande, export)
        self.assertIn("16000,320,15680,0,0,VRS-9,rapproche", export)
        self.assertNotIn("699000000", export)  # aucune coordonnée dans l'export

    def test_retour_hors_stock_jusqu_a_inspection(self):
        demande = DemandeSAV.objects.create(
            numero="SAV-TEST01",
            commande=self.commande,
            type="retour",
            message="Pot abîmé",
            articles=[{"sku": "SERUM-30", "quantite": 1}],
        )
        logistique = self._client(LOGISTIQUE, "l4@nevarys.test")
        url = f"/sav/{demande.numero}/"
        avant = Variante.objects.get(pk=self.variante.pk).stock_physique
        logistique.post(url, {"action": "statut", "statut": StatutSAV.RETOUR_RECU, "resolution": "Colis reçu"})
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_physique, avant)  # pas encore vendable
        logistique.post(url, {"action": "inspecter", "decision-SERUM-30": "remettre", "quantite-SERUM-30": "1"})
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_physique, avant + 1)
        self.assertTrue(
            MouvementStock.objects.filter(type=TypeMouvement.RETOUR_INSPECTE, motif__startswith="SAV-TEST01").exists()
        )
        demande.refresh_from_db()
        self.assertEqual(demande.statut, StatutSAV.CLOTUREE)

    def test_commande_et_suivi_sans_donnee_personnelle_dans_les_url(self):
        self.assertNotIn("@", self.tentative.reference_marchande)
        commande = Commande.objects.get(pk=self.commande.pk)
        self.assertRegex(commande.reference, r"^NV-[2-9A-Z]{6}$")


class CommandeMobileTests(TestCase):
    """Une commande de l'application suit les mêmes statuts et règles de stock qu'une commande web."""

    def test_commande_mobile_payee_visible_avec_les_memes_regles(self):
        from accounts.tests.outils import client_beauty
        from payments.models import TentativePaiement
        from payments.tests.outils import corps_api

        marche, _z, variante = catalogue(stock=2)
        web, tentative_web = passer_commande(marche)
        prestataire_repond(tentative_web, "complete")
        donnees = (
            client_beauty()
            .post(
                "/api/checkouts", corps_api(), content_type="application/json", HTTP_IDEMPOTENCY_KEY="cle-mobile-ws-1"
            )
            .json()
        )
        mobile = Commande.objects.get(pk=donnees["id"])
        variante.refresh_from_db()
        self.assertEqual((variante.stock_physique, variante.stock_reserve), (1, 1))  # vente web + réservation app
        prestataire_repond(TentativePaiement.objects.get(commande=mobile), "complete", notifier=False)
        client_beauty().get(f"/api/checkouts/{mobile.pk}", HTTP_AUTHORIZATION=f"Bearer {donnees['token']}")
        mobile.refresh_from_db()
        web.refresh_from_db()
        variante.refresh_from_db()
        self.assertEqual(
            (mobile.statut_paiement, mobile.statut_logistique), (web.statut_paiement, web.statut_logistique)
        )
        self.assertEqual((variante.stock_physique, variante.stock_reserve), (0, 0))
        self.assertEqual(MouvementStock.objects.filter(variante=variante, type=TypeMouvement.VENTE).count(), 2)
        client = client_workshop()
        connecter(client, creer_compte(email="l@nevarys.test", role=LOGISTIQUE))
        liste = client.get("/commandes/?file=apreparer")
        self.assertContains(liste, mobile.reference)
        self.assertContains(liste, "Application mobile")
        self.assertContains(liste, "Boutique web")
        detail = client.get(f"/commandes/{mobile.reference}/")
        self.assertContains(detail, "Paiement confirmé")
        self.assertContains(detail, "Application mobile")
