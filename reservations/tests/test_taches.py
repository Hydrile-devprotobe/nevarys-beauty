"""Phase C : expiration dans le processus de tâches et contrôle de supervision (R-37)."""

import tempfile
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from catalog.models import Variante
from reservations.models import DemandeReservation, Etat
from supervision import services as supervision
from supervision.models import PassageTache

from .outils import activer, catalogue, creer

COMMANDE = "storefront.management.commands.nevarys_taches"


class ExpirationDansLesTaches(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=5)
        activer()
        self.d = creer(quantite=2).demande
        DemandeReservation.objects.filter(pk=self.d.pk).update(detention_jusqu_a=timezone.now() - timedelta(minutes=1))
        # Comme core/tests/test_exploitation.py : la boucle fermerait la connexion de la transaction de test.
        for patcheur in (
            mock.patch(f"{COMMANDE}.close_old_connections"),
            mock.patch(f"{COMMANDE}.BATTEMENT", Path(tempfile.mkdtemp()) / "battement"),
        ):
            patcheur.start()
            self.addCleanup(patcheur.stop)

    def test_un_passage_expire_et_rend_le_stock(self):
        call_command("nevarys_taches", "--une-fois", stdout=StringIO())
        self.d.refresh_from_db()
        self.assertEqual(self.d.etat, Etat.EXPIREE)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_reserve, 0)
        self.assertEqual(PassageTache.objects.get().bilan.get("resa_expirees"), 1)

    def test_panne_paiement_n_empeche_pas_l_expiration(self):
        with mock.patch(f"{COMMANDE}.reconcilier", side_effect=RuntimeError("prestataire injoignable")):
            with self.assertLogs("nevarys.taches", "ERROR"):
                call_command("nevarys_taches", "--une-fois", stdout=StringIO())
        self.d.refresh_from_db()
        self.assertEqual(self.d.etat, Etat.EXPIREE)
        passage = PassageTache.objects.get()
        self.assertFalse(passage.ok)  # l'échec reste visible en supervision
        self.assertEqual(passage.erreur, "RuntimeError")

    def test_panne_expiration_signalee_et_paiements_traites(self):
        with mock.patch(f"{COMMANDE}.cycle_reservations", side_effect=RuntimeError("x")):
            with mock.patch(f"{COMMANDE}.reconcilier", return_value={"rapproches": 0}) as rec:
                with self.assertLogs("nevarys.taches", "ERROR"):
                    call_command("nevarys_taches", "--une-fois", stdout=StringIO())
        rec.assert_called_once()
        self.assertFalse(PassageTache.objects.get().ok)


class ControleSupervision(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=5)

    def test_desactive_sans_detention(self):
        self.assertEqual(supervision.reservations()["etat"], "ok")

    def test_retard_d_expiration_en_alerte(self):
        activer()
        d = creer().demande
        self.assertEqual(supervision.reservations()["etat"], "ok")
        DemandeReservation.objects.filter(pk=d.pk).update(detention_jusqu_a=timezone.now() - timedelta(hours=1))
        controle = supervision.reservations()
        self.assertEqual(controle["etat"], "alerte")
        self.assertIn("échue depuis", controle["detail"])
        self.assertIn(controle, supervision.etat_global()["controles"])

    def test_cle_absente_en_alerte(self):
        activer()
        creer()
        with override_settings(NEVARYS_RESA_CLE_HMAC=""):
            self.assertEqual(supervision.reservations()["etat"], "alerte")
