"""LOT 03 — Phase E : préparation, livraison, retour et encaissement à la livraison SIMULÉ.

Points vérifiés : aucune commande marquée payée par une expédition, une livraison ou une déclaration ; états de
livraison et de paiement indépendants ; idempotence ; séparation déclarant / vérificateur / rapprocheur ;
corrections à double validation ; drapeau désactivé par défaut ; retour sans remise en stock automatique.
"""

from django.test import TestCase, override_settings

from accounts.roles import DIRECTION, FINANCE, LECTURE, LOGISTIQUE
from accounts.tests.outils import client_workshop, connecter, creer_compte
from catalog.models import Variante
from inventory.models import MouvementStock, TypeMouvement
from livraisons import services as ls
from livraisons.models import (
    Coursier,
    Encaissement,
    Livraison,
    NatureEcart,
    ResolutionEcart,
    StatutCorrection,
    StatutEncaissement,
    StatutLivraison,
    TentativeLivraison,
)
from operations.models import AuditEvent
from orders.models import StatutLogistique, StatutPaiement
from reservations import services as rs
from reservations.tests.outils import activer, catalogue, creer


def stock(v):
    v = Variante.objects.get(pk=v.pk)
    return v.stock_physique, v.stock_reserve


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=10)
        activer()
        self.log = creer_compte(email="log@nevarys.test", role=LOGISTIQUE)
        self.fin1 = creer_compte(email="fin1@nevarys.test", role=FINANCE)
        self.fin2 = creer_compte(email="fin2@nevarys.test", role=FINANCE)
        self.coursier = Coursier.objects.create(libelle="LIV-01")
        demande = creer(quantite=2).demande
        rs.confirmer(demande.pk, acteur=self.log)
        self.commande, _c = rs.convertir_en_commande(
            demande.pk, acteur=self.log, zone_id=self.zone.pk, accord_client=True
        )

    def expedier(self):
        """Préparation puis expédition par la vue historique (point de contrôle inchangé)."""
        nav = client_workshop()
        connecter(nav, self.log)
        url = f"/commandes/{self.commande.reference}/"
        nav.post(url, {"action": "preparer"})
        ls.verifier_articles(self.commande.pk, acteur=self.log)
        ls.emballer(self.commande.pk, acteur=self.log)
        ls.affecter_coursier(self.commande.pk, acteur=self.log, coursier_id=self.coursier.pk)
        nav.post(url, {"action": "expedier", "exp-transporteur": "LIV-01", "exp-numero_suivi": ""})
        self.commande.refresh_from_db()
        return nav

    def livrer(self, cle="t1"):
        return ls.enregistrer_tentative(
            self.commande.pk, acteur=self.log, resultat="livree", preuve="main_propre", cle=cle
        )


class DrapeauDesactive(Base):
    def test_par_defaut_aucune_expedition_sans_paiement_ni_encaissement(self):
        self.assertFalse(ls.simulation_active())
        nav = client_workshop()
        connecter(nav, self.log)
        nav.post(f"/commandes/{self.commande.reference}/", {"action": "preparer"})
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.A_PREPARER)
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.declarer(self.commande.pk, acteur=self.log, montant=100, mode="especes", cle="x")
        self.assertEqual(e.exception.code, "desactive")
        self.assertFalse(Encaissement.objects.exists())

    @override_settings(NEVARYS_RESA_EXPEDITION_SANS_PAIEMENT=True)
    def test_expedition_sans_simulation_ne_permet_pas_la_remise(self):
        self.expedier()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.EXPEDIEE)
        self.assertFalse(Encaissement.objects.exists())
        with self.assertRaises(ls.LivraisonRefusee) as e:
            self.livrer()
        self.assertEqual(e.exception.code, "paiement")

    def test_production_refuse_le_drapeau_hors_demonstration(self):
        import subprocess
        import sys

        env = {
            "NEVARYS_ENV": "recette",
            "NEVARYS_COD_SIMULATION": "1",
            "DJANGO_SETTINGS_MODULE": "nevarys.settings.production",
            "PATH": "/usr/bin:/bin",
        }
        resultat = subprocess.run(
            [sys.executable, "-c", "import django; django.setup()"], env=env, capture_output=True, text=True
        )
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("NEVARYS_COD_SIMULATION", resultat.stderr)

    def test_environnement_demo_admis_et_seul_a_accepter_la_simulation(self):
        """LOT 04 (revue M-6) : « demo » est une valeur admise ; la simulation d'encaissement n'y est plus refusée."""
        import subprocess
        import sys

        env = {
            "NEVARYS_ENV": "demo",
            "NEVARYS_COD_SIMULATION": "1",
            "DJANGO_SETTINGS_MODULE": "nevarys.settings.production",
            "PATH": "/usr/bin:/bin",
        }
        resultat = subprocess.run(
            [sys.executable, "-c", "import django; django.setup()"], env=env, capture_output=True, text=True
        )
        self.assertNotIn("NEVARYS_ENV doit valoir", resultat.stderr)
        self.assertNotIn("n'est admis qu'en démonstration isolée", resultat.stderr)


@override_settings(NEVARYS_COD_SIMULATION=True)
class Simulation(Base):
    def test_parcours_complet_jamais_marque_paye(self):
        self.expedier()
        self.assertEqual(stock(self.variante), (8, 0))  # consommé une seule fois à l'expédition
        encaissement = Encaissement.objects.get()
        self.assertEqual((encaissement.montant_du, encaissement.statut), (self.commande.total, StatutEncaissement.DU))
        self.livrer()
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.LIVREE)
        self.assertEqual(self.commande.statut_paiement, StatutPaiement.EN_ATTENTE)  # jamais payé à la livraison
        ls.declarer(self.commande.pk, acteur=self.log, montant=self.commande.total, mode="especes", cle="d1")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_paiement, StatutPaiement.EN_ATTENTE)  # ni sur déclaration
        ls.verifier(self.commande.pk, acteur=self.fin1, montant_recu=self.commande.total)
        ls.rapprocher(self.commande.pk, acteur=self.fin2, reference="BORD-001")
        encaissement.refresh_from_db()
        self.commande.refresh_from_db()
        self.assertEqual(encaissement.statut, StatutEncaissement.RAPPROCHE)
        self.assertEqual(self.commande.statut_paiement, StatutPaiement.EN_ATTENTE)  # simulation : aucun paiement créé
        self.assertFalse(self.commande.tentatives.exists())
        operations = list(
            AuditEvent.objects.filter(action=AuditEvent.Action.ENCAISSEMENT)
            .order_by("cree_le", "id")
            .values_list("details__operation", flat=True)
        )
        self.assertEqual(operations, ["declaration", "verification", "rapprochement"])

    def test_double_declaration_idempotente_et_divergente_refusee(self):
        self.expedier()
        self.livrer()
        ls.declarer(self.commande.pk, acteur=self.log, montant=1000, mode="especes", cle="d1")
        ls.declarer(self.commande.pk, acteur=self.log, montant=1000, mode="especes", cle="d1")  # rejeu
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.declarer(self.commande.pk, acteur=self.log, montant=2000, mode="especes", cle="d2")
        self.assertEqual(e.exception.code, "double")
        self.assertEqual(Encaissement.objects.get().montant_declare, 1000)

    def test_declaration_avant_remise_montant_invalide_et_permission(self):
        self.expedier()
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.declarer(self.commande.pk, acteur=self.log, montant=1000, mode="especes", cle="d1")
        self.assertEqual(e.exception.code, "livraison")
        self.livrer()
        for montant in (0, -5, "1000", 10.5):
            with self.assertRaises(ls.LivraisonRefusee):
                ls.declarer(self.commande.pk, acteur=self.log, montant=montant, mode="especes", cle="d1")
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.declarer(self.commande.pk, acteur=self.fin1, montant=1000, mode="especes", cle="d1")
        self.assertEqual(e.exception.code, "permission")

    def test_separation_des_taches_et_petite_equipe_suspendue(self):
        direction = creer_compte(email="dir@nevarys.test", role=DIRECTION)
        self.expedier()
        self.livrer()
        ls.declarer(self.commande.pk, acteur=direction, montant=self.commande.total, mode="especes", cle="d1")
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.verifier(self.commande.pk, acteur=direction, montant_recu=self.commande.total)
        self.assertEqual(e.exception.code, "separation")  # une seule personne : l'opération reste suspendue
        ls.verifier(self.commande.pk, acteur=self.fin1, montant_recu=self.commande.total)
        for acteur in (direction, self.fin1):
            with self.assertRaises(ls.LivraisonRefusee) as e:
                ls.rapprocher(self.commande.pk, acteur=acteur, reference="BORD-1")
            self.assertEqual(e.exception.code, "separation")
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.verifier(self.commande.pk, acteur=self.log, montant_recu=1)
        self.assertEqual(e.exception.code, "permission")

    def test_ecart_puis_correction_a_double_validation(self):
        self.expedier()
        self.livrer()
        total = self.commande.total
        ls.declarer(self.commande.pk, acteur=self.log, montant=total, mode="especes", cle="d1")
        ls.verifier(self.commande.pk, acteur=self.fin1, montant_recu=total - 500)
        encaissement = Encaissement.objects.get()
        self.assertEqual(encaissement.statut, StatutEncaissement.ECART)
        self.assertEqual(encaissement.ecart, -500)
        with self.assertRaises(ls.LivraisonRefusee):
            ls.demander_correction(self.commande.pk, acteur=self.fin1, apres=total, motif="court")
        correction = ls.demander_correction(
            self.commande.pk, acteur=self.fin1, apres=total, motif="Billet retrouvé au recomptage de la caisse"
        )
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.decider_correction(correction.pk, acteur=self.fin1, approuver=True)
        self.assertEqual(e.exception.code, "separation")
        with self.assertRaises(ls.LivraisonRefusee):
            ls.demander_correction(self.commande.pk, acteur=self.fin2, apres=total, motif="Deuxième demande en double")
        ls.decider_correction(correction.pk, acteur=self.fin2, approuver=True)
        encaissement.refresh_from_db()
        correction.refresh_from_db()
        self.assertEqual(correction.statut, StatutCorrection.APPROUVEE)
        self.assertEqual((correction.avant, correction.apres), (total - 500, total))
        self.assertEqual(encaissement.statut, StatutEncaissement.VERIFIE)
        with self.assertRaises(ls.LivraisonRefusee):
            ls.decider_correction(correction.pk, acteur=self.fin2, approuver=False)  # déjà décidée

    def test_refus_puis_retour_sans_dette_ni_remise_en_stock_automatique(self):
        self.expedier()
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="refus", cle="t1")
        encaissement = Encaissement.objects.get()
        self.assertEqual(encaissement.statut, StatutEncaissement.REFUSE)
        ls.organiser_retour(self.commande.pk, acteur=self.log, motif="Refus à la porte")
        encaissement.refresh_from_db()
        self.assertEqual(encaissement.statut, StatutEncaissement.RETOURNE)
        self.assertEqual(stock(self.variante), (8, 0))  # rien remis en stock avant contrôle
        ls.recevoir_retour(self.commande.pk, acteur=self.log, conforme=True, motif="Scellé intact, contrôlé")
        self.assertEqual(stock(self.variante), (10, 0))
        self.assertTrue(MouvementStock.objects.filter(type=TypeMouvement.RETOUR_INSPECTE, quantite=2).exists())
        with self.assertRaises(ls.LivraisonRefusee):
            ls.recevoir_retour(self.commande.pk, acteur=self.log, conforme=True, motif="Deuxième réception")
        self.assertEqual(stock(self.variante), (10, 0))  # jamais deux fois
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_paiement, StatutPaiement.EN_ATTENTE)
        self.assertFalse(self.commande.remboursements.exists())  # aucun remboursement automatique

    def test_retour_non_conforme_ne_remet_rien_en_stock(self):
        self.expedier()
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="absent", cle="t1")
        ls.organiser_retour(self.commande.pk, acteur=self.log, motif="Trois rappels sans réponse")
        ls.recevoir_retour(self.commande.pk, acteur=self.log, conforme=False, motif="Emballage écrasé")
        self.assertEqual(stock(self.variante), (8, 0))
        self.assertTrue(Livraison.objects.get().statut == StatutLivraison.RETOURNEE)

    def test_tentatives_idempotentes_bornees_et_preuve_obligatoire(self):
        self.expedier()
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="livree", cle="t0")
        self.assertEqual(e.exception.code, "preuve")
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="absent", cle="t1")
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="absent", cle="t1")  # rejeu
        self.assertEqual(TentativeLivraison.objects.count(), 1)
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="reportee", cle="t1")
        self.assertEqual(e.exception.code, "rejeu")
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="adresse", cle="t2")
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="reportee", cle="t3")
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="absent", cle="t4")
        self.assertEqual(e.exception.code, "max")

    def test_ordre_preparation_et_coursier_inactif(self):
        with self.assertRaises(ls.LivraisonRefusee):
            ls.verifier_articles(self.commande.pk, acteur=self.log)  # pas encore en préparation
        nav = client_workshop()
        connecter(nav, self.log)
        nav.post(f"/commandes/{self.commande.reference}/", {"action": "preparer"})
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.emballer(self.commande.pk, acteur=self.log)
        self.assertEqual(e.exception.code, "ordre")
        self.coursier.actif = False
        self.coursier.save()
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.affecter_coursier(self.commande.pk, acteur=self.log, coursier_id=self.coursier.pk)
        self.assertEqual(e.exception.code, "coursier")


class CommandePayee(TestCase):
    """Commande web payée : la remise passe par le service de livraison avec les effets historiques."""

    def test_livraison_d_une_commande_payee_sans_encaissement(self):
        from payments.tests.outils import catalogue as cat
        from payments.tests.outils import passer_commande, prestataire_repond

        marche, _z, _v = cat(stock=3)
        commande, tentative = passer_commande(marche)
        prestataire_repond(tentative, "complete")
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, StatutPaiement.PAYE)
        log = creer_compte(email="log@nevarys.test", role=LOGISTIQUE)
        coursier = Coursier.objects.create(libelle="LIV-02")
        nav = client_workshop()
        connecter(nav, log)
        url = f"/commandes/{commande.reference}/"
        nav.post(url, {"action": "preparer"})
        ls.affecter_coursier(commande.pk, acteur=log, coursier_id=coursier.pk)
        nav.post(url, {"action": "expedier", "exp-transporteur": "LIV-02", "exp-numero_suivi": ""})
        ls.enregistrer_tentative(commande.pk, acteur=log, resultat="livree", preuve="tiers", cle="p1")
        commande.refresh_from_db()
        self.assertEqual(commande.statut_logistique, StatutLogistique.LIVREE)
        self.assertFalse(Encaissement.objects.exists())


@override_settings(NEVARYS_COD_SIMULATION=True)
class Ecrans(Base):
    def test_pages_et_acces_par_role(self):
        nav = self.expedier()
        self.assertEqual(nav.get("/livraisons/").status_code, 200)
        page = nav.get(f"/livraisons/{self.commande.reference}/")
        self.assertContains(page, "Tentative de livraison")
        self.assertEqual(nav.get("/finance/encaissements/").status_code, 403)  # logistique : pas la finance
        lecture = client_workshop()
        connecter(lecture, creer_compte(email="lect@nevarys.test", role=LECTURE))
        self.assertEqual(lecture.get("/finance/encaissements/").status_code, 200)  # consultation seule
        self.assertEqual(lecture.get("/livraisons/").status_code, 403)
        reponse = lecture.post(
            "/finance/encaissements/", {"action": "verifier", "commande": self.commande.reference, "montant_recu": "1"}
        )
        self.assertEqual(reponse.status_code, 403)
        finance = client_workshop()
        connecter(finance, self.fin1)
        self.assertContains(finance.get("/finance/encaissements/"), self.commande.reference)
        self.assertEqual(finance.get("/livraisons/").status_code, 403)

    def test_tentative_par_l_ecran_avec_cle_d_idempotence(self):
        nav = self.expedier()
        url = f"/livraisons/{self.commande.reference}/"
        donnees = {"action": "tentative", "resultat": "livree", "preuve": "main_propre", "cle": "ecran-1"}
        nav.post(url, donnees)
        nav.post(url, donnees)  # double clic
        self.assertEqual(TentativeLivraison.objects.count(), 1)
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.LIVREE)


@override_settings(NEVARYS_COD_SIMULATION=True)
class CorrectionsRevue(Base):
    """Constats de la revue d'agent LOT 03 (B1, B2, I1, I2) : tests de non-régression."""

    def test_refus_puis_remise_l_encaissement_redevient_du(self):
        self.expedier()
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="refus", cle="r1")
        self.assertEqual(Encaissement.objects.get().statut, StatutEncaissement.REFUSE)
        self.livrer(cle="t2")
        self.assertEqual(Encaissement.objects.get().statut, StatutEncaissement.DU)
        ls.declarer(self.commande.pk, acteur=self.log, montant=self.commande.total, mode="especes", cle="d")
        self.assertEqual(Encaissement.objects.get().statut, StatutEncaissement.DECLARE)
        self.assertTrue(AuditEvent.objects.filter(details__operation="refus_leve").exists())
        self.commande.refresh_from_db()
        self.assertNotEqual(self.commande.statut_paiement, StatutPaiement.PAYE)

    def test_expedition_cod_exige_verification_emballage_et_livreur(self):
        nav = client_workshop()
        connecter(nav, self.log)
        url = f"/commandes/{self.commande.reference}/"
        self.assertContains(nav.get(url), "Marquer en préparation")  # I1 : bouton visible sans paiement
        nav.post(url, {"action": "preparer"})
        reponse = nav.post(url, {"action": "expedier", "exp-transporteur": "LIV-01", "exp-numero_suivi": ""})
        self.assertContains(reponse, "vérifiez les articles")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.EN_PREPARATION)

    def test_marquer_livree_refuse_avec_encaissement_ou_apres_echec(self):
        nav = self.expedier()
        url = f"/commandes/{self.commande.reference}/"
        self.assertNotContains(nav.get(url), "Marquer livrée")
        nav.post(url, {"action": "livrer"})
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.EXPEDIEE)
        # Même commande payée entre-temps : après un échec, la remise passe par l'écran Livraisons.
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="absent", cle="a1")
        type(self.commande).objects.filter(pk=self.commande.pk).update(statut_paiement=StatutPaiement.PAYE)
        Encaissement.objects.all().delete()
        nav.post(url, {"action": "livrer"})
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.EXPEDIEE)
        self.assertEqual(Livraison.objects.get().statut, StatutLivraison.ECHEC)


@override_settings(NEVARYS_COD_SIMULATION=True)
class EcransFinanceEtLivraison(Base):
    """Parcours complet par les écrans : livraison, déclaration, vérification, correction, rapprochement."""

    def test_parcours_par_les_ecrans(self):
        nav_log = self.expedier()
        url = f"/livraisons/{self.commande.reference}/"
        self.assertContains(nav_log.get(url), self.commande.reference)
        self.assertEqual(nav_log.get("/livraisons/?filtre=en_cours").status_code, 200)
        nav_log.post(url, {"action": "tentative", "resultat": "livree", "preuve": "main_propre", "cle": "e1"})
        self.assertEqual(Livraison.objects.get().statut, StatutLivraison.LIVREE)
        total = self.commande.total
        nav_log.post(url, {"action": "declarer", "montant": str(total - 500), "mode": "especes", "cle": "e2"})
        self.assertEqual(Encaissement.objects.get().statut, StatutEncaissement.DECLARE)
        fin1, fin2 = client_workshop(), client_workshop()
        connecter(fin1, self.fin1)
        connecter(fin2, self.fin2)
        ref = self.commande.reference
        self.assertContains(fin1.get("/finance/encaissements/"), ref)
        fin1.post("/finance/encaissements/", {"action": "verifier", "commande": ref, "montant_recu": str(total - 500)})
        e = Encaissement.objects.get()
        self.assertEqual(e.statut, StatutEncaissement.ECART)  # montant reçu inférieur au dû
        fin1.post(
            "/finance/encaissements/",
            {"action": "corriger", "commande": ref, "apres": str(total), "motif": "Recomptage contradictoire"},
        )
        correction = e.corrections.get()
        # Le vérificateur ne décide pas : refus, la correction reste en attente.
        fin1.post(
            "/finance/encaissements/", {"action": "decider", "correction": correction.pk, "decision": "approuver"}
        )
        correction.refresh_from_db()
        self.assertEqual(correction.statut, StatutCorrection.DEMANDEE)
        fin2.post(
            "/finance/encaissements/", {"action": "decider", "correction": correction.pk, "decision": "approuver"}
        )
        e.refresh_from_db()
        self.assertEqual(e.statut, StatutEncaissement.VERIFIE)
        # Le correcteur ne rapproche pas ; une troisième personne de la Finance le fait.
        fin2.post("/finance/encaissements/", {"action": "rapprocher", "commande": ref, "reference": "BRD-1"})
        e.refresh_from_db()
        self.assertEqual(e.statut, StatutEncaissement.VERIFIE)
        fin3 = client_workshop()
        connecter(fin3, creer_compte(email="fin3@nevarys.test", role=FINANCE))
        fin3.post("/finance/encaissements/", {"action": "rapprocher", "commande": ref, "reference": "BRD-1"})
        e.refresh_from_db()
        self.assertEqual(e.statut, StatutEncaissement.RAPPROCHE)
        self.commande.refresh_from_db()
        self.assertNotEqual(self.commande.statut_paiement, StatutPaiement.PAYE)
        self.assertEqual(fin3.get("/finance/encaissements/?statut=rapproche").status_code, 200)

    def test_coursiers_et_droits_d_ecran(self):
        nav = client_workshop()
        connecter(nav, self.log)
        nav.post("/livraisons/livreurs/", {"libelle": "LIV-02"})
        self.assertTrue(Coursier.objects.filter(libelle="LIV-02").exists())
        nav.post("/livraisons/livreurs/", {"libelle": "liv-02"})
        self.assertEqual(Coursier.objects.filter(libelle__iexact="liv-02").count(), 1)
        c = Coursier.objects.get(libelle="LIV-02")
        nav.post("/livraisons/livreurs/", {"action": "basculer", "coursier": c.pk})
        c.refresh_from_db()
        self.assertFalse(c.actif)
        self.assertEqual(nav.post(f"/livraisons/{self.commande.reference}/", {"action": "inconnue"}).status_code, 200)
        lecture = client_workshop()
        connecter(lecture, creer_compte(email="lec@nevarys.test", role=LECTURE))
        self.assertEqual(lecture.get("/livraisons/").status_code, 403)
        reponse = lecture.post(
            "/finance/encaissements/", {"action": "verifier", "commande": self.commande.reference, "montant_recu": "1"}
        )
        self.assertEqual(reponse.status_code, 403)


@override_settings(NEVARYS_COD_SIMULATION=True)
class Lot04PhaseA(Base):
    """LOT 04, phase A : R-48 (résolution d'écart), R-49 (état logistique après retour), R-50 (séparation)."""

    def _ecart(self, manque=500):
        self.expedier()
        self.livrer()
        total = self.commande.total
        ls.declarer(self.commande.pk, acteur=self.log, montant=total, mode="especes", cle="d1")
        ls.verifier(self.commande.pk, acteur=self.fin1, montant_recu=total - manque)
        return Encaissement.objects.get()

    def test_r48_resolution_motivee_a_double_validation_sans_paiement_ni_dette(self):
        enc = self._ecart()
        with self.assertRaises(ls.LivraisonRefusee) as e:  # motif trop court
            ls.demander_resolution_ecart(
                self.commande.pk, acteur=self.fin1, nature=NatureEcart.A_RECOUVRER, motif="court"
            )
        self.assertEqual(e.exception.code, "motif")
        with self.assertRaises(ls.LivraisonRefusee) as e:  # un manquant n'est pas un excédent
            ls.demander_resolution_ecart(
                self.commande.pk,
                acteur=self.fin1,
                nature=NatureEcart.EXCEDENT_A_RENDRE,
                motif="Excédent invraisemblable ici",
            )
        self.assertEqual(e.exception.code, "nature")
        with self.assertRaises(ls.LivraisonRefusee) as e:  # le déclarant ne résout pas son propre écart
            ls.demander_resolution_ecart(
                self.commande.pk,
                acteur=self.log,
                nature=NatureEcart.A_RECOUVRER,
                motif="Écart à recouvrer auprès du livreur",
            )
        self.assertIn(e.exception.code, ("permission", "separation"))
        res = ls.demander_resolution_ecart(
            self.commande.pk,
            acteur=self.fin1,
            nature=NatureEcart.A_RECOUVRER,
            motif="Manquant à recouvrer, constaté au recomptage",
        )
        self.assertEqual(res.ecart, -500)
        with self.assertRaises(ls.LivraisonRefusee) as e:  # une seule résolution en attente
            ls.demander_resolution_ecart(
                self.commande.pk,
                acteur=self.fin2,
                nature=NatureEcart.MANQUANT_ACCEPTE,
                motif="Deuxième demande en double ici",
            )
        self.assertEqual(e.exception.code, "attente")
        with self.assertRaises(ls.LivraisonRefusee) as e:  # le demandeur ne décide pas
            ls.decider_resolution_ecart(res.pk, acteur=self.fin1, approuver=True)
        self.assertEqual(e.exception.code, "separation")
        ls.decider_resolution_ecart(res.pk, acteur=self.fin2, approuver=True)
        enc.refresh_from_db()
        res.refresh_from_db()
        self.assertEqual(enc.statut, StatutEncaissement.ECART_CLOS)
        self.assertEqual(res.statut, StatutCorrection.APPROUVEE)
        self.assertEqual((enc.montant_declare, enc.montant_recu), (self.commande.total, self.commande.total - 500))
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_paiement, StatutPaiement.EN_ATTENTE)  # jamais marquée payée
        self.assertFalse(self.commande.remboursements.exists())
        self.assertTrue(
            AuditEvent.objects.filter(
                action=AuditEvent.Action.ENCAISSEMENT, details__operation="resolution_approuvee"
            ).exists()
        )
        with self.assertRaises(ls.LivraisonRefusee):  # état terminal : ni rapprochement ni nouvelle résolution
            ls.rapprocher(self.commande.pk, acteur=self.fin2, reference="BORD-1")
        with self.assertRaises(ls.LivraisonRefusee):
            ls.decider_resolution_ecart(res.pk, acteur=self.fin2, approuver=False)

    def test_r48_refus_laisse_l_ecart_ouvert_et_historique_conserve(self):
        enc = self._ecart()
        res = ls.demander_resolution_ecart(
            self.commande.pk,
            acteur=self.fin1,
            nature=NatureEcart.MANQUANT_ACCEPTE,
            motif="Manquant pris en charge par l'entreprise",
        )
        ls.decider_resolution_ecart(res.pk, acteur=self.fin2, approuver=False)
        enc.refresh_from_db()
        self.assertEqual(enc.statut, StatutEncaissement.ECART)
        self.assertEqual(ResolutionEcart.objects.count(), 1)  # jamais supprimée
        again = ls.demander_resolution_ecart(
            self.commande.pk,
            acteur=self.fin1,
            nature=NatureEcart.A_RECOUVRER,
            motif="Nouvelle demande après refus motivée",
        )
        self.assertEqual(again.statut, StatutCorrection.DEMANDEE)

    def test_r48_ecart_modifie_entre_demande_et_decision_refuse(self):
        enc = self._ecart()
        res = ls.demander_resolution_ecart(
            self.commande.pk,
            acteur=self.fin1,
            nature=NatureEcart.A_RECOUVRER,
            motif="Manquant à recouvrer hors plateforme",
        )
        Encaissement.objects.filter(pk=enc.pk).update(montant_recu=enc.montant_recu + 100)
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.decider_resolution_ecart(res.pk, acteur=self.fin2, approuver=True)
        self.assertEqual(e.exception.code, "concurrence")

    def test_r48_desactive_sans_simulation(self):
        enc = self._ecart()
        with override_settings(NEVARYS_COD_SIMULATION=False):
            with self.assertRaises(ls.LivraisonRefusee) as e:
                ls.demander_resolution_ecart(
                    self.commande.pk,
                    acteur=self.fin1,
                    nature=NatureEcart.A_RECOUVRER,
                    motif="Manquant à recouvrer hors plateforme",
                )
        self.assertEqual(e.exception.code, "desactive")
        enc.refresh_from_db()
        self.assertEqual(enc.statut, StatutEncaissement.ECART)

    def test_r49_commande_retournee_apres_retour_sans_paiement_ni_remboursement(self):
        self.expedier()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.EXPEDIEE)
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="refus", cle="t1")
        ls.organiser_retour(self.commande.pk, acteur=self.log, motif="Refus à la porte")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.EXPEDIEE)  # retour en cours seulement
        avant_maj = self.commande.maj_le
        ls.recevoir_retour(self.commande.pk, acteur=self.log, conforme=True, motif="Scellé intact, contrôlé")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.RETOURNEE)
        self.assertGreater(self.commande.maj_le, avant_maj)  # revue : la date de mise à jour suit le changement d'état
        self.assertEqual(self.commande.statut_paiement, StatutPaiement.EN_ATTENTE)
        self.assertFalse(self.commande.remboursements.exists())
        self.assertEqual(stock(self.variante), (10, 0))
        # plus d'expédition ni de livraison sur cette commande
        nav = client_workshop()
        connecter(nav, self.log)
        nav.post(f"/commandes/{self.commande.reference}/", {"action": "expedier", "exp-transporteur": "LIV-01"})
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.RETOURNEE)

    def test_r49_retour_non_conforme_aussi_retournee_sans_stock(self):
        self.expedier()
        ls.enregistrer_tentative(self.commande.pk, acteur=self.log, resultat="absent", cle="t1")
        ls.organiser_retour(self.commande.pk, acteur=self.log, motif="Trois rappels sans réponse")
        ls.recevoir_retour(self.commande.pk, acteur=self.log, conforme=False, motif="Emballage écrasé")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.RETOURNEE)
        self.assertEqual(stock(self.variante), (8, 0))

    def test_r50_separation_impossible_suspend_sans_contournement_et_le_dit(self):
        # une seule personne Finance : après sa vérification, plus personne ne peut rapprocher
        Livraison  # noqa: B018
        self.expedier()
        self.livrer()
        total = self.commande.total
        ls.declarer(self.commande.pk, acteur=self.log, montant=total, mode="especes", cle="d1")
        self.fin2.is_active = False
        self.fin2.save()
        ls.verifier(self.commande.pk, acteur=self.fin1, montant_recu=total)
        enc = Encaissement.objects.get()
        self.assertEqual(ls.diagnostic_separation(enc), "rapprochement")
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.rapprocher(self.commande.pk, acteur=self.fin1, reference="BORD-1")
        self.assertEqual(e.exception.code, "separation")
        enc.refresh_from_db()
        self.assertEqual(enc.statut, StatutEncaissement.VERIFIE)  # rien n'a bougé
        self.fin2.is_active = True
        self.fin2.save()
        self.assertFalse(ls.diagnostic_separation(Encaissement.objects.get()))

    def test_r48_par_les_ecrans(self):
        enc = self._ecart()
        n1 = client_workshop()
        connecter(n1, self.fin1)
        n1.post(
            "/finance/encaissements/",
            {
                "action": "resoudre",
                "commande": self.commande.reference,
                "nature": "a_recouvrer",
                "motif": "Manquant à recouvrer hors plateforme",
            },
        )
        res = ResolutionEcart.objects.get()
        page = n1.get("/finance/encaissements/")
        self.assertContains(page, "Résolutions d’écart à décider")
        self.assertNotContains(page, 'name="action" value="decider_resolution"')  # le demandeur ne voit pas le bouton
        n2 = client_workshop()
        connecter(n2, self.fin2)
        self.assertContains(n2.get("/finance/encaissements/"), 'name="action" value="decider_resolution"')
        n2.post(
            "/finance/encaissements/", {"action": "decider_resolution", "resolution": res.pk, "decision": "approuver"}
        )
        enc.refresh_from_db()
        self.assertEqual(enc.statut, StatutEncaissement.ECART_CLOS)

    def test_revue_correction_et_resolution_ne_se_croisent_pas(self):
        """Revue : pas de correction pendant une résolution, ni sur un écart clos."""
        enc = self._ecart()
        res = ls.demander_resolution_ecart(
            self.commande.pk, acteur=self.fin1, nature=NatureEcart.A_RECOUVRER, motif="Manquant à recouvrer, recomptage"
        )
        with self.assertRaises(ls.LivraisonRefusee) as e:
            ls.demander_correction(
                self.commande.pk, acteur=self.fin2, apres=enc.montant_recu + 500, motif="Erreur de saisie"
            )
        self.assertEqual(e.exception.code, "attente")
        ls.decider_resolution_ecart(res.pk, acteur=self.fin2, approuver=True)
        enc.refresh_from_db()
        self.assertEqual(enc.statut, StatutEncaissement.ECART_CLOS)
        with self.assertRaises(ls.LivraisonRefusee) as e:  # écart clos : plus de correction
            ls.demander_correction(
                self.commande.pk, acteur=self.fin2, apres=enc.montant_recu + 500, motif="Erreur de saisie"
            )
        self.assertEqual(e.exception.code, "etat")

    def test_revue_diagnostic_separation_sans_requete_par_compte(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        enc = self._ecart()
        ls.diagnostic_separation(enc)
        with CaptureQueriesContext(connection) as c:
            ls.diagnostic_separation(enc)
        self.assertLessEqual(len(c), 6)
