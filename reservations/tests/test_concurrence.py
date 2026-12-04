"""Phase C : concurrence réelle sur PostgreSQL (une connexion par fil, départ synchronisé par barrière).

Ces tests ne simulent pas les verrous : chaque fil ouvre sa propre connexion et ses propres transactions.
Les interblocages éventuels sont détectés par PostgreSQL (deadlock_timeout) et feraient échouer le test.
"""

import threading
import time
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import OperationalError, connection, connections, transaction
from django.test import TransactionTestCase
from django.utils import timezone

from catalog.models import Variante
from orders import services as cs
from orders.models import Commande, StatutPaiement
from payments import services as paiements
from payments.fournisseurs.base import REUSSI, ErreurDefinitive, StatutFournisseur
from payments.models import StatutTentative, TentativePaiement
from reservations import services as rs
from reservations.models import DemandeReservation, Etat, EvenementDemande

from .outils import activer, catalogue, creer


def simultanement(*fonctions, delai=30):
    """Lance chaque fonction dans son fil, départ simultané ; retourne [(résultat, exception)] dans l'ordre."""
    barriere = threading.Barrier(len(fonctions))
    sorties = [None] * len(fonctions)

    def courir(i, f):
        try:
            barriere.wait(timeout=delai)
            sorties[i] = (f(), None)
        except Exception as exc:  # noqa: BLE001 — l'exception est le résultat observé
            sorties[i] = (None, exc)
        finally:
            connections.close_all()

    fils = [threading.Thread(target=courir, args=(i, f)) for i, f in enumerate(fonctions)]
    for f in fils:
        f.start()
    for f in fils:
        f.join(delai)
    assert not any(f.is_alive() for f in fils), "un fil est resté bloqué"
    return sorties


def codes(sorties):
    return sorted(getattr(e, "code", type(e).__name__) if e else "ok" for _r, e in sorties)


def reserve(variante):
    return Variante.objects.get(pk=variante.pk).stock_reserve


def sans_interblocage(sorties):
    for _r, e in sorties:
        if isinstance(e, OperationalError):
            raise AssertionError(f"erreur PostgreSQL inattendue : {e}")


class ConcurrenceDemandes(TransactionTestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=20)
        activer()

    def test_premieres_demandes_simultanees_du_meme_numero(self):
        """Plafond par numéro respecté même quand AUCUNE ligne n'existe encore pour ce numéro."""
        for tour, telephone in enumerate(("699100001", "699100002", "699100003")):
            sorties = simultanement(*[lambda t=telephone: creer(telephone=t) for _ in range(6)])
            sans_interblocage(sorties)
            self.assertEqual(codes(sorties), ["ok"] * 3 + ["plafond"] * 3, f"tour {tour}")
        self.assertEqual(DemandeReservation.objects.count(), 9)
        self.assertEqual(reserve(self.variante), 9)
        self.assertEqual(rs.verifier_invariants(), [])

    def test_derniere_unite(self):
        _m, _z, rare = catalogue(stock=1, sku="RARE-10", slug="rare-test")
        sorties = simultanement(*[lambda i=i: creer(sku="RARE-10", telephone=f"69920000{i}") for i in range(5)])
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["ok"] + ["stock"] * 4)
        self.assertEqual(reserve(rare), 1)
        self.assertEqual(rs.verifier_invariants(), [])

    def test_double_soumission_meme_cle(self):
        cle = "double-soumission-0001"
        sorties = simultanement(*[lambda: creer(quantite=2, cle=cle) for _ in range(4)])
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["ok"] * 4)
        self.assertEqual(len({r.demande.pk for r, _e in sorties}), 1)
        self.assertEqual(sum(1 for r, _e in sorties if r.rejoue), 3)
        self.assertEqual(reserve(self.variante), 2)  # retenu une seule fois

    def test_meme_cle_contenu_different_refuse(self):
        creer(quantite=1, cle="cle-unique-000000001")
        with self.assertRaises(rs.DemandeRefusee) as refus:
            creer(quantite=3, cle="cle-unique-000000001")
        self.assertEqual(refus.exception.code, "idempotence")
        self.assertEqual(reserve(self.variante), 1)

    def test_limiteur_reseau_partage(self):
        activer(demandes_par_heure_reseau=2)
        sorties = simultanement(*[lambda i=i: creer(telephone=f"69930000{i}", reseau="198.51.100.9") for i in range(5)])
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["limite"] * 3 + ["ok"] * 2)

    def _echue(self):
        demande = creer().demande
        DemandeReservation.objects.filter(pk=demande.pk).update(detention_jusqu_a=timezone.now() - timedelta(seconds=1))
        return demande

    def test_expiration_contre_annulation(self):
        for _tour in range(5):
            d = self._echue()
            sorties = simultanement(
                lambda d=d: rs.expirer_une(d.pk),
                lambda d=d: rs.annuler(d.pk, motif="", par_client=True),
            )
            sans_interblocage(sorties)
            d.refresh_from_db()
            self.assertIn(d.etat, (Etat.EXPIREE, Etat.ANNULEE))
            terminaux = EvenementDemande.objects.filter(demande=d, vers_etat__in=(Etat.EXPIREE, Etat.ANNULEE))
            self.assertEqual(terminaux.count(), 1)  # un seul passage à l'état terminal
        self.assertEqual(reserve(self.variante), 0)  # chaque unité rendue exactement une fois
        self.assertEqual(rs.verifier_invariants(), [])

    def test_expiration_contre_confirmation(self):
        equipe = get_user_model().objects.create_user("logistique@example.com", "x" * 16)
        for _tour in range(5):
            d = self._echue()
            sorties = simultanement(lambda d=d: rs.expirer(), lambda d=d: rs.confirmer(d.pk, acteur=equipe))
            sans_interblocage(sorties)
            d.refresh_from_db()
            self.assertEqual(d.etat, Etat.EXPIREE)  # échue : jamais confirmée, quel que soit l'ordre
            self.assertIn(codes(sorties), (["expiree", "ok"], ["ok", "ok"], ["etat", "ok"]))
        self.assertEqual(reserve(self.variante), 0)
        self.assertEqual(rs.verifier_invariants(), [])

    def test_commande_contre_demande_sur_la_derniere_unite(self):
        marche, _z, rare = catalogue(stock=1, sku="RARE-20", slug="rare-cmd")
        coord = cs.Coordonnees("Client Fictif", "+237699400001", "fictif@example.com", "douala-pilote", "Akwa", "")
        sorties = simultanement(
            lambda: cs.creer_commande(
                marche, [cs.LigneDemandee("RARE-20", 1)], coord, "mtn", "web", fournisseur="simule"
            ),
            lambda: creer(sku="RARE-20", telephone="699400002"),
        )
        sans_interblocage(sorties)
        self.assertEqual([e is None for _r, e in sorties].count(True), 1)
        self.assertEqual(reserve(rare), 1)
        self.assertEqual(rs.verifier_invariants(), [])


class OrdreDesVerrousPaiement(TransactionTestCase):
    """R-34 : annulation d'un impayé contre confirmation de paiement sur la même commande."""

    def setUp(self):
        self.marche, _z, self.variante = catalogue(stock=10)

    def _commande(self, i=0):
        coord = cs.Coordonnees("Client Fictif", f"+23769950000{i}", "fictif@example.com", "douala-pilote", "Akwa", "")
        c = cs.creer_commande(self.marche, [cs.LigneDemandee("SERUM-30", 1)], coord, "mtn", "web", fournisseur="simule")
        t = paiements.initier(c.tentatives.get())
        return c, t

    def _succes(self, t):
        return StatutFournisseur(REUSSI, t.montant, "XAF", t.reference_fournisseur, t.reference_marchande)

    def test_l_ordre_inverse_interbloque_reellement(self):
        """Témoin : l'ancien ordre (Commande → Tentative) contre Tentative → Commande produit un interblocage
        détecté par PostgreSQL. Le scénario corrigé ci-dessous est donc un vrai risque, pas une hypothèse."""
        c, t = self._commande()
        etape = threading.Barrier(2)

        def ancien_ordre():
            with transaction.atomic():
                Commande.objects.select_for_update().get(pk=c.pk)
                etape.wait(10)
                TentativePaiement.objects.select_for_update().get(pk=t.pk)

        def ordre_paiement():
            with transaction.atomic():
                TentativePaiement.objects.select_for_update().get(pk=t.pk)
                etape.wait(10)
                Commande.objects.select_for_update().get(pk=c.pk)

        sorties = simultanement(ancien_ordre, ordre_paiement)
        erreurs = [e for _r, e in sorties if e is not None]
        self.assertEqual(len(erreurs), 1)
        self.assertIn("deadlock", str(erreurs[0]))

    def test_annulation_attend_la_tentative_sans_tenir_la_commande(self):
        """Déterministe : un paiement tient la tentative ; l'annulation doit attendre SANS verrouiller la commande,
        puis constater le paiement et refuser d'annuler."""
        c, t = self._commande()
        pid_annulation, bloquee = [], threading.Event()
        resultats = {}

        def annulation():
            try:
                with connection.cursor() as cur:
                    cur.execute("select pg_backend_pid()")
                    pid_annulation.append(cur.fetchone()[0])
                bloquee.set()
                paiements.annuler_impaye(Commande.objects.get(pk=c.pk), "client")
                resultats["annulation"] = "annulee"
            except ErreurDefinitive as exc:
                resultats["annulation"] = str(exc)
            finally:
                connections.close_all()

        fil = None
        try:
            with transaction.atomic():
                TentativePaiement.objects.select_for_update().get(pk=t.pk)  # le paiement tient la tentative
                fil = threading.Thread(target=annulation)
                fil.start()
                bloquee.wait(10)
                attente = self._attendre_verrou(pid_annulation)
                self.assertTrue(attente, "l'annulation aurait dû attendre le verrou de la tentative")
                # Commande libre : un NOWAIT réussit (avec l'ancien ordre, l'annulation la tiendrait déjà).
                Commande.objects.select_for_update(nowait=True).get(pk=c.pk)
                self.assertEqual(paiements.appliquer(t.pk, self._succes(t)), "confirme")
        finally:
            if fil:
                fil.join(30)
        self.assertIn("changer d'état", resultats["annulation"])
        c.refresh_from_db()
        self.assertEqual(c.statut_paiement, StatutPaiement.PAYE)  # le paiement n'est pas écrasé
        self.assertEqual(TentativePaiement.objects.get(pk=t.pk).statut, StatutTentative.REUSSIE)

    def _attendre_verrou(self, pids, delai=10):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            if pids:
                with connections["default"].cursor() as cur:
                    cur.execute("select wait_event_type from pg_stat_activity where pid = %s", [pids[0]])
                    ligne = cur.fetchone()
                if ligne and ligne[0] == "Lock":
                    return True
            time.sleep(0.05)
        return False

    def test_annulation_et_confirmation_simultanees(self):
        """Course libre répétée : jamais d'interblocage, jamais de paiement reçu silencieusement annulé."""
        for i in range(8):
            c, t = self._commande(i)
            sorties = simultanement(
                lambda c=c: paiements.annuler_impaye(Commande.objects.get(pk=c.pk), "client"),
                lambda t=t: paiements.appliquer(t.pk, self._succes(t)),
            )
            sans_interblocage(sorties)
            c.refresh_from_db()
            if c.statut_paiement == StatutPaiement.PAYE:
                self.assertIsInstance(sorties[0][1], ErreurDefinitive)
            else:  # annulée d'abord : le succès tardif est signalé pour remboursement, jamais ignoré
                self.assertEqual(c.statut_paiement, StatutPaiement.A_VERIFIER)
                self.assertTrue(c.anomalie)
        self.assertEqual(rs.verifier_invariants(), [])


class ConcurrenceCoffrets(TransactionTestCase):
    """R-43 : coffret réservé et composant vendu seul en même temps, sur PostgreSQL réel."""

    def test_coffret_contre_composant_seul(self):
        from orders.tests.test_composition_d05 import creer_compose

        marche, _z, a = catalogue(stock=10, sku="A-1", slug="soin-a")
        _m, _z, b = catalogue(stock=2, sku="B-1", slug="soin-b")  # composant rare partagé
        creer_compose("coffret-1", "CF-1", [(a, 1, False), (b, 2, False)])
        activer(coffrets_reservables=True)
        for _tour in range(4):
            coord = cs.Coordonnees("Client Fictif", "+237699600001", "fictif@example.com", "douala-pilote", "Akwa", "")
            sorties = simultanement(
                lambda: creer(sku="CF-1", telephone="699600002"),  # veut 2 B
                lambda: creer(sku="B-1", telephone="699600003"),  # veut 1 B
                lambda c=coord: cs.creer_commande(
                    marche, [cs.LigneDemandee("B-1", 1)], c, "mtn", "web", fournisseur="simule"
                ),  # veut 1 B
            )
            sans_interblocage(sorties)
            self.assertLessEqual(reserve(b), 2)  # jamais de survente du composant partagé
            self.assertEqual(rs.verifier_invariants(), [])
            # Remise à zéro du tour : tout est rendu exactement une fois.
            for d in DemandeReservation.objects.filter(etat__in=(Etat.RECUE,)):
                rs.annuler(d.pk, motif="fin du tour", acteur=None)
            for c in Commande.objects.filter(statut_paiement=StatutPaiement.EN_ATTENTE):
                with transaction.atomic():
                    cs.liberer_reservations(c)
                    Commande.objects.filter(pk=c.pk).update(statut_paiement=StatutPaiement.EXPIRE)
            self.assertEqual((reserve(a), reserve(b)), (0, 0))
