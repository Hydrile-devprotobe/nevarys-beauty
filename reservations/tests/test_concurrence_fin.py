"""Finalisation LOT 02 : concurrence réelle sur PostgreSQL pour la conversion et le stock affecté.

Une connexion par fil, départ synchronisé (voir test_concurrence.simultanement). Les interblocages éventuels
seraient détectés par PostgreSQL et feraient échouer `sans_interblocage`.
"""

from datetime import timedelta

from django.test import RequestFactory, TransactionTestCase, override_settings
from django.utils import timezone

from accounts.roles import LOGISTIQUE
from accounts.tests.outils import creer_compte
from catalog.models import Variante
from orders import apres_vente as av
from orders import services as cs
from orders.models import Commande, StatutLogistique
from payments import services as paiements
from payments.fournisseurs.base import REUSSI, StatutFournisseur
from reservations import services as rs
from reservations.models import DemandeReservation, Etat

from .outils import activer, catalogue, creer
from .test_concurrence import codes, sans_interblocage, simultanement


def stock(v):
    v = Variante.objects.get(pk=v.pk)
    return v.stock_physique, v.stock_reserve


class ConcurrenceConversion(TransactionTestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=10)
        activer()
        self.agent = creer_compte(email="log@nevarys.test", role=LOGISTIQUE)
        self.d = creer(quantite=2).demande
        rs.confirmer(self.d.pk, acteur=self.agent)

    def convertir(self):
        return rs.convertir_en_commande(self.d.pk, acteur=self.agent, zone_id=self.zone.pk, accord_client=True)

    def test_double_conversion_simultanee_une_seule_commande(self):
        sorties = simultanement(*[self.convertir for _ in range(4)])
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["ok"] * 4)
        self.assertEqual(sorted(r[1] for r, _e in sorties), [False, False, False, True])
        self.assertEqual(len({r[0].pk for r, _e in sorties}), 1)
        self.assertEqual(Commande.objects.count(), 1)
        self.assertEqual(stock(self.variante), (10, 2))
        self.assertEqual(rs.verifier_invariants(), [])

    def test_conversion_contre_annulation_de_la_demande(self):
        sorties = simultanement(
            self.convertir, lambda: rs.annuler(self.d.pk, motif="Client injoignable", acteur=self.agent)
        )
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["etat", "ok"])  # exactement un gagnant
        self.d.refresh_from_db()
        if self.d.etat == Etat.CONVERTIE:
            self.assertEqual(stock(self.variante), (10, 2))
            self.assertEqual(Commande.objects.count(), 1)
        else:
            self.assertEqual(self.d.etat, Etat.ANNULEE)
            self.assertEqual(stock(self.variante), (10, 0))
            self.assertEqual(Commande.objects.count(), 0)
        self.assertEqual(rs.verifier_invariants(), [])

    def test_conversion_contre_expiration(self):
        echeance = timezone.now() - timedelta(seconds=1)
        DemandeReservation.objects.filter(pk=self.d.pk).update(detention_jusqu_a=echeance, plafond_absolu_le=echeance)
        sorties = simultanement(self.convertir, lambda: rs.expirer_une(self.d.pk))
        sans_interblocage(sorties)
        self.d.refresh_from_db()
        self.assertEqual(self.d.etat, Etat.EXPIREE)
        self.assertEqual(Commande.objects.count(), 0)
        self.assertEqual(stock(self.variante), (10, 0))  # libéré une seule fois
        self.assertEqual(rs.verifier_invariants(), [])

    def test_conversion_contre_nouvelles_demandes_et_commande_web_sur_la_meme_variante(self):
        coord = cs.Coordonnees("Client Test", "+237699000009", "c@example.com", "douala-pilote", "Akwa", "")
        sorties = simultanement(
            self.convertir,
            lambda: creer(quantite=2, telephone="699000222"),
            lambda: creer(quantite=2, telephone="699000333"),
            lambda: cs.creer_commande(
                self.marche, [cs.LigneDemandee("SERUM-30", 2)], coord, "mtn", "web", fournisseur="simule"
            ),
        )
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["ok"] * 4)
        self.assertEqual(stock(self.variante), (10, 8))
        self.assertEqual(rs.verifier_invariants(), [])


@override_settings(NEVARYS_RESA_EXPEDITION_SANS_PAIEMENT=True)
class ConcurrenceStockAffecte(TransactionTestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=10)
        activer()
        self.agent = creer_compte(email="log@nevarys.test", role=LOGISTIQUE)
        d = creer(quantite=2).demande
        rs.confirmer(d.pk, acteur=self.agent)
        self.d = d
        self.commande, _c = rs.convertir_en_commande(d.pk, acteur=self.agent, zone_id=self.zone.pk, accord_client=True)
        Commande.objects.filter(pk=self.commande.pk).update(statut_logistique=StatutLogistique.EN_PREPARATION)

    def expedier(self):
        from workshop.commandes import _etape

        requete = RequestFactory().post("/")
        requete.user = self.agent
        perimee = Commande.objects.get(pk=self.commande.pk)
        return _etape(perimee, requete, StatutLogistique.EXPEDIEE, "Expédiée", expediee_le=timezone.now())

    def annuler(self):
        return av.annuler(Commande.objects.get(pk=self.commande.pk), par="equipe", motif="Course", acteur=self.agent)

    def test_annulation_contre_expedition(self):
        """Exactement un gagnant : stock soit consommé une fois (expédiée), soit libéré une fois (annulée)."""
        for _tour in range(3):
            sorties = simultanement(self.expedier, self.annuler)
            sans_interblocage(sorties)
            gagnants = [e is None for _r, e in sorties]
            self.assertEqual(gagnants.count(True), 1)
            c = Commande.objects.get(pk=self.commande.pk)
            if c.annulee_le:
                self.assertEqual((c.statut_logistique, stock(self.variante)), (StatutLogistique.AUCUNE, (10, 0)))
            else:
                self.assertEqual((c.statut_logistique, stock(self.variante)), (StatutLogistique.EXPEDIEE, (8, 0)))
            self.assertEqual(rs.verifier_invariants(), [])
            self._reinitialiser()

    def _reinitialiser(self):
        """Nouveau tour : nouvelle demande convertie, stock remis à 10."""
        Variante.objects.filter(pk=self.variante.pk).update(stock_physique=10)
        d = creer(quantite=2, telephone=f"69900{DemandeReservation.objects.count():04d}").demande
        rs.confirmer(d.pk, acteur=self.agent)
        self.commande, _c = rs.convertir_en_commande(d.pk, acteur=self.agent, zone_id=self.zone.pk, accord_client=True)
        Commande.objects.filter(pk=self.commande.pk).update(statut_logistique=StatutLogistique.EN_PREPARATION)

    def test_prolongation_contre_annulation(self):
        sorties = simultanement(
            lambda: rs.prolonger_affectation(self.d.pk, acteur=self.agent, motif="Course"), self.annuler
        )
        sans_interblocage(sorties)
        # Prolongation puis annulation (deux succès) ou annulation d'abord (prolongation refusée) ; jamais l'inverse.
        self.assertIn(codes(sorties), (["ok", "ok"], ["etat", "ok"]))
        self.assertIsNone(sorties[1][1])  # l'annulation réussit toujours
        self.assertIsNotNone(Commande.objects.get(pk=self.commande.pk).annulee_le)
        self.assertEqual(stock(self.variante), (10, 0))  # annulation toujours appliquée
        self.assertEqual(rs.verifier_invariants(), [])

    def test_paiement_historique_pendant_l_expedition_d_une_commande_resa(self):
        """Paiement Mobile Money d'une commande web et expédition d'une commande issue de réservation, même variante."""
        coord = cs.Coordonnees("Client Test", "+237699000009", "c@example.com", "douala-pilote", "Akwa", "")
        web = cs.creer_commande(
            self.marche, [cs.LigneDemandee("SERUM-30", 1)], coord, "mtn", "web", fournisseur="simule"
        )
        t = paiements.initier(web.tentatives.get())
        succes = StatutFournisseur(REUSSI, t.montant, "XAF", t.reference_fournisseur, t.reference_marchande)
        sorties = simultanement(self.expedier, lambda: paiements.appliquer(t.pk, succes))
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["ok", "ok"])
        self.assertEqual(stock(self.variante), (7, 0))  # 2 expédiées + 1 payée, chacune consommée une fois
        self.assertEqual(rs.verifier_invariants(), [])


class ConcurrencePartNonVerifiee(TransactionTestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=4)
        activer(part_non_verifiee_pct=50)

    def test_demandes_simultanees_ne_depassent_pas_la_part(self):
        sorties = simultanement(*[lambda i=i: creer(quantite=1, telephone=f"6995000{i:02d}") for i in range(6)])
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["ok", "ok"] + ["saturation"] * 4)
        self.assertEqual(stock(self.variante), (4, 2))
        self.assertEqual(rs.verifier_invariants(), [])
