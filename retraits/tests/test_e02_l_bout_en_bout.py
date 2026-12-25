"""E02-L : commande, paiement simulé, livraison, commission, retrait simulé, soldes puis contrôle des invariants."""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.tests.outils import client_workshop, connecter
from affiliation.models import AttributionVente
from commissions import services as ledger
from commissions.models import Commission, LigneEcriture
from orders import services as commandes
from orders.models import Commande, StatutLogistique
from payments import services as paiements
from payments.tests.outils import prestataire_repond
from retraits import services
from retraits.models import DemandeRetrait, PayoutSimule
from storefront import invariants

from .outils import preparer


class BoutEnBoutTests(TestCase):
    def test_de_la_commande_au_versement_simule(self):
        preparer(self, solde=0)
        direction, finance, finance2 = self.e["direction"], self.e["finance"], self.e["finance2"]
        coordonnees = commandes.Coordonnees(
            "Client Test", "+237699000000", "client@example.com", self.zone.slug, "Akwa", ""
        )
        commande = commandes.creer_commande(
            self.marche, [commandes.LigneDemandee("SERUM-30", 3)], coordonnees, "mtn", "web", fournisseur="simule"
        )
        AttributionVente.objects.create(
            commande=commande, affilie=self.a1, mode="automatique", fige_le=commande.cree_le
        )
        tentative = paiements.initier(commande.tentatives.get())
        prestataire_repond(tentative, "complete")

        equipe = client_workshop()
        connecter(equipe, direction)
        for donnees in (
            {"action": "preparer"},
            {"action": "expedier", "exp-transporteur": "Coursier fictif"},
            {"action": "livrer"},
        ):
            equipe.post(f"/commandes/{commande.reference}/", donnees)
        commande = Commande.objects.get(pk=commande.pk)
        self.assertEqual(commande.statut_logistique, StatutLogistique.LIVREE)

        ledger.traiter_commande(commande.pk)
        commission = Commission.objects.get()
        base = 3 * 14500
        self.assertEqual((commission.statut, commission.montant_net), ("en_attente", base * 5 // 100))
        self.assertEqual(services.soldes(self.a1)["disponible"], 0)  # délai de validation non écoulé
        ledger.traiter_commande(commande.pk, maintenant=timezone.now() + timedelta(days=15))
        self.assertEqual(services.soldes(self.a1)["disponible"], 2175)

        demande, _cree = services.demander_retrait(self.a1.pk, 2175, "bout-en-bout-1")
        services.revoir(demande.pk, acteur=finance, accepter=True)
        services.approuver(demande.pk, acteur=direction, accepter=True)
        services.soumettre(demande.pk, acteur=finance2)

        demande = DemandeRetrait.objects.get(pk=demande.pk)
        self.assertEqual(demande.statut, "reussi")
        soldes = services.soldes(self.a1)
        self.assertEqual((soldes["disponible"], soldes["reserve"]), (0, 0))
        self.assertEqual(soldes["verse"], demande.montant_net)
        self.assertEqual(demande.montant_net + demande.frais, 2175)
        self.assertEqual(PayoutSimule.objects.get().emissions, 1)
        sens = {s: sum(ligne.montant for ligne in LigneEcriture.objects.filter(sens=s)) for s in ("debit", "credit")}
        self.assertEqual(sens["debit"], sens["credit"])
        self.assertEqual(invariants.controler(), [])
