"""LOT 03 — Phase E : concurrence réelle (PostgreSQL, une connexion par fil) sur livraison et encaissement simulé."""

from django.test import TransactionTestCase, override_settings

from accounts.roles import FINANCE, LOGISTIQUE
from accounts.tests.outils import creer_compte
from catalog.models import Variante
from inventory.models import MouvementStock, TypeMouvement
from livraisons import services as ls
from livraisons.models import CorrectionEncaissement, Coursier, Encaissement, StatutEncaissement, TentativeLivraison
from orders.models import Commande, StatutLogistique
from reservations import services as rs
from reservations.tests.outils import activer, catalogue, creer
from reservations.tests.test_concurrence import codes, sans_interblocage, simultanement


@override_settings(NEVARYS_COD_SIMULATION=True)
class ConcurrenceLivraison(TransactionTestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=10)
        activer()
        self.log = creer_compte(email="log@nevarys.test", role=LOGISTIQUE)
        self.log2 = creer_compte(email="log2@nevarys.test", role=LOGISTIQUE)
        self.fin1 = creer_compte(email="fin1@nevarys.test", role=FINANCE)
        self.fin2 = creer_compte(email="fin2@nevarys.test", role=FINANCE)
        demande = creer(quantite=2).demande
        rs.confirmer(demande.pk, acteur=self.log)
        self.commande, _c = rs.convertir_en_commande(
            demande.pk, acteur=self.log, zone_id=self.zone.pk, accord_client=True
        )
        coursier = Coursier.objects.create(libelle="LIV-01")
        Commande.objects.filter(pk=self.commande.pk).update(statut_logistique=StatutLogistique.EN_PREPARATION)
        ls.affecter_coursier(self.commande.pk, acteur=self.log, coursier_id=coursier.pk)
        # Expédition minimale équivalente à l'étape historique (consommation + suivi) :
        from django.db import transaction

        from orders import services as commandes

        with transaction.atomic():
            c = Commande.objects.select_for_update().get(pk=self.commande.pk)
            c.statut_logistique = StatutLogistique.EXPEDIEE
            c.save()
            commandes.consommer_reservations(c)
            ls.noter_expedition(c)

    def test_deux_tentatives_simultanees_une_seule_remise(self):
        sorties = simultanement(
            lambda: ls.enregistrer_tentative(
                self.commande.pk, acteur=self.log, resultat="livree", preuve="main_propre", cle="a"
            ),
            lambda: ls.enregistrer_tentative(
                self.commande.pk, acteur=self.log2, resultat="livree", preuve="main_propre", cle="b"
            ),
        )
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["etat", "ok"])
        self.assertEqual(TentativeLivraison.objects.count(), 1)

    def test_double_declaration_simultanee_un_seul_encaissement(self):
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="livree", preuve="main_propre", cle="t")
        total = self.commande.total
        sorties = simultanement(
            *[
                (lambda k=k: ls.declarer(self.commande.pk, acteur=self.log, montant=total, mode="especes", cle=k))
                for k in ("d1", "d2", "d1", "d2")
            ]
        )
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties).count("ok"), 2)  # la clé gagnante et son rejeu exact
        self.assertEqual(codes(sorties).count("double"), 2)
        self.assertEqual(Encaissement.objects.get().montant_declare, total)

    def test_verification_simultanee_par_deux_financiers(self):
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="livree", preuve="main_propre", cle="t")
        total = self.commande.total
        ls.declarer(self.commande.pk, acteur=self.log, montant=total, mode="especes", cle="d")
        sorties = simultanement(
            lambda: ls.verifier(self.commande.pk, acteur=self.fin1, montant_recu=total),
            lambda: ls.verifier(self.commande.pk, acteur=self.fin2, montant_recu=total - 100),
        )
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["etat", "ok"])
        e = Encaissement.objects.get()
        self.assertIn(e.statut, (StatutEncaissement.VERIFIE, StatutEncaissement.ECART))

    def test_approbation_contre_seconde_demande_de_correction(self):
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="livree", preuve="main_propre", cle="t")
        total = self.commande.total
        ls.declarer(self.commande.pk, acteur=self.log, montant=total, mode="especes", cle="d")
        ls.verifier(self.commande.pk, acteur=self.fin1, montant_recu=total - 100)
        correction = ls.demander_correction(
            self.commande.pk, acteur=self.fin1, apres=total, motif="Recomptage contradictoire de la caisse"
        )
        sorties = simultanement(
            lambda: ls.decider_correction(correction.pk, acteur=self.fin2, approuver=True),
            lambda: ls.decider_correction(correction.pk, acteur=self.fin2, approuver=False),
        )
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["etat", "ok"])
        self.assertEqual(CorrectionEncaissement.objects.exclude(statut="demandee").count(), 1)

    def test_double_reception_de_retour_une_seule_remise_en_stock(self):
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="refus", cle="t")
        ls.organiser_retour(self.commande.pk, acteur=self.log, motif="Refus du colis")
        sorties = simultanement(
            *[
                (lambda: ls.recevoir_retour(self.commande.pk, acteur=self.log, conforme=True, motif="Contrôle OK"))
                for _ in range(3)
            ]
        )
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["etat", "etat", "ok"])
        self.assertEqual(MouvementStock.objects.filter(type=TypeMouvement.RETOUR_INSPECTE).count(), 1)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_physique, 10)
