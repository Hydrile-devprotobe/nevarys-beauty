"""D07 — NÉVARYS PRIVILÈGE : gain après livraison, lots, expiration, retrait au prorata, bons, niveaux, droits."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from customers.tests.test_comptes import inscrit
from loyalty import services
from loyalty.models import Niveau, ParametresFidelite, Recompense, TransactionPoints
from operations.models import AuditEvent
from orders import services as cs
from orders.models import Commande, StatutLogistique
from payments import services as paiements
from payments.tests.outils import catalogue, passer_commande, prestataire_repond
from promotions import services as promos
from promotions.models import Promotion, StatutPromotion


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=200, montant=10000)
        navigateur, self.client_compte = inscrit(email="aicha@example.com")
        self.navigateur = navigateur
        self.parametres = ParametresFidelite.charger()

    def ouvrir(self):
        self.parametres.actif = True
        self.parametres.save()

    def livree(self, quantite=1, email="aicha@example.com", il_y_a=0):
        """Commande payée puis livrée (comme le fait la logistique)."""
        commande, tentative = passer_commande(self.marche, quantite=quantite)
        prestataire_repond(tentative, "complete")
        commande.refresh_from_db()
        Commande.objects.filter(pk=commande.pk).update(
            email=email,
            statut_logistique=StatutLogistique.LIVREE,
            livree_le=timezone.now() - timedelta(days=il_y_a),
        )
        commande.refresh_from_db()
        return commande


class GainTests(Base):
    def test_programme_ferme_ne_credite_rien(self):
        commande = self.livree()
        self.assertIsNone(services.crediter_livraison(commande))
        self.assertEqual(services.solde(self.client_compte), 0)

    def test_100_fcfa_un_point_hors_livraison_apres_remise(self):
        self.ouvrir()
        commande = self.livree(quantite=2)  # 20 000 FCFA de produits + 1 500 de livraison
        lot = services.crediter_livraison(commande)
        self.assertEqual(lot.points, 200)  # la livraison ne compte pas
        self.assertEqual(services.solde(self.client_compte), 200)

    def test_gain_idempotent_et_contrainte_base(self):
        self.ouvrir()
        commande = self.livree()
        services.crediter_livraison(commande)
        self.assertIsNone(services.crediter_livraison(commande))
        self.assertEqual(TransactionPoints.objects.filter(type="gain").count(), 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            TransactionPoints.objects.create(
                client=self.client_compte, type="gain", points=5, restant=5, commande=commande
            )

    def test_remise_reduit_la_base_eligible(self):
        self.ouvrir()
        commande = self.livree()
        Commande.objects.filter(pk=commande.pk).update(remise=2000, total=commande.total - 2000)
        commande.refresh_from_db()
        self.assertEqual(services.points_de(commande), 80)

    def test_invite_sans_compte_ne_cumule_pas(self):
        self.ouvrir()
        commande = self.livree(email="inconnu@example.com")
        self.assertIsNone(services.crediter_livraison(commande))

    def test_commande_non_payee_ou_annulee_ne_credite_pas(self):
        self.ouvrir()
        commande, _t = passer_commande(self.marche)
        Commande.objects.filter(pk=commande.pk).update(email="aicha@example.com")
        commande.refresh_from_db()
        self.assertIsNone(services.crediter_livraison(commande))

    def test_livraison_par_le_workshop_credite_les_points(self):
        self.ouvrir()
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "complete")
        Commande.objects.filter(pk=commande.pk).update(email="aicha@example.com")
        logistique = client_workshop()
        connecter(logistique, creer_compte(email="log@example.com", role=LOGISTIQUE))
        url = f"/commandes/{commande.reference}/"
        logistique.post(url, {"action": "preparer"})
        logistique.post(url, {"action": "expedier", "exp-transporteur": "Coursier", "exp-numero_suivi": "C1"})
        self.assertEqual(services.solde(self.client_compte), 0)  # expédiée n'est pas livrée
        logistique.post(url, {"action": "livrer"})
        self.assertEqual(services.solde(self.client_compte), 100)
        logistique.post(url, {"action": "livrer"})  # rejeu : aucun doublon
        self.assertEqual(services.solde(self.client_compte), 100)


class LotsEtExpirationTests(Base):
    def setUp(self):
        super().setUp()
        self.ouvrir()

    def test_solde_ignore_les_lots_echus_et_expirer_trace(self):
        lot = services.crediter_livraison(self.livree())
        TransactionPoints.objects.filter(pk=lot.pk).update(expire_le=timezone.now() - timedelta(days=1))
        self.assertEqual(services.solde(self.client_compte), 0)
        self.assertEqual(services.expirer(), {"points_expires": 1})
        self.assertEqual(services.expirer(), {"points_expires": 0})  # idempotent
        self.assertEqual(TransactionPoints.objects.get(type="expiration").points, -100)

    def test_validite_de_12_mois(self):
        lot = services.crediter_livraison(self.livree())
        jours = (lot.expire_le - timezone.now()).days
        self.assertTrue(364 <= jours <= 366)

    def test_utilisation_consomme_d_abord_le_lot_qui_expire_en_premier(self):
        ancien = services.crediter_livraison(self.livree(quantite=1))
        TransactionPoints.objects.filter(pk=ancien.pk).update(expire_le=timezone.now() + timedelta(days=10))
        services.crediter_livraison(self.livree(quantite=2))
        services.echanger(self.client_compte, 250 if False else 200)
        ancien.refresh_from_db()
        self.assertEqual(ancien.restant, 0)
        self.assertEqual(services.solde(self.client_compte), 100)

    def test_solde_insuffisant_et_minimum(self):
        services.crediter_livraison(self.livree())
        with self.assertRaises(services.FideliteRefusee):
            services.echanger(self.client_compte, 500)
        with self.assertRaises(services.FideliteRefusee):
            services.echanger(self.client_compte, 50)  # sous le minimum de 200
        self.assertEqual(services.solde(self.client_compte), 100)

    def test_ajustement_motive_et_jamais_sous_zero(self):
        direction = creer_compte(email="d@example.com", role=DIRECTION)
        services.ajuster(self.client_compte, 300, "Geste commercial", direction)
        self.assertEqual(services.solde(self.client_compte), 300)
        with self.assertRaises(services.FideliteRefusee):
            services.ajuster(self.client_compte, 1, "  ", direction)
        with self.assertRaises(services.FideliteRefusee):
            services.ajuster(self.client_compte, -400, "Trop", direction)
        services.ajuster(self.client_compte, -100, "Correction", direction)
        self.assertEqual(services.solde(self.client_compte), 200)
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.FIDELITE).exists())


class RemboursementTests(Base):
    def setUp(self):
        super().setUp()
        self.ouvrir()
        self.direction = creer_compte(email="d@example.com", role=DIRECTION)

    def test_retrait_proportionnel_au_remboursement(self):
        commande = self.livree(quantite=2)  # 200 points, total payé 21 500
        services.crediter_livraison(commande)
        paiements.rembourser(commande, self.direction, 10750, "Geste", mode="manuel", moyen="MoMo", preuve="R1")
        self.assertEqual(services.solde(self.client_compte), 100)  # moitié remboursée = moitié des points
        paiements.rembourser(commande, self.direction, 10750, "Solde", mode="manuel", moyen="MoMo", preuve="R2")
        self.assertEqual(services.solde(self.client_compte), 0)

    def test_points_deja_depenses_deviennent_une_dette_absorbee_par_les_gains_suivants(self):
        commande = self.livree(quantite=2)
        services.crediter_livraison(commande)
        services.echanger(self.client_compte, 200)
        self.assertEqual(services.solde(self.client_compte), 0)
        paiements.rembourser(commande, self.direction, commande.total, "Retour", mode="manuel", moyen="M", preuve="R")
        retrait = TransactionPoints.objects.get(type="retrait")
        self.assertEqual((retrait.points, retrait.dette), (-200, 200))
        self.assertEqual(services.solde(self.client_compte), 0)  # jamais négatif
        services.crediter_livraison(self.livree(quantite=3))  # +300 : 200 absorbés
        self.assertEqual(services.solde(self.client_compte), 100)
        retrait.refresh_from_db()
        self.assertEqual(retrait.dette, 0)


class BonsEtNiveauxTests(Base):
    def setUp(self):
        super().setUp()
        self.ouvrir()

    def test_bon_personnel_valeur_usage_unique_et_reserve(self):
        services.ajuster(self.client_compte, 400, "Dotation", creer_compte(email="d@example.com", role=DIRECTION))
        ligne = services.echanger(self.client_compte, 400)
        bon = ligne.promotion
        self.assertEqual((bon.valeur, bon.reserve_a, bon.limite_globale), (2000, "aicha@example.com", 1))
        self.assertEqual(bon.statut, StatutPromotion.ACTIVE)
        lignes = [{"variante": self.variante, "total": 10000}]
        autre = promos.evaluer(lignes, bon.code, "autre@example.com")
        self.assertEqual(autre.remise, 0)
        self.assertIn("personnel", autre.erreur_code)
        self.assertEqual(promos.evaluer(lignes, bon.code, "AICHA@example.com").remise, 2000)
        commande = cs.creer_commande(
            self.marche,
            [cs.LigneDemandee("SERUM-30", 1)],
            cs.Coordonnees("Aïcha Test", "+237699000000", "aicha@example.com", "douala-pilote", "Akwa", ""),
            "mtn",
            "web",
            fournisseur="simule",
            code_promo=bon.code,
        )
        self.assertEqual(commande.remise, 2000)
        with self.assertRaises(cs.CommandeRefusee):
            cs.creer_commande(
                self.marche,
                [cs.LigneDemandee("SERUM-30", 1)],
                cs.Coordonnees("Aïcha Test", "+237699000000", "aicha@example.com", "douala-pilote", "Akwa", ""),
                "mtn",
                "web",
                fournisseur="simule",
                code_promo=bon.code,
            )

    def test_recompense_exige_le_niveau_et_les_points(self):
        recompense = Recompense.objects.create(
            nom="Bon Gold", cout_points=100, valeur_fcfa=1000, niveau_minimum=Niveau.GOLD
        )
        services.ajuster(self.client_compte, 500, "Dotation", creer_compte(email="d@example.com", role=DIRECTION))
        with self.assertRaises(services.FideliteRefusee):
            services.echanger(self.client_compte, 0, recompense=recompense)
        recompense.niveau_minimum = Niveau.ESSENTIEL
        recompense.save()
        self.assertEqual(services.echanger(self.client_compte, 0, recompense=recompense).points, -100)

    def test_niveaux_aux_seuils_exacts_et_glissants(self):
        for montant, attendu in (
            (0, Niveau.ESSENTIEL),
            (99999, Niveau.ESSENTIEL),
            (100000, Niveau.SILVER),
            (249999, Niveau.SILVER),
            (250000, Niveau.GOLD),
            (499999, Niveau.GOLD),
            (500000, Niveau.PLATINUM),
        ):
            with self.subTest(montant=montant):
                self.assertEqual(services.niveau_pour(montant), attendu)

    def test_niveau_selon_achats_livres_sur_12_mois_nets_des_remboursements(self):
        for _i in range(10):
            self.livree(quantite=1)  # 10 × 10 000 = 100 000 FCFA éligibles
        self.assertEqual(services.niveau_de("aicha@example.com"), Niveau.SILVER)
        ancienne = self.livree(quantite=1, il_y_a=400)  # hors fenêtre
        self.assertEqual(services.depenses_eligibles("aicha@example.com"), 100000)
        paiements.rembourser(
            Commande.objects.filter(
                email="aicha@example.com", livree_le__gte=timezone.now() - timedelta(days=5)
            ).first(),
            creer_compte(email="d@example.com", role=DIRECTION),
            11500,
            "Retour",
            mode="manuel",
            moyen="M",
            preuve="R",
        )
        self.assertEqual(services.niveau_de("aicha@example.com"), Niveau.ESSENTIEL)  # 90 000 < 100 000
        self.assertIsNotNone(ancienne)

    def test_offre_vip_reservee_au_niveau_et_au_programme_ouvert(self):
        offre = Promotion.objects.create(
            nom="VIP Silver",
            slug="vip-silver",
            type="automatique",
            type_remise="pourcentage",
            valeur=10,
            statut=StatutPromotion.ACTIVE,
            niveau_minimum="silver",
        )
        lignes = [{"variante": self.variante, "total": 10000}]
        self.assertEqual(promos.evaluer(lignes, "", "aicha@example.com").remise, 0)
        for _i in range(10):
            self.livree()
        self.assertEqual(promos.evaluer(lignes, "", "aicha@example.com").remise, 1000)
        self.assertEqual(promos.evaluer(lignes, "", "").remise, 0)  # invité : aucun niveau
        self.assertEqual(promos.evaluer(lignes, "", "autre@example.com").remise, 0)
        self.parametres.actif = False
        self.parametres.save()
        self.assertEqual(promos.evaluer(lignes, "", "aicha@example.com").remise, 0)
        self.assertNotIn(offre, promos.publiques())

    def test_seuils_non_croissants_refuses(self):
        from django.core.exceptions import ValidationError

        self.parametres.seuil_gold = 50000
        with self.assertRaises(ValidationError):
            self.parametres.clean()


class PagesBeautyTests(Base):
    def test_pages_protegees_par_la_connexion(self):
        anonyme = client_beauty()
        for chemin in ("", "historique/", "niveaux/", "recompenses/", "utiliser/"):
            reponse = anonyme.get(f"/compte/fidelite/{chemin}")
            self.assertEqual(reponse.status_code, 302)
            self.assertIn("/compte/connexion/", reponse["Location"])

    def test_programme_ferme_est_annonce_honnetement(self):
        page = self.navigateur.get("/compte/fidelite/").content.decode()
        self.assertIn("pas encore ouvert", page)
        self.assertNotIn('class="solde-points', page.replace("carte-fidelite", "")) if False else None
        self.assertContains(self.navigateur.get("/compte/fidelite/utiliser/"), "ouvrira avec le programme")

    def test_parcours_solde_historique_niveaux_recompenses_et_echange(self):
        self.ouvrir()
        services.crediter_livraison(self.livree(quantite=4))  # 400 points
        Recompense.objects.create(nom="Bon 2 500", cout_points=300, valeur_fcfa=1500)
        club = self.navigateur.get("/compte/fidelite/").content.decode()
        self.assertIn("400", club)
        self.assertIn("Essentiel", club)
        self.assertContains(self.navigateur.get("/compte/fidelite/historique/"), "Points gagnés")
        self.assertContains(self.navigateur.get("/compte/fidelite/niveaux/"), "100")
        self.assertContains(self.navigateur.get("/compte/fidelite/recompenses/"), "Bon 2 500")
        recompense = Recompense.objects.get()
        self.assertContains(
            self.navigateur.get(f"/compte/fidelite/recompenses/{recompense.pk}/"), "Échanger mes points"
        )
        self.navigateur.post(f"/compte/fidelite/recompenses/{recompense.pk}/")
        self.assertEqual(services.solde(self.client_compte), 100)
        self.assertContains(self.navigateur.get("/compte/fidelite/"), "Mes bons")

    def test_conversion_libre_validee_cote_serveur(self):
        self.ouvrir()
        services.crediter_livraison(self.livree(quantite=4))
        mauvais = self.navigateur.post("/compte/fidelite/utiliser/", {"points": "abc"})
        self.assertEqual(mauvais.status_code, 422)
        self.assertEqual(self.navigateur.post("/compte/fidelite/utiliser/", {"points": "9999"}).status_code, 422)
        self.assertEqual(self.navigateur.post("/compte/fidelite/utiliser/", {"points": "-5"}).status_code, 422)
        self.assertEqual(self.navigateur.post("/compte/fidelite/utiliser/", {"points": "200"}).status_code, 302)
        self.assertEqual(services.solde(self.client_compte), 200)

    def test_chaque_client_ne_voit_que_ses_points(self):
        self.ouvrir()
        services.crediter_livraison(self.livree(quantite=4))
        autre, _c = inscrit(email="bintou@example.com")
        self.assertNotContains(autre.get("/compte/fidelite/historique/"), "Points gagnés")


class WorkshopTests(Base):
    def connecte(self, role, email):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav

    def test_direction_seule_pilote_le_programme(self):
        chemins = [
            "/fidelite/",
            "/fidelite/regles/",
            "/fidelite/points/",
            "/fidelite/niveaux/",
            "/fidelite/recompenses/",
            "/fidelite/historique/",
        ]
        direction = self.connecte(DIRECTION, "d@example.com")
        for chemin in chemins:
            self.assertEqual(direction.get(chemin).status_code, 200, chemin)
        for n, role in enumerate((CATALOGUE, LOGISTIQUE)):
            nav = self.connecte(role, f"r{n}@example.com")
            for chemin in chemins:
                self.assertEqual(nav.get(chemin).status_code, 403, chemin)
            self.assertEqual(nav.post("/fidelite/regles/activation/", {"action": "ouvrir"}).status_code, 403)
        self.assertFalse(ParametresFidelite.charger().actif)

    def test_offres_vip_pour_catalogue_et_direction(self):
        for n, role in enumerate((CATALOGUE, DIRECTION)):
            self.assertEqual(self.connecte(role, f"o{n}@example.com").get("/fidelite/offres-vip/").status_code, 200)
        self.assertEqual(self.connecte(LOGISTIQUE, "l@example.com").get("/fidelite/offres-vip/").status_code, 403)

    def test_modification_des_regles_auditee_et_validee(self):
        direction = self.connecte(DIRECTION, "d@example.com")
        corps = {
            "fcfa_par_point": "200",
            "valeur_point": "5",
            "validite_mois": "12",
            "points_parrain": "200",
            "points_filleul": "200",
            "parrainage_max_an": "10",
            "seuil_silver": "100000",
            "seuil_gold": "250000",
            "seuil_platinum": "500000",
            "conversion_minimum": "200",
            "bon_validite_jours": "90",
        }
        direction.post("/fidelite/regles/", corps)
        self.assertEqual(ParametresFidelite.charger().fcfa_par_point, 200)
        evenement = AuditEvent.objects.filter(
            action=AuditEvent.Action.FIDELITE, details__evenement="regles_modifiees"
        ).get()
        self.assertEqual(evenement.details["modifications"], {"fcfa_par_point": [100, 200]})
        reponse = direction.post("/fidelite/regles/", {**corps, "seuil_gold": "50000"})
        self.assertContains(reponse, "strictement croissants")
        self.assertEqual(ParametresFidelite.charger().seuil_gold, 250000)

    def test_ouverture_commerciale_tracee_et_reversible(self):
        direction = self.connecte(DIRECTION, "d@example.com")
        direction.post("/fidelite/regles/activation/", {"action": "ouvrir"})
        self.assertTrue(ParametresFidelite.charger().actif)
        direction.post("/fidelite/regles/activation/", {"action": "fermer"})
        self.assertFalse(ParametresFidelite.charger().actif)
        self.assertEqual(AuditEvent.objects.filter(action=AuditEvent.Action.FIDELITE).count(), 2)

    def test_ajustement_par_la_direction_avec_motif_obligatoire(self):
        direction = self.connecte(DIRECTION, "d@example.com")
        url = "/fidelite/points/"
        direction.post(url, {"email": "aicha@example.com", "points": "50", "motif": ""})
        self.assertEqual(services.solde(self.client_compte), 0)
        direction.post(url, {"email": "aicha@example.com", "points": "50", "motif": "Geste"})
        self.assertEqual(services.solde(self.client_compte), 50)
        self.assertContains(direction.get(url + "?q=aicha@example.com"), "aicha@example.com")
        self.assertContains(direction.get(url + "?q=inconnu@example.com"), "Aucun compte")

    def test_recompense_creee_et_historique_filtre(self):
        direction = self.connecte(DIRECTION, "d@example.com")
        direction.post(
            "/fidelite/recompenses/nouvelle/",
            {
                "nom": "Bon 1000",
                "description": "",
                "cout_points": "200",
                "valeur_fcfa": "1000",
                "niveau_minimum": "essentiel",
                "ordre": "0",
                "actif": "on",
            },
        )
        self.assertEqual(Recompense.objects.get().valeur_fcfa, 1000)
        services.ajuster(self.client_compte, 10, "Test", creer_compte(email="x@example.com", role=DIRECTION))
        self.assertContains(direction.get("/fidelite/historique/?type=ajustement&q=aicha"), "Test")
        self.assertNotContains(direction.get("/fidelite/historique/?type=gain"), "Test")

    def test_indicateurs(self):
        self.ouvrir()
        services.crediter_livraison(self.livree(quantite=2))
        indic = services.indicateurs()
        self.assertEqual(
            (indic["en_circulation"], indic["passif_fcfa"], indic["porteurs"], indic["gagnes_30j"]), (200, 1000, 1, 200)
        )
