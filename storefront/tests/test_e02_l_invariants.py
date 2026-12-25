"""E02-L : la commande de contrôle ne signale rien sur des données saines et détecte chaque écart injecté."""

import io

from django.core.management import call_command
from django.db import connection
from django.db.models import F
from django.test import TestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext

from accounts.tests.outils import creer_compte
from catalog.models import Variante
from giftcards import services as cartes
from giftcards.models import CarteCadeau, MouvementCarte
from orders import services as commandes
from orders.models import Commande, StatutPaiement
from payments import services as paiements
from payments.models import ModeRemboursement, Remboursement, StatutRemboursement, TentativePaiement
from payments.tests.outils import catalogue, coordonnees, passer_commande, prestataire_repond
from storefront import invariants


class InvariantsTests(TestCase):
    def setUp(self):
        self.marche, _zone, self.variante = catalogue(stock=5)
        self.direction = creer_compte(role="Direction")
        self.commande, self.tentative = passer_commande(self.marche)
        prestataire_repond(self.tentative, "complete")
        self.commande.refresh_from_db()
        passer_commande(self.marche, telephone="+237699000001")  # en attente : stock réservé
        self.carte, _code = cartes.offrir(10000, self.direction, "Geste")
        paiements.rembourser(self.commande, self.direction, 1000, "Geste", mode=ModeRemboursement.MANUEL, preuve="OM-1")

    def codes(self):
        return sorted({e.code for e in invariants.controler()})

    def test_des_donnees_saines_ne_produisent_aucun_ecart_et_rien_n_est_ecrit(self):
        with CaptureQueriesContext(connection) as requetes:
            self.assertEqual(invariants.controler(), [])
        ecritures = [q["sql"] for q in requetes if q["sql"].lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))]
        self.assertEqual(ecritures, [])
        sortie = io.StringIO()
        call_command("nevarys_controle_invariants", stdout=sortie)
        self.assertIn("écarts : 0", sortie.getvalue())

    def commande_reglee_par_carte(self):
        _carte, code = cartes.offrir(50000, self.direction, "Carte fictive")
        return commandes.creer_commande(
            self.marche,
            [commandes.LigneDemandee("SERUM-30", 1)],
            coordonnees("+237699000002"),
            "mtn",
            "web",
            fournisseur="simule",
            code_carte=code,
        )

    def test_commande_entierement_reglee_par_carte_sans_ecart(self):
        commande = self.commande_reglee_par_carte()
        self.assertEqual((commande.total, commande.statut_paiement, commande.tentatives.count()), (0, "paye", 0))
        self.assertEqual(invariants.controler(), [])

    def test_reglement_par_carte_sans_debit_correspondant_signale(self):
        commande = self.commande_reglee_par_carte()
        MouvementCarte.objects.filter(commande=commande).update(commande=None)
        self.assertEqual(self.codes(), ["paye_sans_verification"])

    def test_stock_reserve_incoherent(self):
        Variante.objects.filter(pk=self.variante.pk).update(stock_reserve=F("stock_reserve") + 1)
        self.assertEqual(self.codes(), ["stock_reserve"])

    def test_commande_payee_sans_verification(self):
        TentativePaiement.objects.filter(pk=self.tentative.pk).update(statut="expiree")
        self.assertEqual(self.codes(), ["paye_sans_verification"])

    def test_montant_encaisse_different_du_total(self):
        Commande.objects.filter(pk=self.commande.pk).update(total=F("total") + 100, sous_total=F("sous_total") + 100)
        self.assertEqual(self.codes(), ["montant_encaisse"])

    def test_trop_rembourse(self):
        Remboursement.objects.create(
            commande=self.commande,
            tentative=self.tentative,
            montant=self.tentative.montant,
            mode=ModeRemboursement.MANUEL,
            statut=StatutRemboursement.EXECUTE,
            motif="injecté",
        )
        self.assertEqual(self.codes(), ["trop_rembourse"])

    def test_solde_de_carte_modifie_hors_mouvement(self):
        CarteCadeau.objects.filter(pk=self.carte.pk).update(solde=9000)
        self.assertEqual(self.codes(), ["solde_carte"])

    def test_la_commande_sort_en_erreur_sans_donnee_personnelle(self):
        Commande.objects.filter(pk=self.commande.pk).update(statut_paiement=StatutPaiement.PAYE, paye_le=None)
        sortie = io.StringIO()
        with self.assertRaises(SystemExit) as fin:
            call_command("nevarys_controle_invariants", stdout=sortie)
        self.assertEqual(fin.exception.code, 1)
        texte = sortie.getvalue()
        self.assertIn(self.commande.reference, texte)
        for valeur in (self.commande.telephone, self.commande.email, self.commande.nom):
            self.assertNotIn(valeur, texte)


class EcartsDeVersementTests(TestCase):
    """L-09 : le rapprochement des versements signale chaque écart injecté."""

    def test_versement_rapproche_ecart_orphelin_et_non_verse(self):
        marche, _zone, _variante = catalogue(stock=5)
        direction = creer_compte(role="Direction")
        tentatives = []
        for i in range(3):
            _c, t = passer_commande(marche, telephone=f"+23769900001{i}")
            prestataire_repond(t, "complete")
            tentatives.append(TentativePaiement.objects.get(pk=t.pk))
        juste, faux, absent = tentatives
        releve = "reference_versement,date,reference,montant,commission\n" + "".join(
            f"V-1,2026-12-20,{reference},{montant},200\n"
            for reference, montant in (
                (juste.reference_marchande, juste.montant),
                (faux.reference_marchande, faux.montant - 500),
                ("INCONNUE-1", 1000),
            )
        )
        _versement, orphelines = paiements.importer_versement(releve, "simule", direction)
        self.assertEqual(orphelines, ["INCONNUE-1"])
        statuts = {
            ligne["tentative"].pk: ligne["statut"]
            for ligne in paiements.lignes_rapprochement(TentativePaiement.objects.filter(statut="reussie"))
        }
        self.assertEqual(statuts, {juste.pk: "rapproche", faux.pk: "ecart", absent.pk: "non_verse"})


class BaseNeuveTests(TransactionTestCase):
    def test_le_controle_fonctionne_en_lecture_seule_sur_une_base_sans_parametres(self):
        """Le rapprochement créait la ligne de paramètres dans un instantané READ ONLY : commande en échec."""
        sortie = io.StringIO()
        call_command("nevarys_controle_invariants", stdout=sortie)
        self.assertIn("écarts : 0", sortie.getvalue())
        call_command("commissions_rapprocher", stdout=io.StringIO())
