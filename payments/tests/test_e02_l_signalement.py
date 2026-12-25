"""E02-L : signatures invalides et incohérences signalées, sans donnée sensible, avec identifiant de corrélation."""

from django.test import TestCase

from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from operations.models import AuditEvent
from orders.models import Commande
from payments import services as paiements
from payments.fournisseurs import simule
from payments.models import EvenementPaiement, PaiementSimule

from .outils import catalogue, passer_commande, prestataire_repond


class SignalementTests(TestCase):
    def setUp(self):
        self.marche, _zone, _variante = catalogue(stock=3)
        self.commande, self.tentative = passer_commande(self.marche)

    def assert_sans_donnee_personnelle(self, texte):
        for valeur in (self.commande.telephone, self.commande.email, self.commande.nom):
            self.assertNotIn(valeur, texte)

    def test_une_signature_invalide_est_signalee_sans_contenu_et_n_ecrit_rien(self):
        paiement = PaiementSimule.objects.get(reference_marchande=self.tentative.reference_marchande)
        corps, signature = simule.notification(paiement, "payment.complete", "evt_faux")
        faux = signature[::-1]
        with self.assertLogs("nevarys.paiements", level="WARNING") as journaux:
            reponse = client_beauty().post(
                "/paiements/notifications/simule/",
                data=corps,
                content_type="application/json",
                HTTP_X_NOTCH_SIGNATURE=faux,
            )
        self.assertEqual(reponse.status_code, 403)
        texte = "\n".join(journaux.output)
        self.assertIn("signature invalide", texte)
        for secret in (faux, signature, self.tentative.reference_marchande, corps.decode()):
            self.assertNotIn(secret, texte)
        self.assertEqual(EvenementPaiement.objects.count(), 0)

    def test_un_montant_incoherent_est_journalise_et_historise(self):
        with self.assertLogs("nevarys.paiements", level="WARNING") as journaux:
            prestataire_repond(self.tentative, "complete", montant=100)
        texte = "\n".join(journaux.output)
        self.assertIn(self.commande.reference, texte)
        self.assert_sans_donnee_personnelle(texte)
        commande = Commande.objects.get(pk=self.commande.pk)
        self.assertTrue(commande.evenements.filter(type="paiement_incoherent").exists())

    def test_un_succes_tardif_est_journalise(self):
        prestataire_repond(self.tentative, "expired")
        PaiementSimule.objects.filter(reference_marchande=self.tentative.reference_marchande).update(statut="complete")
        type(self.tentative).objects.filter(pk=self.tentative.pk).update(statut="en_attente", active=True)
        with self.assertLogs("nevarys.paiements", level="WARNING") as journaux:
            paiements.verifier(self.tentative)
        texte = "\n".join(journaux.output)
        self.assertIn(self.commande.reference, texte)
        self.assert_sans_donnee_personnelle(texte)

    def test_une_action_d_equipe_porte_l_identifiant_de_la_demande(self):
        prestataire_repond(self.tentative, "complete")
        equipe = client_workshop()
        connecter(equipe, creer_compte(role="Direction"))
        reponse = equipe.post(
            f"/commandes/{self.commande.reference}/",
            {
                "action": "rembourser",
                "rem-montant": "1000",
                "rem-motif": "Geste commercial",
                "rem-mode": "manuel",
                "rem-moyen": "Mobile Money",
                "rem-preuve": "OM-77",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        evenement = AuditEvent.objects.get(action=AuditEvent.Action.REMBOURSEMENT)
        self.assertEqual(evenement.details["requete"], reponse["X-Request-ID"])
        self.assert_sans_donnee_personnelle(str(evenement.details))
