"""Phase B : paramètres en base, historisés, et procédure de retour arrière."""

from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.test import TestCase

from catalog.models import Variante
from reservations import services as rs
from reservations.models import DemandeReservation, Etat, HistoriqueParametres, ParametresReservation

from .outils import activer, catalogue, creer


class Parametres(TestCase):
    def setUp(self):
        self.auteur = get_user_model().objects.create_user("direction@example.com", "x" * 16)

    def test_modification_historisee(self):
        p, change = rs.modifier_parametres({"mode_actif": True, "detention_minutes": 120}, acteur=self.auteur)
        self.assertTrue(change)
        h = HistoriqueParametres.objects.get()
        self.assertEqual((h.avant["mode_actif"], h.apres["mode_actif"]), (False, True))
        self.assertEqual((h.avant["detention_minutes"], h.apres["detention_minutes"]), (240, 120))
        self.assertEqual(h.auteur, self.auteur)
        self.assertEqual(p.modifie_par, self.auteur)

    def test_sans_changement_rien_n_est_trace(self):
        _p, change = rs.modifier_parametres({"mode_actif": False}, acteur=self.auteur)
        self.assertFalse(change)
        self.assertFalse(HistoriqueParametres.objects.exists())

    def test_champ_inconnu_ou_invalide_refuse(self):
        with self.assertRaises(ValueError):
            rs.modifier_parametres({"taux_commission": 5}, acteur=self.auteur)
        with self.assertRaises(ValidationError):
            rs.modifier_parametres({"detention_minutes": 2}, acteur=self.auteur)
        self.assertEqual(ParametresReservation.courant().detention_minutes, 240)
        self.assertFalse(HistoriqueParametres.objects.exists())


class RetourArriere(TestCase):
    def setUp(self):
        _m, _z, self.v1 = catalogue(stock=5)
        _m, _z, self.v2 = catalogue(stock=4, sku="AMBRE-30", slug="ambre-test")
        activer()
        creer(quantite=2)
        creer(sku="AMBRE-30", quantite=1, telephone="699000222")

    def test_controle_seul_refuse_si_detentions(self):
        sortie = StringIO()
        with self.assertRaisesMessage(CommandError, "--appliquer"):
            call_command("nevarys_resa_retour_arriere", stdout=sortie)
        self.assertIn("detentions_actives=2", sortie.getvalue())
        self.assertTrue(ParametresReservation.courant().mode_actif)  # rien n'a changé

    def test_retour_arriere_rend_tout_le_stock(self):
        sortie = StringIO()
        call_command("nevarys_resa_retour_arriere", "--appliquer", stdout=sortie)
        self.assertIn("terminees=2", sortie.getvalue())
        self.assertFalse(ParametresReservation.courant().mode_actif)
        self.assertEqual(Variante.objects.get(pk=self.v1.pk).stock_reserve, 0)
        self.assertEqual(Variante.objects.get(pk=self.v2.pk).stock_reserve, 0)
        self.assertEqual(DemandeReservation.objects.filter(etat=Etat.ANNULEE).count(), 2)  # données conservées
        self.assertEqual(rs.verifier_invariants(), [])
        call_command("nevarys_resa_retour_arriere", stdout=StringIO())  # contrôle seul : OK désormais
        etat = rs.retour_arriere()  # idempotent
        self.assertEqual(etat["terminees"], 0)

    def test_ecart_signale_jamais_corrige(self):
        Variante.objects.filter(pk=self.v1.pk).update(stock_reserve=0)
        with self.assertRaises(rs.IncoherenceStock):
            rs.retour_arriere()
