"""Achat invité web et API mobile."""

from django.core import mail
from django.test import TestCase

from accounts.tests.outils import client_beauty
from operations.outbox import traiter_file
from orders import services as commandes
from orders.models import Commande, DemandeSAV, StatutPaiement
from payments.models import PaiementSimule, TentativePaiement
from payments.tests.outils import catalogue, corps_api, passer_commande, prestataire_repond

DONNEES = {
    "zone": "douala-pilote",
    "quartier": "Akwa",
    "repere": "",
    "nom": "Client Test",
    "telephone": "6 99 00 00 00",
    "email": "client@example.com",
    "operateur": "mtn",
    "cgv": "on",
}


class AchatWebTests(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=2)
        self.client = client_beauty()

    def _remplir_panier(self):
        self.client.post("/panier/ajouter/", {"sku": "SERUM-30"})

    def test_parcours_complet_et_reprise(self):
        self._remplir_panier()
        self.assertContains(self.client.get("/panier/"), "14 500 FCFA")
        reponse = self.client.post("/commande/", {**DONNEES, "total_attendu": "16000"})
        commande = Commande.objects.get()
        tentative = commande.tentatives.get()
        self.assertRedirects(reponse, tentative.url_paiement, fetch_redirect_response=False)
        self.assertEqual((commande.telephone, commande.total, commande.canal), ("+237699000000", 16000, "web"))
        self.assertIsNotNone(commande.cgv_acceptees_le)
        # Le paramètre de retour n'est jamais cru : sans autorisation, rien n'est confirmé.
        retour = self.client.get(f"/commande/retour/?reference={tentative.reference_marchande}&status=complete")
        jeton = commandes.jeton_de(commande)
        self.assertRedirects(retour, f"/suivi/{jeton}/", fetch_redirect_response=False)
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.EN_ATTENTE)
        page = self.client.get(f"/suivi/{jeton}/")
        self.assertContains(page, "Paiement en attente")
        self.assertContains(page, "Ouvrir le paiement Mobile Money")
        self.assertNotContains(page, "+237699000000")
        # Page du prestataire simulé : autorisation, puis retour.
        self.client.post(f"/paiement-simule/{tentative.reference_fournisseur}/", {"action": "autoriser"})
        nouvel_appareil = client_beauty()  # coupure : autre navigateur, sans session
        page = nouvel_appareil.get(f"/suivi/{jeton}/")
        self.assertContains(page, "Paiement confirmé")
        self.assertContains(page, "En préparation")
        # Pas de « no-referrer » : il ferait envoyer « Origin: null » et casserait la protection CSRF.
        self.assertNotEqual(page.get("Referrer-Policy"), "no-referrer")
        self.assertEqual(nouvel_appareil.get(f"/suivi/{jeton}/statut/").json()["statut"], "paid")
        self.assertEqual(client_beauty().get("/suivi/jeton-invente/").status_code, 404)
        traiter_file()
        self.assertEqual(len(mail.outbox), 1)

    def test_retrouver_par_reference_et_telephone(self):
        marche_commande, _t = passer_commande(self.marche)
        reponse = client_beauty().post("/suivi/", {"reference": marche_commande.reference, "telephone": "699000000"})
        self.assertRedirects(reponse, f"/suivi/{commandes.jeton_de(marche_commande)}/", fetch_redirect_response=False)
        client = client_beauty()
        for _ in range(5):
            client.post("/suivi/", {"reference": "NV-AAAAAA", "telephone": "699000000"})
        self.assertContains(
            client.post("/suivi/", {"reference": marche_commande.reference, "telephone": "699000000"}), "Trop d’essais"
        )

    def test_validations_coordonnees(self):
        self._remplir_panier()
        cas = {
            "telephone": ("12345", "numéro camerounais valide"),
            "quartier": ("__autre", "Nous ne livrons pas encore ce quartier"),
            "zone": ("kribi", "Sélectionnez un choix valide"),
        }
        for champ, (valeur, message) in cas.items():
            with self.subTest(champ=champ):
                reponse = self.client.post("/commande/", {**DONNEES, champ: valeur})
                self.assertContains(reponse, message)
        self.assertContains(self.client.post("/commande/", {**DONNEES, "cgv": ""}), "Acceptez les conditions")
        self.assertFalse(Commande.objects.exists())

    def test_total_modifie_demande_confirmation(self):
        self._remplir_panier()
        reponse = self.client.post("/commande/", {**DONNEES, "total_attendu": "15000"})
        self.assertContains(reponse, "Le prix a changé")
        self.assertFalse(Commande.objects.exists())

    def test_echec_puis_retour_au_panier(self):
        self._remplir_panier()
        self.client.post("/commande/", DONNEES)
        commande = Commande.objects.get()
        tentative = commande.tentatives.get()
        self.client.post(f"/paiement-simule/{tentative.reference_fournisseur}/", {"action": "refuser"})
        jeton = commandes.jeton_de(commande)
        self.assertContains(self.client.get(f"/suivi/{jeton}/"), "Paiement refusé")
        self.assertRedirects(
            self.client.post(f"/suivi/{jeton}/", {"action": "panier"}), "/panier/", fetch_redirect_response=False
        )
        self.assertContains(self.client.get("/panier/"), "Serum Test")

    def test_demande_sav_horodatee_avec_accuse(self):
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "complete")
        jeton = commandes.jeton_de(commande)
        self.client.post(
            f"/suivi/{jeton}/sav/", {"type": "retour", "message": "Pot abîmé à la livraison.", "article-SERUM-30": "1"}
        )
        demande = DemandeSAV.objects.get()
        self.assertEqual(demande.articles, [{"sku": "SERUM-30", "quantite": 1}])
        traiter_file()
        sujets = [m.subject for m in mail.outbox]
        self.assertTrue(any(demande.numero in s for s in sujets))

    def test_page_simulee_absente_hors_simulation(self):
        _c, tentative = passer_commande(self.marche)
        with self.settings(NEVARYS_PAIEMENT_ADAPTATEUR="notchpay"):
            self.assertEqual(
                client_beauty().get(f"/paiement-simule/{tentative.reference_fournisseur}/").status_code, 404
            )


class ApiMobileTests(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=2)
        self.client = client_beauty()

    def _post(self, corps, cle="cle-idempotence-0001"):
        return self.client.post("/api/checkouts", corps, content_type="application/json", HTTP_IDEMPOTENCY_KEY=cle)

    def test_creation_et_double_soumission(self):
        premiere = self._post(corps_api())
        self.assertEqual(premiere.status_code, 201)
        donnees = premiere.json()
        self.assertEqual((donnees["status"], donnees["amount"], donnees["currency"]), ("pending", 16000, "XAF"))
        self.assertIn("/paiement-simule/", donnees["paymentUrl"])
        seconde = self._post(corps_api())
        self.assertEqual(seconde.status_code, 200)
        self.assertEqual(seconde.json()["id"], donnees["id"])
        self.assertEqual(seconde.json()["token"], donnees["token"])
        self.assertEqual(
            (Commande.objects.count(), TentativePaiement.objects.count(), PaiementSimule.objects.count()), (1, 1, 1)
        )
        self.assertEqual(self._post(corps_api(quantite=2)).status_code, 422)  # même clé, autres données
        self.assertEqual(self._post(corps_api(), cle="").status_code, 422)

    def test_lecture_limitee_a_la_commande(self):
        donnees = self._post(corps_api()).json()
        url = f"/api/checkouts/{donnees['id']}"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get(url, HTTP_AUTHORIZATION="Bearer faux").status_code, 404)
        autre = self._post(corps_api(), cle="cle-idempotence-0002").json()
        self.assertEqual(self.client.get(url, HTTP_AUTHORIZATION=f"Bearer {autre['token']}").status_code, 404)
        lecture = self.client.get(url, HTTP_AUTHORIZATION=f"Bearer {donnees['token']}")
        self.assertEqual(lecture.json()["status"], "pending")
        tentative = TentativePaiement.objects.get(commande_id=donnees["id"])
        prestataire_repond(tentative, "complete", notifier=False)  # paiement sans notification
        lecture = self.client.get(url, HTTP_AUTHORIZATION=f"Bearer {donnees['token']}").json()
        self.assertEqual((lecture["status"], lecture["fulfillment"]), ("paid", "preparing"))
        self.assertEqual((lecture["delivery"]["area"], lecture["delivery"]["fee"]), ("Akwa", 1500))
        self.assertNotIn("+237", str(lecture))  # ni téléphone ni nom
        self.assertNotIn("paymentUrl", lecture)

    def test_409_et_422_selon_le_contrat(self):
        corps = corps_api().replace('"expectedUnitAmount": 14500', '"expectedUnitAmount": 13000')
        self.assertEqual(self._post(corps).status_code, 409)
        self.assertEqual(self._post(corps_api(quantite=3), cle="cle-idempotence-0003").status_code, 409)
        self.assertEqual(self._post(corps_api(telephone="123"), cle="cle-idempotence-0004").status_code, 422)
        self.assertEqual(self._post(corps_api(area="Kribi"), cle="cle-idempotence-0005").status_code, 422)
        self.assertEqual(self._post("{pas du json", cle="cle-idempotence-0006").status_code, 422)
        sans_cgv = corps_api().replace('"acceptedTerms": true', '"acceptedTerms": false')
        refus = self._post(sans_cgv, cle="cle-idempotence-0007")
        self.assertEqual((refus.status_code, refus.json()["error"]), (422, "terms_required"))
        self.assertFalse(TentativePaiement.objects.exists())

    def test_rejeu_apres_timeout_retrouve_le_resultat(self):
        reponse = self._post(corps_api(telephone="699000003"))
        self.assertEqual(reponse.status_code, 201)
        self.assertEqual(reponse.json()["status"], "pending")
        rejeu = self._post(corps_api(telephone="699000003"))
        self.assertEqual(rejeu.json()["id"], reponse.json()["id"])
        self.assertEqual(PaiementSimule.objects.count(), 1)  # aucun second paiement créé


class RetourApplicationTests(TestCase):
    def test_retour_du_prestataire_pour_une_commande_mobile(self):
        marche, _z, _v = catalogue(stock=2)
        client = client_beauty()
        donnees = client.post(
            "/api/checkouts", corps_api(), content_type="application/json", HTTP_IDEMPOTENCY_KEY="cle-retour-app-01"
        ).json()
        tentative = TentativePaiement.objects.get(commande_id=donnees["id"])
        page = client_beauty().get(f"/commande/retour/?reference={tentative.reference_marchande}")
        self.assertContains(page, "Revenez dans l’application")
        self.assertNotContains(page, donnees["token"])  # le jeton ne transite jamais par cette page
