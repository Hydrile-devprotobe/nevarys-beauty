"""Scénarios de recette Mobile Money (prestataire simulé, PostgreSQL).

Chaque test correspond à une ligne du document docs/RECETTE-PAIEMENT.md.
"""

import threading
from datetime import timedelta

from django.core import mail
from django.db import IntegrityError, close_old_connections, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from catalog.models import Variante
from inventory.models import MouvementStock, TypeMouvement
from operations.models import OutboxMessage
from operations.outbox import traiter_file
from orders import services as commandes
from orders.models import Commande, StatutLogistique, StatutPaiement
from payments import services as paiements
from payments.fournisseurs.base import ErreurDefinitive, NonSupporte
from payments.models import EvenementPaiement, PaiementSimule, StatutTentative, TentativePaiement

from .outils import catalogue, passer_commande, prestataire_repond


def stock(variante):
    v = Variante.objects.get(pk=variante.pk)
    return v.stock_physique, v.stock_reserve


class DernierArticleTests(TransactionTestCase):
    def test_deux_acheteurs_sur_le_dernier_sku(self):
        marche, _zone, variante = catalogue(stock=1)
        resultats, depart = [], threading.Barrier(2)

        def acheter():
            depart.wait()
            try:
                passer_commande(marche, initier=False)
                resultats.append("commande")
            except commandes.CommandeRefusee as refus:
                resultats.append(refus.code)
            finally:
                close_old_connections()

        fils = [threading.Thread(target=acheter) for _ in range(2)]
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        self.assertEqual(sorted(resultats), ["commande", "stock"])
        self.assertEqual(stock(variante), (1, 1))
        self.assertEqual(Commande.objects.count(), 1)


class ScenariosTests(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=3)

    def test_succes_mtn_puis_orange_sans_double_destockage(self):
        for operateur in ("mtn", "orange"):
            with self.subTest(operateur=operateur):
                commande, tentative = passer_commande(self.marche, operateur=operateur)
                self.assertEqual(tentative.statut, StatutTentative.EN_ATTENTE)
                self.assertTrue(tentative.url_paiement.endswith(f"/paiement-simule/{tentative.reference_fournisseur}/"))
                self.assertEqual(prestataire_repond(tentative, "complete"), (200, "reussie"))
                commande.refresh_from_db()
                self.assertEqual((commande.statut_paiement, commande.statut_logistique), ("paye", "a_preparer"))
                self.assertEqual(
                    MouvementStock.objects.filter(type=TypeMouvement.VENTE, motif__endswith=commande.reference).count(),
                    1,
                )
                self.assertEqual(OutboxMessage.objects.filter(cle_dedup=f"recu:{commande.pk}").count(), 1)
        self.assertEqual(stock(self.variante), (1, 0))

    def test_refus_sur_chaque_operateur_libere_la_reservation(self):
        for operateur in ("mtn", "orange"):
            with self.subTest(operateur=operateur):
                commande, tentative = passer_commande(self.marche, operateur=operateur)
                self.assertEqual(stock(self.variante), (3, 1))
                prestataire_repond(tentative, "failed")
                commande.refresh_from_db()
                self.assertEqual(commande.statut_paiement, StatutPaiement.ECHOUE)
                self.assertEqual(stock(self.variante), (3, 0))
        self.assertFalse(MouvementStock.objects.filter(type=TypeMouvement.VENTE).exists())

    def test_autorisation_lente_reservation_conservee_puis_annulation_verifiee(self):
        commande, tentative = passer_commande(self.marche)
        plus_tard = timezone.now() + timedelta(minutes=5)
        paiements.reconcilier(plus_tard)
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.EN_ATTENTE)
        self.assertEqual(stock(self.variante), (3, 1))  # réservation conservée pendant l'attente
        bilan = paiements.reconcilier(commande.reservation_expire_le + timedelta(minutes=1))
        self.assertEqual(bilan["annulees"], 1)
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.ECHOUE)  # annulation confirmée
        self.assertEqual(stock(self.variante), (3, 0))

    def test_paiement_toujours_en_cours_a_verifier_sans_liberation(self):
        commande, tentative = passer_commande(self.marche)
        PaiementSimule.objects.filter(reference_marchande=tentative.reference_marchande).update(statut="processing")
        paiements.reconcilier(commande.cree_le + timedelta(minutes=61))
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.A_VERIFIER)
        self.assertEqual(stock(self.variante), (3, 1))

    def test_timeout_apres_creation_recupere_par_reference(self):
        commande, tentative = passer_commande(self.marche, telephone="+237699000003")
        self.assertEqual(tentative.statut, StatutTentative.EN_ATTENTE)  # retrouvée chez le prestataire
        self.assertEqual(PaiementSimule.objects.count(), 1)
        prestataire_repond(tentative, "complete")
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.PAYE)

    def test_timeout_avant_creation_relance_bornee_puis_rapprochement(self):
        commande, tentative = passer_commande(self.marche, telephone="+237699000009")
        tentative.refresh_from_db()
        self.assertEqual(tentative.relances_initiation, 1)
        self.assertEqual(PaiementSimule.objects.count(), 0)
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.A_VERIFIER)
        self.assertEqual(stock(self.variante), (3, 1))  # rien n'est libéré sans état terminal

    def test_notification_absente_verification_par_le_serveur(self):
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "complete", notifier=False)
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.EN_ATTENTE)  # « En attente » tant que nécessaire
        paiements.reconcilier(timezone.now() + timedelta(minutes=2))
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.PAYE)

    def test_notification_rejouee_et_desordonnee(self):
        commande, tentative = passer_commande(self.marche)
        self.assertEqual(prestataire_repond(tentative, "complete", identifiant="evt_1"), (200, "reussie"))
        self.assertEqual(prestataire_repond(tentative, "complete", identifiant="evt_1"), (200, "doublon"))
        self.assertEqual(prestataire_repond(tentative, "complete", identifiant="evt_2")[0], 200)
        self.assertEqual(prestataire_repond(tentative, "failed", identifiant="evt_3")[0], 200)  # désordre
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.PAYE)
        self.assertEqual(MouvementStock.objects.filter(type=TypeMouvement.VENTE).count(), 1)
        self.assertEqual(OutboxMessage.objects.count(), 1)
        self.assertEqual(EvenementPaiement.objects.count(), 3)

    def test_signature_invalide_refusee(self):
        commande, tentative = passer_commande(self.marche)
        PaiementSimule.objects.filter(reference_marchande=tentative.reference_marchande).update(statut="complete")
        code, _r = paiements.traiter_notification(
            "simule", b'{"id":"x","type":"payment.complete"}', {"X-Notch-Signature": "faux"}
        )
        self.assertEqual(code, 403)
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.EN_ATTENTE)

    def test_corps_de_notification_jamais_cru(self):
        commande, tentative = passer_commande(self.marche)
        # Notification signée annonçant un succès, mais le prestataire indique « pending ».
        paiement = PaiementSimule.objects.get(reference_marchande=tentative.reference_marchande)
        from payments.fournisseurs import simule

        corps, signature = simule.notification(paiement, "payment.complete")
        paiements.traiter_notification("simule", corps, {"X-Notch-Signature": signature})
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.EN_ATTENTE)

    def test_succes_tardif_apres_liberation(self):
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "expired")
        self.assertEqual(stock(self.variante), (3, 0))
        prestataire_repond(tentative, "complete")
        commande.refresh_from_db()
        self.assertEqual((commande.statut_paiement, commande.statut_logistique), ("a_verifier", "bloquee"))
        self.assertIn("Succès tardif", commande.anomalie)
        self.assertFalse(MouvementStock.objects.filter(type=TypeMouvement.VENTE).exists())
        from accounts.tests.outils import creer_compte

        commandes.reaffecter_stock(commande, creer_compte(role="Direction"))
        commande.refresh_from_db()
        self.assertEqual((commande.statut_paiement, commande.statut_logistique), ("paye", "a_preparer"))
        self.assertEqual(stock(self.variante), (2, 0))

    def test_montant_incoherent_bloque_la_preparation(self):
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "complete", montant=15999)
        commande.refresh_from_db()
        tentative.refresh_from_db()
        self.assertEqual(tentative.statut, StatutTentative.INCOHERENTE)
        self.assertEqual((commande.statut_paiement, commande.statut_logistique), ("a_verifier", "bloquee"))
        self.assertIn("15999", commande.anomalie)
        self.assertEqual(stock(self.variante), (3, 1))
        self.assertFalse(OutboxMessage.objects.exists())

    def test_une_seule_tentative_active_par_commande(self):
        commande, tentative = passer_commande(self.marche)
        with self.assertRaises(IntegrityError), transaction.atomic():
            TentativePaiement.objects.create(
                commande=commande,
                reference_marchande="X-P2",
                fournisseur="simule",
                operateur="mtn",
                montant=commande.total,
            )

    def test_prix_et_total_figes(self):
        commande, _t = passer_commande(self.marche)
        self.variante.prix.update(montant=99000)
        ligne = commande.lignes.get()
        self.assertEqual(
            (ligne.prix_unitaire, commande.total, commande.devise, commande.pays), (14500, 16000, "XAF", "CM")
        )
        self.assertEqual(commande.taxes_incluses, round(14500 * 1925 / 11925) if ligne.taux_taxe_pb else 0)

    def test_prix_modifie_refuse_sans_operation_financiere(self):
        with self.assertRaises(commandes.CommandeRefusee) as refus:
            commandes.creer_commande(
                self.marche,
                [commandes.LigneDemandee("SERUM-30", 1, 13000)],
                __import__("payments.tests.outils", fromlist=["x"]).coordonnees(),
                "mtn",
                "web",
                fournisseur="simule",
            )
        self.assertEqual(refus.exception.code, "prix")
        self.assertFalse(TentativePaiement.objects.exists())


class RemboursementEtRapprochementTests(TestCase):
    def setUp(self):
        from accounts.tests.outils import creer_compte

        self.marche, _z, self.variante = catalogue(stock=2)
        self.direction = creer_compte(role="Direction")
        self.commande, self.tentative = passer_commande(self.marche)
        prestataire_repond(self.tentative, "complete")
        self.commande.refresh_from_db()

    def test_remboursement_api_non_supporte_par_le_simule(self):
        with self.assertRaises(NonSupporte):
            paiements.rembourser(self.commande, self.direction, 1000, "Geste", mode="api")

    def test_remboursement_manuel_trace_avec_preuve(self):
        with self.assertRaises(ErreurDefinitive):
            paiements.rembourser(self.commande, self.direction, 1000, "Article cassé", mode="manuel")
        remboursement = paiements.rembourser(
            self.commande,
            self.direction,
            6000,
            "Article cassé",
            mode="manuel",
            moyen="Transfert MTN MoMo",
            preuve="Reçu MoMo 123456",
        )
        self.assertEqual(remboursement.statut, "execute")
        with self.assertRaises(ErreurDefinitive):
            paiements.rembourser(self.commande, self.direction, 10001, "Trop", mode="manuel", preuve="x")
        paiements.verifier_remboursement(remboursement, self.direction)
        self.assertEqual(paiements.montant_rembourse(self.commande), 6000)

    def test_import_versement_et_rapprochement(self):
        csv = (
            "reference_versement,date,reference,montant,commission\n"
            f"VRS-001,2026-11-23,{self.tentative.reference_marchande},16000,400\n"
        )
        versement, orphelines = paiements.importer_versement(csv, "simule", self.direction)
        self.assertEqual((versement.montant_brut, versement.commissions, versement.montant_net), (16000, 400, 15600))
        self.assertEqual(orphelines, [])
        ligne = paiements.lignes_rapprochement([self.tentative])[0]
        self.assertEqual(
            (ligne["encaisse"], ligne["commission"], ligne["verse"], ligne["ecart"], ligne["statut"]),
            (16000, 400, 15600, 0, "rapproche"),
        )
        with self.assertRaises(ErreurDefinitive):
            paiements.importer_versement(csv, "simule", self.direction)


class FileDeMessagesTests(TestCase):
    def test_recu_envoye_une_fois_et_reprises_bornees(self):
        marche, _z, _v = catalogue(stock=2)
        commande, tentative = passer_commande(marche)
        prestataire_repond(tentative, "complete")
        self.assertEqual(traiter_file(), 1)
        self.assertEqual(traiter_file(), 0)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(commande.reference, mail.outbox[0].subject)
        self.assertIn("/suivi/", mail.outbox[0].body)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
        EMAIL_HOST="127.0.0.1",
        EMAIL_PORT=9,
        EMAIL_TIMEOUT=1,
    )
    def test_echec_d_envoi_reessaye_puis_abandonne(self):
        marche, _z, _v = catalogue(stock=2)
        _c, tentative = passer_commande(marche)
        prestataire_repond(tentative, "complete")
        message = OutboxMessage.objects.get()
        for _ in range(5):
            OutboxMessage.objects.filter(pk=message.pk).update(prochain_essai=timezone.now())
            traiter_file()
        message.refresh_from_db()
        self.assertEqual((message.statut, message.tentatives), ("echec", 5))
        self.assertEqual(Commande.objects.get().statut_logistique, StatutLogistique.A_PREPARER)
