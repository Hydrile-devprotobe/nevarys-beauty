"""LOT 07 (R-64) : bornes du rapprochement. Mesure de volumes (NEVARYS_VOLUMES=500,2000) désactivée par défaut ;
le test de borne (constat « incomplet », jamais de faux vert) s'exécute toujours."""

import os
import time
import tracemalloc
from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from catalog.tests.fabriques import marche_cm, zone
from commissions import rapprochement
from commissions import services as ledger

from .outils import socle, vente


class Bornes(TestCase):
    def setUp(self):
        socle(self)

    def creer(self, n):
        m, z = marche_cm(), zone(marche_cm())
        for _ in range(n):
            c, _att = vente(m, z, self.a1, sous_total=20000)
            ledger.traiter_commande(c.pk, maintenant=timezone.now() + timedelta(days=20))

    def test_au_dela_de_la_limite_le_resultat_est_incomplet_et_jamais_vert(self):
        self.creer(3)
        r = rapprochement.rapprocher()
        self.assertEqual(r.critiques, [])
        from unittest import mock

        with mock.patch("commissions.rapprochement.limite_rapprochement", return_value=2):
            r = rapprochement.rapprocher()
        self.assertIn("rapprochement_incomplet", {c.code for c in r.critiques})
        self.assertGreater(r.controles, 0)  # les agrégats SQL restent exécutés
        # le rapprochement par lots contrôle TOUT, sans constat d'incomplétude
        with mock.patch("commissions.rapprochement.limite_rapprochement", return_value=2):
            complet = rapprochement.rapprocher_par_lots()
        self.assertEqual(complet.critiques, [])
        self.assertEqual(complet.reste, False)

    def test_un_lot_detecte_une_falsification_au_dela_de_la_premiere_page(self):
        from unittest import mock

        from commissions.models import Commission

        self.creer(4)
        dernier = Commission.objects.order_by("-pk").first()
        Commission.objects.filter(pk=dernier.pk).update(montant_net=dernier.montant_net - 1)  # projection falsifiée
        with mock.patch("commissions.rapprochement.limite_rapprochement", return_value=2):
            tete = rapprochement.rapprocher()
            lots = rapprochement.rapprocher_par_lots()
        self.assertNotIn(
            "projection", {c.code for c in tete.critiques}
        )  # hors de la première page, mais signalée incomplète
        self.assertIn("rapprochement_incomplet", {c.code for c in tete.critiques})
        self.assertIn("projection", {c.code for c in lots.critiques})


class BornesRetraits(TestCase):
    def setUp(self):
        from retraits.tests.outils import preparer

        preparer(self)

    def test_retraits_au_dela_de_la_limite_incomplet(self):
        from unittest import mock

        from retraits import services

        services.demander_retrait(self.a1.pk, 5000, "v1")
        services.demander_retrait(self.a1.pk, 5000, "v2")
        with mock.patch("commissions.rapprochement.limite_rapprochement", return_value=0):
            r = rapprochement.rapprocher()
        incompletes = [c for c in r.critiques if c.code == "rapprochement_incomplet"]
        self.assertTrue(incompletes)


class Mesure(TestCase):
    """Volumes fictifs croissants : durée, requêtes et mémoire de pointe (affichées, sans assertion de performance)."""

    def setUp(self):
        socle(self)

    def test_mesure(self):
        volumes = [int(v) for v in os.environ.get("NEVARYS_VOLUMES", "").split(",") if v]
        if not volumes:
            self.skipTest("mesure de volumes désactivée (NEVARYS_VOLUMES=500,2000)")
        m, z = marche_cm(), zone(marche_cm())
        total = 0
        for cible in volumes:
            while total < cible:
                c, _att = vente(m, z, self.a1, sous_total=20000)
                ledger.traiter_commande(c.pk, maintenant=timezone.now() + timedelta(days=20))
                total += 1
            tracemalloc.start()
            debut = time.perf_counter()
            with CaptureQueriesContext(connection) as q:
                r = rapprochement.rapprocher()
            duree = time.perf_counter() - debut
            _courant, pic = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            print(  # noqa: T201
                f"VOLUME commissions={total} duree_s={duree:.2f} requetes={len(q)} pic_Mo={pic / 1e6:.1f} "
                f"critiques={len(r.critiques)} avertissements={len(r.avertissements)}"
            )


class ArretSurEtLots(TestCase):
    def setUp(self):
        socle(self)

    def test_l_arret_sur_se_leve_par_un_rapprochement_complet_meme_au_dela_de_la_limite(self):
        from unittest import mock

        from commissions.models import ParametresCommission

        m, z = marche_cm(), zone(marche_cm())
        for _ in range(3):
            c, _att = vente(m, z, self.a1, sous_total=20000)
            ledger.traiter_commande(c.pk, maintenant=timezone.now() + timedelta(days=20))
        ParametresCommission.objects.update(bloque_par_rapprochement=True, motif_blocage="test")
        with mock.patch("commissions.rapprochement.limite_rapprochement", return_value=2):
            rapprochement.lever_arret(
                acteur=self.e["finance"], motif="Contrôle complet par lots, aucun constat restant"
            )
        self.assertFalse(ParametresCommission.courants().bloque_par_rapprochement)
