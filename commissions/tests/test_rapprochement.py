"""LOT 05, phase E/F : rapprochement en lecture seule, arrêt sûr, commandes de gestion."""

from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from commissions import rapprochement, services
from commissions.models import Commission, ControleRapprochement, ParametresCommission

from .outils import socle, vente


class Rapprochement(TestCase):
    def setUp(self):
        socle(self)
        self.commande, _a = vente(self.marche, self.zone, self.a1)
        self.c = services.traiter_commande(self.commande.pk)

    def test_ledger_sain_aucun_constat_critique_et_lecture_seule(self):
        avant = ControleRapprochement.objects.count()
        r = rapprochement.rapprocher()
        self.assertEqual((r.critiques, r.controles), ([], 15))
        self.assertEqual(ControleRapprochement.objects.count(), avant)  # rien n'est écrit

    def test_projection_falsifiee_detectee_puis_arret_sur_et_levee_impossible(self):
        Commission.objects.filter(pk=self.c.pk).update(montant_net=self.c.montant_net - 1)
        r = rapprochement.rapprocher()
        self.assertIn("projection", [c.code for c in r.critiques])
        controle = rapprochement.consigner(r, acteur=self.e["finance"], arret_sur=True)
        self.assertTrue(controle.arret_sur)
        self.assertTrue(ParametresCommission.courants().bloque_par_rapprochement)
        with self.assertRaises(services.CommissionRefusee) as e:
            rapprochement.lever_arret(acteur=self.e["finance"], motif="Tentative de levée malgré le constat critique")
        self.assertEqual(e.exception.code, "critique")
        services.traiter_commande(self.commande.pk, maintenant=timezone.now() + timedelta(days=20))
        self.c.refresh_from_db()
        self.assertEqual(self.c.statut, "en_attente")  # aucune validation pendant l'arrêt sûr

    def test_vente_devenue_ineligible_signalee_avant_traitement(self):
        self.commande.annulee_le = timezone.now()
        self.commande.save(update_fields=["annulee_le"])
        r = rapprochement.rapprocher()
        self.assertIn("a_compenser", [c.code for c in r.avertissements])
        services.traiter_commande(self.commande.pk)
        self.assertFalse(rapprochement.rapprocher().constats)

    def test_commandes_de_gestion(self):
        sortie = StringIO()
        call_command("commissions_traiter", stdout=sortie)
        self.assertIn("ventes traitées : 1", sortie.getvalue())
        sortie = StringIO()
        call_command("commissions_rapprocher", stdout=sortie)
        self.assertIn("critiques : 0", sortie.getvalue())
        Commission.objects.filter(pk=self.c.pk).update(montant_net=0)
        with self.assertRaises(SystemExit) as e:
            call_command("commissions_rapprocher", "--consigner", stdout=StringIO())
        self.assertEqual(e.exception.code, 1)
        self.assertEqual(ControleRapprochement.objects.count(), 1)
