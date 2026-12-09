"""LOT 05, phase F : concurrence et pannes sur PostgreSQL réel (fils et connexions distincts)."""

from datetime import timedelta
from unittest import mock

from django.db import transaction
from django.test import TransactionTestCase
from django.utils import timezone

from commissions import rapprochement, services
from commissions.models import Commission, Ecriture
from reservations.tests.test_concurrence import simultanement

from .outils import rembourser, socle, vente


class Concurrence(TransactionTestCase):
    reset_sequences = False

    def setUp(self):
        socle(self)

    def test_traitements_simultanes_une_seule_commission_et_une_seule_ecriture(self):
        commande, _a = vente(self.marche, self.zone, self.a1)
        sorties = simultanement(*[lambda: services.traiter_commande(commande.pk) for _i in range(6)])
        self.assertTrue(all(e is None for _r, e in sorties), sorties)
        self.assertEqual(Commission.objects.count(), 1)
        self.assertEqual(Ecriture.objects.count(), 1)

    def test_validation_et_remboursement_simultanes_restent_coherents(self):
        commande, _a = vente(self.marche, self.zone, self.a1, sous_total=20000)
        services.traiter_commande(commande.pk)
        rembourser(commande, 5000)
        tard = timezone.now() + timedelta(days=20)
        sorties = simultanement(
            *[lambda: services.traiter_commande(commande.pk, maintenant=tard) for _i in range(4)],
            lambda: services.traiter_tout(maintenant=tard),
        )
        self.assertTrue(all(e is None for _r, e in sorties), sorties)
        c = Commission.objects.get()
        self.assertEqual((c.statut, c.montant_net), ("disponible", 750))
        self.assertFalse(rapprochement.rapprocher().critiques)

    def test_correction_et_traitement_simultanes_sans_double_beneficiaire(self):
        commande, attribution = vente(self.marche, self.zone, self.a1)
        services.traiter_commande(commande.pk)
        correction = services.demander_correction(
            attribution.pk,
            self.a2.pk,
            acteur=self.e["ventes"],
            motif="Capture erronée, la seconde affiliée est citée",
            preuve="APPEL-42",
        )
        sorties = simultanement(
            lambda: services.decider_correction(correction.pk, acteur=self.e["finance"], approuver=True),
            *[lambda: services.traiter_commande(commande.pk) for _i in range(3)],
        )
        self.assertTrue(all(e is None for _r, e in sorties), sorties)
        self.assertEqual(Commission.objects.filter(montant_net__gt=0).count(), 1)
        self.assertEqual(Commission.objects.get(montant_net__gt=0).affilie, self.a2)
        self.assertFalse(rapprochement.rapprocher().critiques)

    def test_panne_au_milieu_d_une_ecriture_puis_reprise_par_rejeu(self):
        commande, _a = vente(self.marche, self.zone, self.a1)
        original = services._projeter

        def panne(*args, **kwargs):
            raise RuntimeError("panne simulée après l'écriture, avant la projection")

        with mock.patch.object(services, "_projeter", side_effect=panne), self.assertRaises(RuntimeError):
            services.traiter_commande(commande.pk)
        self.assertEqual((Commission.objects.count(), Ecriture.objects.count()), (0, 0))  # tout est annulé
        self.assertIs(services._projeter, original)
        services.traiter_commande(commande.pk)
        self.assertEqual((Commission.objects.count(), Ecriture.objects.count()), (1, 1))
        self.assertFalse(rapprochement.rapprocher().critiques)

    def test_ligne_ajoutee_hors_de_la_transaction_de_son_ecriture_refusee(self):
        from django.db import IntegrityError

        from commissions.models import LigneEcriture, NatureCompte

        commande, _a = vente(self.marche, self.zone, self.a1)
        services.traiter_commande(commande.pk)
        ecriture = Ecriture.objects.get()
        with self.assertRaises(IntegrityError), transaction.atomic():
            LigneEcriture.objects.create(
                ecriture=ecriture, compte=services.compte(NatureCompte.CHARGE), sens="debit", montant=1
            )
