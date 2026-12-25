"""E02-L : aucun état payé sans paiement vérifié, aucun paiement vérifié écrasé, aucune double écriture."""

import json
import threading
from datetime import timedelta
from unittest.mock import patch

from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from accounts.tests.outils import creer_compte
from catalog.models import Variante
from orders import services as commandes
from orders.models import Commande, StatutLogistique, StatutPaiement
from payments import services as paiements
from payments.fournisseurs import simule
from payments.fournisseurs.base import ErreurDefinitive, ErreurIncertaine
from payments.models import (
    EvenementPaiement,
    ModeRemboursement,
    PaiementSimule,
    Remboursement,
    StatutRemboursement,
    StatutTentative,
    TentativePaiement,
)

from .outils import TEL, catalogue, passer_commande, prestataire_repond


def stock(variante):
    v = Variante.objects.get(pk=variante.pk)
    return v.stock_physique, v.stock_reserve


def payer_chez_le_prestataire(tentative):
    PaiementSimule.objects.filter(reference_marchande=tentative.reference_marchande).update(statut="complete")


class Base(TestCase):
    def setUp(self):
        self.marche, _zone, self.variante = catalogue(stock=3)


class EtatPayeSeulementSiVerifieTests(Base):
    def test_reaffecter_refuse_une_commande_jamais_payee(self):
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "expired")
        direction = creer_compte(role="Direction")
        with self.assertRaises(commandes.CommandeRefusee):
            commandes.reaffecter_stock(Commande.objects.get(pk=commande.pk), direction)
        self.assertEqual(Commande.objects.get(pk=commande.pk).statut_paiement, StatutPaiement.EXPIRE)
        self.assertEqual(stock(self.variante), (3, 0))

    def test_reaffecter_refuse_un_montant_incoherent(self):
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "complete", montant=1)
        direction = creer_compte(role="Direction")
        with self.assertRaises(commandes.CommandeRefusee):
            commandes.reaffecter_stock(Commande.objects.get(pk=commande.pk), direction)
        self.assertEqual(Commande.objects.get(pk=commande.pk).statut_paiement, StatutPaiement.A_VERIFIER)


class EtatConfirmeJamaisEcraseTests(Base):
    """Une confirmation enregistrée pendant un appel au prestataire survit à la suite de cet appel."""

    def confirmer_pendant_l_initiation(self, ensuite):
        commande, tentative = passer_commande(self.marche, initier=False)
        original = simule.Simule.initier

        def initier(adaptateur, t, c, url):
            resultat = original(adaptateur, t, c, url)
            payer_chez_le_prestataire(t)
            paiements.verifier(TentativePaiement.objects.get(pk=t.pk))
            return ensuite(resultat)

        with patch.object(simule.Simule, "initier", initier):
            paiements.initier(tentative)
        return Commande.objects.get(pk=commande.pk), TentativePaiement.objects.get(pk=tentative.pk)

    def test_une_reponse_d_initiation_tardive_ne_rouvre_pas_la_tentative(self):
        commande, tentative = self.confirmer_pendant_l_initiation(lambda resultat: resultat)
        self.assertEqual((tentative.statut, tentative.active), (StatutTentative.REUSSIE, False))
        self.assertEqual(commande.statut_paiement, StatutPaiement.PAYE)

    def test_un_refus_tardif_a_l_initiation_ne_libere_pas_une_commande_payee(self):
        def refuser(_resultat):
            raise ErreurDefinitive("référence déjà utilisée")

        commande, tentative = self.confirmer_pendant_l_initiation(refuser)
        self.assertEqual(tentative.statut, StatutTentative.REUSSIE)
        self.assertEqual(commande.statut_paiement, StatutPaiement.PAYE)
        self.assertEqual(stock(self.variante), (2, 0))

    def test_la_cloture_manuelle_relit_l_etat_sous_verrou(self):
        commande, tentative = passer_commande(self.marche)
        direction = creer_compte(role="Direction")

        def annuler(_adaptateur, t):
            payer_chez_le_prestataire(t)
            paiements.verifier(TentativePaiement.objects.get(pk=t.pk))
            return True

        with patch.object(simule.Simule, "annuler", annuler), self.assertRaises(ErreurDefinitive):
            paiements.cloturer_non_paye(Commande.objects.get(pk=commande.pk), direction, "Client injoignable")
        self.assertEqual(Commande.objects.get(pk=commande.pk).statut_paiement, StatutPaiement.PAYE)
        self.assertEqual(TentativePaiement.objects.get(pk=tentative.pk).statut, StatutTentative.REUSSIE)


class NotificationRejoueeTests(Base):
    def envoyer(self, tentative, identifiant):
        paiement = PaiementSimule.objects.get(reference_marchande=tentative.reference_marchande)
        corps, signature = simule.notification(paiement, "payment.complete", identifiant)
        return paiements.traiter_notification("simule", corps, {"X-Notch-Signature": signature})

    def test_une_notification_non_traitee_est_reprise_au_renvoi(self):
        """Succès tardif sur une tentative close : seul le renvoi du prestataire peut le signaler."""
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "expired")
        payer_chez_le_prestataire(tentative)
        with (
            patch.object(simule.Simule, "consulter", side_effect=RuntimeError("panne")),
            self.assertRaises(RuntimeError),
        ):
            self.envoyer(tentative, "evt_panne")
        code, resultat = self.envoyer(tentative, "evt_panne")
        self.assertEqual((code, resultat), (200, StatutTentative.REUSSIE))
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.A_VERIFIER)
        self.assertEqual(commande.statut_logistique, StatutLogistique.BLOQUEE)
        self.assertIsNotNone(commande.paye_le)

    def test_une_notification_non_verifiable_est_reprise_au_renvoi(self):
        commande, tentative = passer_commande(self.marche)
        payer_chez_le_prestataire(tentative)
        with patch.object(simule.Simule, "consulter", side_effect=ErreurIncertaine("délai")):
            self.envoyer(tentative, "evt_delai")
        self.assertEqual(self.envoyer(tentative, "evt_delai"), (200, StatutTentative.REUSSIE))
        self.assertEqual(Commande.objects.get(pk=commande.pk).statut_paiement, StatutPaiement.PAYE)

    def test_une_notification_traitee_reste_un_doublon(self):
        _commande, tentative = passer_commande(self.marche)
        payer_chez_le_prestataire(tentative)
        self.envoyer(tentative, "evt_unique")
        self.assertEqual(self.envoyer(tentative, "evt_unique"), (200, "doublon"))
        self.assertEqual(EvenementPaiement.objects.count(), 1)
        self.assertEqual(stock(self.variante), (2, 0))

    def test_un_corps_signe_mais_qui_n_est_pas_un_objet_est_refuse(self):
        for corps in (b"[1]", b'"x"', b'{"data": [1]}'):
            with self.subTest(corps=corps):
                entetes = {"X-Notch-Signature": simule.signer(corps)}
                self.assertEqual(paiements.traiter_notification("simule", corps, entetes), (400, "illisible"))


class DoubleSaisieTests(Base):
    def setUp(self):
        super().setUp()
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "complete")
        self.commande = Commande.objects.get(pk=commande.pk)
        self.direction = creer_compte(role="Direction")

    def rembourser(self, montant=5000, preuve="OM-2026-0001"):
        return paiements.rembourser(
            self.commande, self.direction, montant, "Geste commercial", mode=ModeRemboursement.MANUEL, preuve=preuve
        )

    def test_la_meme_preuve_ne_s_enregistre_qu_une_fois(self):
        self.rembourser()
        with self.assertRaises(ErreurDefinitive):
            self.rembourser()
        self.assertEqual(Remboursement.objects.count(), 1)

    def test_deux_envois_de_fonds_distincts_restent_possibles(self):
        self.rembourser()
        self.rembourser(preuve="OM-2026-0002")
        self.assertEqual(paiements.montant_rembourse(self.commande), 10000)

    def test_la_premiere_verification_est_conservee(self):
        remboursement = self.rembourser()
        paiements.verifier_remboursement(remboursement, self.direction)
        autre = creer_compte(email="autre@nevarys.test", role="Direction")
        with self.assertRaises(ErreurDefinitive):
            paiements.verifier_remboursement(Remboursement.objects.get(pk=remboursement.pk), autre)
        relu = Remboursement.objects.get(pk=remboursement.pk)
        self.assertEqual((relu.statut, relu.verifie_par), (StatutRemboursement.VERIFIE, self.direction))

    def test_un_releve_a_montant_negatif_est_refuse(self):
        releve = "reference_versement,date,reference,montant,commission\nV1,2026-12-20,X,-500,0\n"
        with self.assertRaises(ErreurDefinitive):
            paiements.importer_versement(releve, "simule", self.direction)


class RelanceConcurrenteTests(TransactionTestCase):
    def test_deux_verifications_simultanees_ne_relancent_qu_une_fois(self):
        marche, _zone, _variante = catalogue(stock=1)
        commande, tentative = passer_commande(marche, telephone=TEL[:-4] + "0009", initier=False)
        TentativePaiement.objects.filter(pk=tentative.pk).update(statut=StatutTentative.INDETERMINEE)
        rendez_vous, appels, erreurs = threading.Barrier(2), [], []
        consulter = simule.Simule.consulter

        def lent(adaptateur, t):
            statut = consulter(adaptateur, t)
            try:
                rendez_vous.wait(timeout=2)
            except threading.BrokenBarrierError:
                pass
            return statut

        def initier(_adaptateur, t, _commande, _url):
            appels.append(t.pk)
            raise ErreurIncertaine("délai")

        def verifier():
            try:
                paiements.verifier(TentativePaiement.objects.get(pk=tentative.pk))
            except Exception as exc:  # noqa: BLE001
                erreurs.append(exc)
            finally:
                connection.close()

        with patch.object(simule.Simule, "consulter", lent), patch.object(simule.Simule, "initier", initier):
            fils = [threading.Thread(target=verifier) for _ in range(2)]
            for fil in fils:
                fil.start()
            for fil in fils:
                fil.join(timeout=30)
        self.assertEqual(erreurs, [])
        self.assertEqual(len(appels), 1, json.dumps(appels))
        self.assertEqual(TentativePaiement.objects.get(pk=tentative.pk).relances_initiation, 1)
        self.assertEqual(Commande.objects.get(pk=commande.pk).annulee_le, None)


class RapprochementBorneTests(TestCase):
    """L-14 : un passage traite un lot borné, sans laisser un paiement attendre indéfiniment."""

    def setUp(self):
        marche, _zone, _variante = catalogue(stock=3)
        self.tentatives = [passer_commande(marche, telephone=f"+23769900000{i}")[1] for i in range(1, 4)]
        self.plus_tard = timezone.now() + timedelta(minutes=5)

    def verifie_le(self, tentative):
        return TentativePaiement.objects.get(pk=tentative.pk).verifie_le

    def test_lot_borne_les_moins_recemment_verifies_d_abord(self):
        recent, jamais, ancien = self.tentatives
        maintenant = timezone.now()
        for tentative, age in ((recent, timedelta(hours=1)), (ancien, timedelta(hours=2))):
            TentativePaiement.objects.filter(pk=tentative.pk).update(verifie_le=maintenant - age)
        avant = self.verifie_le(recent)
        with override_settings(NEVARYS_RAPPROCHEMENT_LOT=2):
            self.assertEqual(paiements.reconcilier(self.plus_tard)["verifiees"], 2)
            self.assertEqual(self.verifie_le(recent), avant)
            self.assertIsNotNone(self.verifie_le(jamais))
            self.assertGreater(self.verifie_le(ancien), maintenant)
            paiements.reconcilier(self.plus_tard)
        self.assertGreater(self.verifie_le(recent), maintenant)

    def test_une_erreur_sur_un_paiement_n_arrete_pas_les_autres(self):
        fautive = self.tentatives[0]
        consulter = simule.Simule.consulter

        def panne(adaptateur, t):
            if t.pk == fautive.pk:
                raise RuntimeError("donnée inattendue")
            return consulter(adaptateur, t)

        for tentative in self.tentatives:
            payer_chez_le_prestataire(tentative)
        with patch.object(simule.Simule, "consulter", panne), self.assertLogs("nevarys.paiements", "ERROR") as logs:
            bilan = paiements.reconcilier(self.plus_tard)
        self.assertEqual((bilan["verifiees"], bilan["erreurs"]), (2, 1))
        self.assertEqual(TentativePaiement.objects.filter(statut=StatutTentative.REUSSIE).count(), 2)
        self.assertIsNotNone(self.verifie_le(fautive))  # repasse en fin de file
        self.assertNotIn("+23769900000", "\n".join(logs.output))
