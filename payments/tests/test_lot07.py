"""LOT 07 : chemins de refus et d'incertitude des paiements clients (simulateur local) — notifications illisibles ou
orphelines, constats discordants, clôture non payée, remboursements refusés, refus à la création."""

from types import SimpleNamespace
from unittest import mock

from django.test import TestCase

from accounts.tests.outils import creer_compte
from orders.models import StatutPaiement
from payments import services as paiements
from payments.fournisseurs import simule
from payments.fournisseurs.base import ErreurDefinitive, NonSupporte
from payments.models import PaiementSimule, StatutTentative

from .outils import catalogue, passer_commande, prestataire_repond

EN_TETE = "X-Notch-Signature"


class Refus(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=3)
        self.direction = creer_compte(role="Direction")

    def test_notification_signee_mais_illisible_ou_orpheline(self):
        corps = b"ceci n'est pas du JSON"
        self.assertEqual(
            paiements.traiter_notification("simule", corps, {EN_TETE: simule.signer(corps)}), (400, "illisible")
        )
        inconnu = SimpleNamespace(
            reference_fournisseur="sim_inconnu",
            reference_marchande="REF-INCONNUE",
            montant=1000,
            montant_rapporte=None,
            devise="XAF",
            statut="complete",
        )
        corps, signature = simule.notification(inconnu, "payment.complete")
        self.assertEqual(paiements.traiter_notification("simule", corps, {EN_TETE: signature}), (200, "orpheline"))

    def test_devise_ou_reference_discordante_bloque_la_preparation(self):
        commande, tentative = passer_commande(self.marche)
        PaiementSimule.objects.filter(reference_marchande=tentative.reference_marchande).update(devise="EUR")
        prestataire_repond(tentative, "complete")
        commande.refresh_from_db()
        tentative.refresh_from_db()
        self.assertEqual((tentative.statut, commande.statut_paiement), (StatutTentative.INCOHERENTE, "a_verifier"))
        self.assertIn("EUR", commande.anomalie)
        self.assertNotEqual(commande.statut_paiement, StatutPaiement.PAYE)

    def test_cloture_non_payee_refusee_si_le_prestataire_indique_un_succes(self):
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "complete", notifier=False)  # succès chez le prestataire, jamais notifié
        with self.assertRaises(ErreurDefinitive):
            paiements.cloturer_non_paye(commande, self.direction, "Client absent")
        commande.refresh_from_db()
        self.assertNotEqual(commande.statut_paiement, StatutPaiement.EXPIRE)

    def test_cloture_non_payee_apres_echec_confirme_libere_le_stock(self):
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "failed", notifier=False)
        paiements.cloturer_non_paye(commande, self.direction, "Paiement refusé confirmé")
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.EXPIRE)

    def test_cloture_non_payee_refusee_si_l_annulation_est_impossible(self):
        commande, _tentative = passer_commande(self.marche)
        with mock.patch.object(simule.Simule, "annuler", return_value=False), self.assertRaises(ErreurDefinitive):
            paiements.cloturer_non_paye(commande, self.direction, "Paiement encore en cours")

    def test_remboursements_refuses(self):
        commande, tentative = passer_commande(self.marche)
        with self.assertRaises(ErreurDefinitive):  # aucun paiement vérifié
            paiements.rembourser(commande, self.direction, 1000, "Geste", mode="manuel", preuve="x")
        prestataire_repond(tentative, "complete")
        with self.assertRaises(ErreurDefinitive):  # motif obligatoire
            paiements.rembourser(commande, self.direction, 1000, "  ", mode="manuel", preuve="x")
        with self.assertRaises(ErreurDefinitive):  # montant nul ou supérieur au reste remboursable
            paiements.rembourser(commande, self.direction, 0, "Geste", mode="manuel", preuve="x")
        with self.assertRaises(ErreurDefinitive):
            paiements.rembourser(commande, self.direction, 10**7, "Geste", mode="manuel", preuve="x")
        with self.assertRaises(NonSupporte):  # le prestataire simulé n'offre pas de remboursement par API
            paiements.rembourser(commande, self.direction, 1000, "Geste", mode="api")
        self.assertEqual(paiements.montant_rembourse(commande), 0)

    def test_refus_definitif_a_la_creation_ferme_la_tentative_et_libere_le_stock(self):
        with mock.patch.object(simule.Simule, "initier", side_effect=ErreurDefinitive("opérateur indisponible")):
            commande, tentative = passer_commande(self.marche)
        tentative.refresh_from_db()
        commande.refresh_from_db()
        self.assertEqual(tentative.statut, StatutTentative.ECHOUEE)
        self.assertEqual(commande.statut_paiement, StatutPaiement.ECHOUE)
        self.assertEqual((self.variante.__class__.objects.get(pk=self.variante.pk).stock_reserve), 0)

    def test_paiement_introuvable_chez_le_prestataire_une_relance_puis_a_verifier(self):
        from payments.models import TentativePaiement

        commande, tentative = passer_commande(self.marche)
        for _tour in range(2):
            PaiementSimule.objects.all().delete()  # rien n'existe plus sous cette référence
            TentativePaiement.objects.filter(pk=tentative.pk).update(statut=StatutTentative.INDETERMINEE)
            tentative = paiements.verifier(TentativePaiement.objects.get(pk=tentative.pk))
        self.assertEqual(tentative.relances_initiation, 1)  # une seule recréation, jamais de boucle
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.A_VERIFIER)
