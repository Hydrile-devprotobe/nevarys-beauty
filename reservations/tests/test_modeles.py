"""Phase B : contraintes en base des demandes de réservation (l'arbitre final, pas seulement les formulaires)."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from catalog.models import Variante
from reservations.models import (
    DemandeReservation,
    DetentionDemande,
    Etat,
    LigneDemande,
    ParametresReservation,
)

from .outils import activer, catalogue, creer


class ContraintesParametres(TestCase):
    def test_singleton_et_valeurs_par_defaut(self):
        p = ParametresReservation.courant()
        self.assertEqual(p.pk, 1)
        self.assertFalse(p.mode_actif)  # désactivé par défaut : le panier reste le parcours historique
        self.assertFalse(p.coffrets_reservables)  # R-43 : coffrets non réservables sans preuve
        self.assertEqual((p.detention_minutes, p.max_actives_par_numero, p.objectif_rappel_minutes), (240, 3, 30))
        with self.assertRaises(IntegrityError), transaction.atomic():
            ParametresReservation.objects.create(pk=2)

    def test_bornes(self):
        ParametresReservation.courant()
        for champs in (
            {"detention_minutes": 4},
            {"plafond_absolu_minutes": 100, "detention_minutes": 240},
            {"max_actives_par_numero": 0},
            {"quantite_max": 0},
        ):
            with self.subTest(champs=champs), self.assertRaises(IntegrityError), transaction.atomic():
                ParametresReservation.objects.filter(pk=1).update(**champs)


class ContraintesDemande(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=5)
        activer()
        self.demande = creer(quantite=2).demande

    def test_creation_coherente(self):
        d = self.demande
        self.assertEqual(d.etat, Etat.RECUE)
        self.assertTrue(d.reference.startswith("R") and len(d.reference) == 10)
        self.assertEqual(d.total, 2 * 14500)
        self.assertLessEqual(d.detention_jusqu_a, d.plafond_absolu_le)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_reserve, 2)
        self.assertNotIn("699000111", d.telephone_hmac)  # empreinte, pas le numéro
        self.assertEqual(str(d.lignes.get()), "SERUM-30 x2")

    def test_convertie_exige_une_commande(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            DemandeReservation.objects.filter(pk=self.demande.pk).update(etat=Etat.CONVERTIE)

    def test_detention_sous_plafond(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            DemandeReservation.objects.filter(pk=self.demande.pk).update(
                detention_jusqu_a=self.demande.plafond_absolu_le + timedelta(minutes=1)
            )

    def test_total_de_ligne_calcule(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            LigneDemande.objects.filter(demande=self.demande).update(total=1)

    def test_une_detention_par_variante(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            DetentionDemande.objects.create(demande=self.demande, variante=self.variante, quantite=1)

    def test_suppression_de_variante_protegee(self):
        from django.db.models import ProtectedError

        with self.assertRaises(ProtectedError):
            Variante.objects.filter(pk=self.variante.pk).delete()

    def test_horodatages(self):
        self.assertLess(abs((self.demande.cree_le - timezone.now()).total_seconds()), 60)
