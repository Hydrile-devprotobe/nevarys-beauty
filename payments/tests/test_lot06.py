"""LOT 06 : paiements clients durcis — corps borné, aucune sortie réseau, contrat d’adaptateur versionné."""

import socket
from unittest import mock

from django.test import TestCase

from payments import services as paiements
from payments.fournisseurs import base
from payments.fournisseurs.base import Fournisseur, fournisseur
from payments.fournisseurs.simule import Simule

from .outils import catalogue, passer_commande, prestataire_repond


class Durcissement(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=2)

    def test_corps_de_notification_borne_avant_toute_lecture(self):
        code, resultat = paiements.traiter_notification("simule", b"x" * (paiements.TAILLE_MAX_NOTIFICATION + 1), {})
        self.assertEqual((code, resultat), (413, "trop_gros"))

    def test_aucun_prestataire_reel_n_est_appelable_ici(self):
        with self.assertRaises(ValueError):
            fournisseur("notchpay")  # garde NEVARYS_PAIEMENT_RESEAU_INTERDIT (tests et développement local)

    def test_aucune_sortie_reseau_pendant_un_paiement_simule_complet(self):
        """Toute tentative de connexion sortante ferait échouer ce test : la simulation reste 100 % locale."""

        def interdit(*a, **k):
            raise AssertionError("connexion réseau sortante interdite en simulation")

        with (
            mock.patch.object(socket.socket, "connect", interdit),
            mock.patch.object(socket, "create_connection", interdit),
        ):
            commande, tentative = passer_commande(self.marche)
            self.assertEqual(prestataire_repond(tentative, "complete"), (200, "reussie"))
            commande.refresh_from_db()
            self.assertEqual(commande.statut_paiement, "paye")

    def test_contrat_d_adaptateur_versionne_et_complet(self):
        self.assertEqual(base.CONTRAT_VERSION, "1.0")
        for classe in (Simule,):
            self.assertEqual(classe.version_contrat, "1.0")
            for methode in ("initier", "consulter", "annuler", "verifier_signature", "lire_notification", "rembourser"):
                self.assertTrue(callable(getattr(classe, methode)), methode)
        # remboursement optionnel : l'interface abstraite le déclare non supporté
        with self.assertRaises(base.NonSupporte):
            Fournisseur().rembourser(None, 1, "x")
