"""Conformité de l'adaptateur de décaissement (contrat 1.0) et absence de sortie réseau."""

import socket
from unittest import mock

from django.test import TestCase

from payments.fournisseurs.base import ErreurDefinitive, ErreurIncertaine, NonSupporte
from retraits import adaptateur, services
from retraits.models import PayoutSimule

from .outils import preparer


class Conformite(TestCase):
    def setUp(self):
        preparer(self, numero="+237655000000")
        self.a = adaptateur.adaptateur()

    def test_version_et_methodes_du_contrat(self):
        self.assertEqual(self.a.version_contrat, adaptateur.CONTRAT_VERSION)
        for m in ("decaisser", "consulter", "verifier_signature", "lire_notification", "rembourser", "rapprocher"):
            self.assertTrue(callable(getattr(self.a, m)), m)
        with self.assertRaises(NonSupporte):  # remboursement optionnel : non supporté par défaut
            self.a.rembourser(cle="x", montant=1, motif="y")

    def test_decaissement_idempotent_par_reference_et_statut_lisible(self):
        r = self.a.decaisser(cle="RT-A-1", montant=5000, devise="XAF", operateur="mtn", numero="+237655000000")
        self.assertEqual(self.a.consulter(cle="RT-A-1").statut, adaptateur.REUSSI)
        self.a.decaisser(cle="RT-A-1", montant=5000, devise="XAF", operateur="mtn", numero="+237655000000")
        self.assertEqual(PayoutSimule.objects.get().emissions, 2)  # le rejeu est détecté, jamais silencieux
        self.assertTrue(r.reference_fournisseur.startswith("SIM-"))
        self.assertIsNone(self.a.consulter(cle="inconnue").statut)

    def test_erreurs_normalisees_et_entrees_invalides(self):
        for fin, erreur in (("03", ErreurDefinitive), ("04", ErreurIncertaine), ("05", ErreurIncertaine)):
            with self.assertRaises(erreur):
                self.a.decaisser(
                    cle=f"RT-{fin}", montant=100, devise="XAF", operateur="mtn", numero=f"+2376550000{fin}"
                )
        for montant, devise in ((0, "XAF"), (-5, "XAF"), (100, "EUR"), (1.5, "XAF")):
            with self.assertRaises(ErreurDefinitive):
                self.a.decaisser(cle="RT-X", montant=montant, devise=devise, operateur="mtn", numero="+237655000000")

    def test_signature_horodatage_et_relevé(self):
        self.a.decaisser(cle="RT-S", montant=100, devise="XAF", operateur="mtn", numero="+237655000000")
        corps, entetes = adaptateur.Simule.notification("RT-S")
        self.assertTrue(self.a.verifier_signature(corps, entetes))
        self.assertFalse(self.a.verifier_signature(corps + b" ", entetes))
        self.assertFalse(self.a.verifier_signature(corps, {}))
        self.assertEqual(self.a.rapprocher([{"reference": "RT-S", "statut": "success", "montant": 100}]), [])
        self.assertEqual(len(self.a.rapprocher([{"reference": "RT-S", "statut": "failed", "montant": 100}])), 1)
        self.assertEqual(
            self.a.rapprocher([{"reference": "?", "statut": "success", "montant": 1}])[0]["ecart"],
            "inconnu_du_prestataire",
        )

    def test_aucun_adaptateur_reel_et_aucune_sortie_reseau(self):
        with self.settings(NEVARYS_PAYOUT_ADAPTATEUR="notchpay"), self.assertRaises(ValueError):
            adaptateur.adaptateur()

        def interdit(*a, **k):
            raise AssertionError("connexion réseau sortante interdite en simulation")

        with (
            mock.patch.object(socket.socket, "connect", interdit),
            mock.patch.object(socket, "create_connection", interdit),
        ):
            d, _c = services.demander_retrait(self.a1.pk, 10000, "reseau")
            services.revoir(d.pk, acteur=self.e["finance"], accepter=True)
            services.approuver(d.pk, acteur=self.e["direction"], accepter=True)
            self.assertEqual(services.soumettre(d.pk, acteur=self.e["finance2"]).statut, "reussi")

    def test_secret_absent_refuse_toute_signature(self):
        with self.settings(NEVARYS_PAYOUT_SECRET_SIMULE=""):
            self.assertFalse(self.a.verifier_signature(b"{}", {"X-Sim-Timestamp": "1", "X-Sim-Signature": "0"}))
