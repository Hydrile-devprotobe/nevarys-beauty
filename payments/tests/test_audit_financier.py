"""Audit financier : restitutions de carte, idempotence, plafonds, accès concurrents, paiements mixtes, remboursements
partiels et intégraux, annulations, promotions, points et parrainage. Tests de non-régression de l'audit n° 3."""

import threading

from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION
from accounts.tests.outils import client_workshop, connecter, creer_compte
from giftcards import services as cartes
from giftcards.models import MouvementCarte
from loyalty import services as points
from loyalty.models import ParametresFidelite, TransactionPoints
from orders import apres_vente as av
from orders import services as cs
from orders.models import Commande
from payments import services as paiements
from payments.tests.outils import catalogue, passer_commande, prestataire_repond
from promotions.models import Promotion, StatutPromotion, UtilisationPromotion

COORD = cs.Coordonnees("Aïcha Test", "+237699000000", "aicha@example.com", "douala-pilote", "Akwa", "")


def commander(marche, code_carte="", code_promo="", email="aicha@example.com", quantite=1):
    return cs.creer_commande(
        marche,
        [cs.LigneDemandee("SERUM-30", quantite)],
        cs.Coordonnees("Aïcha Test", "+237699000000", email, "douala-pilote", "Akwa", ""),
        "mtn",
        "web",
        fournisseur="simule",
        code_carte=code_carte,
        code_promo=code_promo,
    )


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=100, montant=10000)
        self.direction = creer_compte(email="d@example.com", role=DIRECTION)

    def carte(self, montant=25000):
        return cartes.offrir(montant, self.direction, "Test")

    def connecte(self, role, email):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav


class RestitutionCarteTests(Base):
    def test_restitution_manuelle_plafonnee_cumulative_et_tracee(self):
        carte, code = self.carte(5000)
        c = commander(self.marche, code_carte=code)  # 5 000 par carte, 6 500 en Mobile Money
        prestataire_repond(paiements.initier(c.tentatives.get()), "complete")
        self.assertEqual(cartes.restituable(c), 5000)
        cartes.rembourser_sur_carte(c, 2000, self.direction, "Retour partiel")
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 2000)
        self.assertEqual(cartes.restituable(c), 3000)
        with self.assertRaises(cartes.CarteRefusee):
            cartes.rembourser_sur_carte(c, 3001, self.direction, "Trop")
        cartes.rembourser_sur_carte(c, 3000, self.direction, "Solde")
        with self.assertRaises(cartes.CarteRefusee):
            cartes.rembourser_sur_carte(c, 1, self.direction, "Encore")  # plus rien à restituer
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 5000)  # jamais au-delà du montant initial
        self.assertEqual(carte.mouvements.filter(type="restitution").count(), 2)

    def test_motif_obligatoire_montant_valide_et_commande_sans_carte(self):
        _carte, code = self.carte(5000)
        c = commander(self.marche, code_carte=code)
        for montant, motif in ((0, "x"), (-5, "x"), (100, "  ")):
            with self.subTest(montant=montant), self.assertRaises(cartes.CarteRefusee):
                cartes.rembourser_sur_carte(c, montant, self.direction, motif)
        simple, _t = passer_commande(self.marche)
        with self.assertRaises(cartes.CarteRefusee):
            cartes.rembourser_sur_carte(simple, 100, self.direction, "x")

    def test_la_restitution_automatique_ne_double_pas_une_restitution_manuelle(self):
        carte, code = self.carte(5000)
        c = commander(self.marche, code_carte=code)
        prestataire_repond(paiements.initier(c.tentatives.get()), "failed")  # restitution automatique complète
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 5000)
        self.assertEqual(cartes.restituable(c), 0)
        with self.assertRaises(cartes.CarteRefusee):
            cartes.rembourser_sur_carte(c, 1, self.direction, "Double")
        self.assertEqual(cartes.restituer(c), 0)  # rejeu : sans effet

    def test_restitution_automatique_apres_restitution_manuelle_partielle_ne_rend_que_le_reste(self):
        carte, code = self.carte(5000)
        c = commander(self.marche, code_carte=code)
        cartes.rembourser_sur_carte(c, 1500, self.direction, "Geste")
        self.assertEqual(cartes.restituer(c), 3500)
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 5000)
        self.assertEqual(cartes.restituer(c), 0)

    def test_annulation_puis_tentative_de_restitution_manuelle_refusee(self):
        carte, code = self.carte(25000)
        c = commander(self.marche, code_carte=code)  # couverte intégralement, payée sans Mobile Money
        av.annuler(c, par="client", motif="Changement d'avis")
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 25000)
        with self.assertRaises(cartes.CarteRefusee):
            cartes.rembourser_sur_carte(c, 100, self.direction, "Déjà restitué")

    def test_page_workshop_droits_et_double_envoi(self):
        carte, code = self.carte(5000)
        c = commander(self.marche, code_carte=code)
        prestataire_repond(paiements.initier(c.tentatives.get()), "complete")
        direction = self.connecte(DIRECTION, "d2@example.com")
        url = f"/commandes/{c.reference}/"
        self.assertContains(direction.get(url), "Part réglée par carte cadeau")
        corps = {"action": "restituer_carte", "montant_carte": "5000", "motif_carte": "Retour complet"}
        direction.post(url, corps)
        direction.post(url, corps)  # double clic / rejeu
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 5000)
        self.assertEqual(MouvementCarte.objects.filter(commande=c, type="restitution").count(), 1)
        self.assertNotContains(direction.get(url), "Part réglée par carte cadeau")
        cat = self.connecte(CATALOGUE, "c@example.com")
        self.assertEqual(cat.post(url, corps).status_code, 403)


class PaiementsMixtesEtRemboursementsTests(Base):
    def test_total_toujours_egal_aux_composantes_et_aux_paiements_verifies(self):
        carte, code = self.carte(4000)
        c = commander(self.marche, code_carte=code)
        self.assertEqual(c.total, c.sous_total - c.remise - c.carte_cadeau + c.frais_livraison)
        self.assertEqual(c.tentatives.get().montant, c.total)
        prestataire_repond(paiements.initier(c.tentatives.get()), "complete")
        c.refresh_from_db()
        self.assertEqual((c.carte_cadeau, c.total), (4000, 7500))

    def test_remboursement_mobile_money_ne_depasse_jamais_le_montant_reellement_paye(self):
        _carte, code = self.carte(4000)
        c = commander(self.marche, code_carte=code)
        prestataire_repond(paiements.initier(c.tentatives.get()), "complete")
        with self.assertRaises(Exception):  # noqa: B017 — ErreurDefinitive du prestataire
            paiements.rembourser(c, self.direction, c.total + 1, "Trop", mode="manuel", moyen="M", preuve="R")
        paiements.rembourser(c, self.direction, c.total, "Tout", mode="manuel", moyen="M", preuve="R")
        with self.assertRaises(Exception):  # noqa: B017
            paiements.rembourser(c, self.direction, 1, "Encore", mode="manuel", moyen="M", preuve="R")

    def test_remboursement_partiel_puis_integral_retire_les_points_sans_jamais_depasser(self):
        ParametresFidelite.objects.update_or_create(pk=1, defaults={"actif": True})
        from customers.tests.test_comptes import inscrit

        _nav, client = inscrit(email="aicha@example.com")
        c = commander(self.marche, quantite=2)
        prestataire_repond(paiements.initier(c.tentatives.get()), "complete")
        Commande.objects.filter(pk=c.pk).update(livree_le=timezone.now(), statut_logistique="livree")
        c.refresh_from_db()
        points.crediter_livraison(c)
        self.assertEqual(points.solde(client), 200)
        paiements.rembourser(c, self.direction, 5000, "Partiel", mode="manuel", moyen="M", preuve="R1")
        paiements.rembourser(c, self.direction, c.total - 5000, "Reste", mode="manuel", moyen="M", preuve="R2")
        self.assertEqual(points.solde(client), 0)
        self.assertEqual(
            -sum(t.points for t in TransactionPoints.objects.filter(type="retrait")), 200
        )  # ni plus, ni moins

    def test_annulation_libere_la_promotion_et_le_stock(self):
        Promotion.objects.create(
            nom="Code",
            slug="code",
            type="code",
            code="UNSEUL",
            type_remise="pourcentage",
            valeur=10,
            limite_globale=1,
            statut=StatutPromotion.ACTIVE,
        )
        c = commander(self.marche, code_promo="UNSEUL")
        with self.assertRaises(cs.CommandeRefusee):
            commander(self.marche, code_promo="UNSEUL", email="autre@example.com")
        av.annuler(c, par="client", motif="Test")
        self.assertTrue(commander(self.marche, code_promo="UNSEUL", email="autre@example.com").pk)
        self.assertEqual(UtilisationPromotion.objects.count(), 2)

    def test_reservation_de_stock_liberee_a_l_echec_du_paiement_et_pas_deux_fois(self):
        from catalog.models import Variante

        c, t = passer_commande(self.marche, quantite=3)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_reserve, 3)
        prestataire_repond(t, "failed")
        prestataire_repond(t, "failed")  # notification rejouée
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_reserve, 0)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_physique, 100)


@override_settings()
class ConcurrenceTests(TransactionTestCase):
    """Deux acheteurs simultanés ne peuvent pas dépenser deux fois le même solde ni dépasser une limite d'usage."""

    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=100, montant=10000)
        self.direction = creer_compte(email="d@example.com", role=DIRECTION)

    def _course(self, fonctions):
        resultats, barriere = [], threading.Barrier(len(fonctions))

        def lancer(f):
            try:
                barriere.wait(timeout=10)
                resultats.append(("ok", f()))
            except Exception as exc:  # noqa: BLE001
                resultats.append(("refus", type(exc).__name__))
            finally:
                connection.close()

        fils = [threading.Thread(target=lancer, args=(f,)) for f in fonctions]
        [f.start() for f in fils]
        [f.join(30) for f in fils]
        return resultats

    def test_une_carte_ne_peut_pas_etre_depensee_deux_fois(self):
        carte, code = cartes.offrir(11500, self.direction, "Test")
        resultats = self._course(
            [lambda i=i: commander(self.marche, code_carte=code, email=f"a{i}@example.com") for i in range(2)]
        )
        carte.refresh_from_db()
        utilise = sum(-m.montant for m in MouvementCarte.objects.filter(carte=carte, type="utilisation"))
        self.assertEqual(carte.solde + utilise, 11500)  # aucun centime créé ni perdu
        self.assertGreaterEqual(carte.solde, 0)
        self.assertLessEqual(utilise, 11500)
        # Solde épuisé par la première commande : la seconde est refusée proprement (ni découvert ni double dépense).
        self.assertEqual(sorted(r[0] for r in resultats), ["ok", "refus"])

    def test_limite_globale_d_une_promotion_tenue_sous_concurrence(self):
        Promotion.objects.create(
            nom="Un seul",
            slug="un-seul",
            type="code",
            code="SEUL",
            type_remise="pourcentage",
            valeur=10,
            limite_globale=1,
            statut=StatutPromotion.ACTIVE,
        )
        resultats = self._course(
            [lambda i=i: commander(self.marche, code_promo="SEUL", email=f"b{i}@example.com") for i in range(3)]
        )
        self.assertEqual(UtilisationPromotion.objects.count(), 1)
        self.assertEqual(sum(1 for r in resultats if r[0] == "ok"), 1)

    def test_deux_restitutions_manuelles_simultanees_ne_depassent_pas_le_plafond(self):
        carte, code = cartes.offrir(5000, self.direction, "Test")
        c = commander(self.marche, code_carte=code)
        resultats = self._course(
            [lambda: cartes.rembourser_sur_carte(c, 5000, self.direction, "Course") for _i in range(2)]
        )
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 5000)
        self.assertEqual(sum(1 for r in resultats if r[0] == "ok"), 1)
        self.assertEqual(MouvementCarte.objects.filter(commande=c, type="restitution").count(), 1)
