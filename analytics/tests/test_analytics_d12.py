"""D12 — indicateurs définis et réconciliés, exports CSV/PDF, rapports planifiés, droits Direction."""

import tempfile
from datetime import timedelta
from pathlib import Path

from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_workshop, connecter, creer_compte
from analytics import services
from analytics.models import ExportRapport, RapportPlanifie
from orders.models import Commande, StatutPaiement
from payments import services as paiements
from payments.tests.outils import catalogue, passer_commande, prestataire_repond


class Base(TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        r = override_settings(NEVARYS_RAPPORTS_ROOT=Path(self.dossier))
        r.enable()
        self.addCleanup(r.disable)
        self.marche, self.zone, self.variante = catalogue(stock=100, montant=10000)
        self.direction = creer_compte(email="d@example.com", role=DIRECTION)
        aujourdhui = timezone.localdate()
        self.p = (aujourdhui - timedelta(days=6), aujourdhui)

    def payee(self, quantite=1, **kw):
        c, t = passer_commande(self.marche, quantite=quantite, **kw)
        prestataire_repond(t, "complete")
        c.refresh_from_db()
        return c

    def connecte(self, role, email):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav


class IndicateursTests(Base):
    def test_ca_brut_net_encaisse_et_reconciliation(self):
        self.payee(quantite=2)  # 20 000 + 1 500 de livraison
        self.payee(quantite=1)  # 10 000 + 1 500
        f = services.finances(self.p)
        self.assertEqual((f["commandes"], f["brut"], f["remises"], f["encaisse"]), (2, 33000, 0, 33000))
        self.assertEqual(f["net"], 33000)
        self.assertEqual(f["panier_moyen"], 15000)
        self.assertEqual(services.reconciliation(self.p)["ecart"], 0)

    def test_remboursement_reduit_le_net_pas_le_brut(self):
        c = self.payee()
        paiements.rembourser(c, self.direction, 4000, "Geste", mode="manuel", moyen="M", preuve="R")
        f = services.finances(self.p)
        self.assertEqual((f["brut"], f["rembourse"], f["net"]), (11500, 4000, 7500))

    def test_remise_et_carte_cadeau_sont_distinguees(self):
        from giftcards import services as cartes
        from orders import services as cs

        carte, code = cartes.offrir(5000, self.direction, "Test")
        commande = cs.creer_commande(
            self.marche,
            [cs.LigneDemandee("SERUM-30", 1)],
            cs.Coordonnees("Aïcha Test", "+237699000000", "a@example.com", "douala-pilote", "Akwa", ""),
            "mtn",
            "web",
            fournisseur="simule",
            code_carte=code,
        )
        prestataire_repond(paiements.initier(commande.tentatives.get()), "complete")
        f = services.finances(self.p)
        self.assertEqual((f["brut"], f["carte"], f["encaisse"]), (11500, 5000, 6500))
        self.assertEqual(services.reconciliation(self.p)["ecart"], 0)

    def test_cartes_vendues_hors_chiffre_d_affaires(self):
        from giftcards import services as cartes
        from orders import services as cs

        commande, _carte = cartes.acheter(
            25000, cs.Coordonnees("Aïcha Test", "+237699000000", "a@example.com", "", "", ""), "mtn"
        )
        prestataire_repond(paiements.initier(commande.tentatives.get()), "complete")
        f = services.finances(self.p)
        self.assertEqual((f["brut"], f["cartes_vendues"]), (0, 25000))
        self.assertEqual(services.reconciliation(self.p)["ecart"], 0)  # l'achat de carte est bien un paiement vérifié

    def test_ecart_detecte_si_le_total_d_une_commande_ne_correspond_plus_au_paiement(self):
        c = self.payee()
        from payments.models import TentativePaiement

        TentativePaiement.objects.filter(commande=c).update(montant=1)
        self.assertEqual(services.reconciliation(self.p)["ecart"], 11500 - 1)

    def test_commandes_annulees_ou_non_payees_exclues(self):
        c = self.payee()
        Commande.objects.filter(pk=c.pk).update(annulee_le=timezone.now())
        passer_commande(self.marche)  # en attente
        self.assertEqual(services.finances(self.p)["commandes"], 0)
        self.assertEqual(Commande.objects.filter(statut_paiement=StatutPaiement.EN_ATTENTE).count(), 1)

    def test_periode_invalide_ramenee_au_defaut(self):
        d, f = services.periode("n'importe quoi", "2099-01-01")
        self.assertEqual(f, timezone.localdate())
        self.assertEqual((f - d).days, 29)
        d, f = services.periode("2030-01-02", "2030-01-01")
        self.assertLessEqual(d, f)

    def test_toutes_les_vues_calculent_sans_erreur_avec_des_donnees(self):
        self.payee(quantite=2)
        for cle in services.VUES:
            with self.subTest(cle=cle):
                donnees = services.VUES[cle](self.p)
                self.assertIn("kpis", donnees)
                if donnees["serie"]:
                    self.assertEqual(len(donnees["serie"][0]), len(donnees["serie"][1]))

    def test_produits_et_geographie(self):
        self.payee(quantite=3)
        top = services.produits(self.p)["lignes"]
        self.assertEqual((top[0][2], top[0][3]), ("SERUM-30", 3))
        self.assertEqual(services.geographie(self.p)["lignes"][0][0], self.zone.libelle)


class ExportsTests(Base):
    def test_csv_neutralise_les_formules_et_donne_le_bom(self):
        self.assertEqual(services._cellule("=1+1"), "'=1+1")
        octets, _n = services.en_csv("apercu", self.p)
        self.assertTrue(octets.startswith("﻿".encode()))
        self.assertIn(b"CA brut", octets)

    def test_pdf_valide(self):
        self.payee()
        octets, _n = services.en_pdf("ventes", self.p)
        self.assertTrue(octets.startswith(b"%PDF-1.4"))
        self.assertIn(b"%%EOF", octets)

    def test_generation_stocke_un_fichier_prive_sous_nom_opaque(self):
        export = services.generer("ventes", self.p, "csv", self.direction)
        self.assertTrue((Path(self.dossier) / export.cle).exists())
        self.assertNotIn("ventes", export.cle)

    def test_cycle_genere_les_rapports_echus_une_seule_fois(self):
        r = RapportPlanifie.objects.create(vue="ventes", prochain_le=timezone.now() - timedelta(days=30), jours=7)
        self.assertEqual(services.cycle(), {"rapports_generes": 1})
        self.assertEqual(services.cycle(), {"rapports_generes": 0})  # pas de rafale de rattrapage
        r.refresh_from_db()
        self.assertGreater(r.prochain_le, timezone.now())
        self.assertEqual(ExportRapport.objects.filter(planifie=r).count(), 1)
        RapportPlanifie.objects.filter(pk=r.pk).update(actif=False, prochain_le=timezone.now() - timedelta(days=1))
        self.assertEqual(services.cycle(), {"rapports_generes": 0})


class WorkshopTests(Base):
    def test_droits_direction_seule_et_campagnes_pour_catalogue(self):
        direction = self.connecte(DIRECTION, "d1@example.com")
        chemins = (
            ["/analytics/"]
            + [
                f"/analytics/{c}/"
                for c in (
                    "ventes",
                    "commandes",
                    "produits",
                    "clients",
                    "geographie",
                    "stocks",
                    "paiements",
                    "fidelite",
                    "conversions",
                    "campagnes",
                )
            ]
            + ["/rapports/", "/rapports/generer/", "/rapports/planifies/", "/rapports/historique/"]
        )
        for chemin in chemins:
            self.assertEqual(direction.get(chemin).status_code, 200, chemin)
        for n, role in enumerate((CATALOGUE, LOGISTIQUE)):
            nav = self.connecte(role, f"x{n}@example.com")
            for chemin in ("/analytics/", "/analytics/ventes/", "/rapports/", "/rapports/historique/"):
                self.assertEqual(nav.get(chemin).status_code, 403, chemin)
            self.assertEqual(nav.get("/analytics/campagnes/").status_code, 200 if role == CATALOGUE else 403)

    def test_page_affiche_definitions_graphique_accessible_et_reconciliation(self):
        self.payee(quantite=2)
        page = self.connecte(DIRECTION, "d1@example.com").get("/analytics/").content.decode()
        self.assertIn("Réconcilié", page)
        self.assertIn("Définitions des indicateurs", page)
        self.assertIn('role="group"', page)
        self.assertIn("data-barres", page)
        self.assertNotIn('style="', page)
        self.assertIn("Voir les données (tableau)", page)
        self.assertIn("data-graphique", page)

    def test_generation_et_telechargement_traces(self):
        from operations.models import AuditEvent

        direction = self.connecte(DIRECTION, "d1@example.com")
        fin = timezone.localdate() - timedelta(days=1)
        reponse = direction.post(
            "/rapports/generer/",
            {"vue": "ventes", "format": "csv", "du": (fin - timedelta(days=5)).isoformat(), "au": fin.isoformat()},
        )
        export = ExportRapport.objects.get()
        self.assertRedirects(reponse, f"/rapports/export/{export.pk}/", fetch_redirect_response=False)
        fichier = direction.get(f"/rapports/export/{export.pk}/")
        self.assertEqual(
            (fichier.status_code, fichier["X-Content-Type-Options"], fichier["Cache-Control"]),
            (200, "nosniff", "private, no-store"),
        )
        self.assertIn("attachment", fichier["Content-Disposition"])
        self.assertEqual(AuditEvent.objects.filter(action=AuditEvent.Action.RAPPORT).count(), 2)
        cat = self.connecte(CATALOGUE, "c1@example.com")
        self.assertEqual(cat.get(f"/rapports/export/{export.pk}/").status_code, 403)

    def test_generation_refuse_une_periode_incoherente(self):
        direction = self.connecte(DIRECTION, "d1@example.com")
        reponse = direction.post(
            "/rapports/generer/", {"vue": "ventes", "format": "pdf", "du": "2030-02-01", "au": "2030-01-01"}
        )
        self.assertContains(reponse, "Période invalide")
        self.assertFalse(ExportRapport.objects.exists())

    def test_planification_pause_et_suppression(self):
        direction = self.connecte(DIRECTION, "d1@example.com")
        direction.post("/rapports/planifies/", {"vue": "ventes", "format": "csv", "frequence": "hebdo", "jours": "7"})
        r = RapportPlanifie.objects.get()
        self.assertGreater(r.prochain_le, timezone.now())
        direction.post("/rapports/planifies/", {"action": "basculer", "pk": r.pk})
        r.refresh_from_db()
        self.assertFalse(r.actif)
        self.assertContains(
            direction.post(
                "/rapports/planifies/", {"vue": "ventes", "format": "csv", "frequence": "hebdo", "jours": "0"}
            ),
            "",
        )
        direction.post("/rapports/planifies/", {"action": "supprimer", "pk": r.pk})
        self.assertFalse(RapportPlanifie.objects.exists())
