"""P03 V02 C04 : des données écrites par les seuls services applicatifs ne donnent aucun écart d'invariant."""

import io

from django.core.management import call_command

from accounts.tests.outils import creer_compte
from boxes.tests.test_abonnements import BaseBox
from giftcards import services as cartes
from giftcards.models import Denomination
from orders import apres_vente
from orders import services as commandes
from payments import services as paiements
from payments.models import ModeRemboursement
from payments.tests.outils import passer_commande, prestataire_repond
from storefront import invariants

COORD = commandes.Coordonnees("Client Fictif", "+237699000000", "client@exemple.test", "douala-pilote", "Akwa", "")


class ParcoursParServicesSeulsTests(BaseBox):
    def payer_commande(self, commande, issue="complete"):
        tentative = paiements.initier(commande.tentatives.get())
        prestataire_repond(tentative, issue)
        commande.refresh_from_db()
        return commande

    def test_aucun_ecart_apres_les_parcours_financiers(self):
        direction = creer_compte(role="Direction")
        payee, _t = passer_commande(self.marche, sku="A-1", quantite=2, initier=False)
        self.payer_commande(payee)
        refusee, _t = passer_commande(self.marche, sku="B-1", telephone="+237699000002", initier=False)
        self.payer_commande(refusee, "failed")
        passer_commande(self.marche, sku="C-1", telephone="+237699000003")  # en attente : stock réservé
        remboursee, _t = passer_commande(self.marche, sku="C-1", telephone="+237699000004", initier=False)
        self.payer_commande(remboursee)
        apres_vente.annuler(remboursee, par="equipe", motif="Recette", acteur=direction)
        paiements.rembourser(payee, direction, 1000, "Geste", mode=ModeRemboursement.MANUEL, preuve="PREUVE-FICTIVE-1")
        # Posé ici : la base de test conservée perd les lignes écrites par les migrations de données.
        Denomination.objects.get_or_create(montant=25000, defaults={"actif": True})
        commande_carte, carte = cartes.acheter(25000, COORD, "mtn")
        self.payer_commande(commande_carte)
        carte.refresh_from_db()
        code = carte.code_clair
        # Entièrement réglée par la carte : aucune tentative de paiement Mobile Money.
        utilisee = commandes.creer_commande(
            self.marche, [commandes.LigneDemandee("A-1", 1)], COORD, "mtn", "web", fournisseur="simule", code_carte=code
        )
        self.assertEqual(utilisee.carte_cadeau, utilisee.sous_total + utilisee.frais_livraison)
        _abonnement, echeance = self.souscrire()
        self.payer_commande(echeance.commande)

        self.assertEqual(invariants.controler(), [])
        sortie = io.StringIO()
        call_command("nevarys_controle_invariants", stdout=sortie)
        self.assertIn("écarts : 0", sortie.getvalue())
