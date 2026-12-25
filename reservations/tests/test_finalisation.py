"""Finalisation du LOT 02 : conversion (DEC-274), stock après conversion, R-45, prix (DEC-297), alertes (R-37).

Tests fonctionnels sur PostgreSQL. La concurrence réelle (connexions distinctes) est dans test_concurrence_fin.py.
"""

from datetime import UTC, datetime, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from catalog.models import Prix, Variante
from catalog.templatetags.catalogue import fcfa
from catalog.tests.fabriques import zone
from inventory.models import MouvementStock, TypeMouvement
from operations.models import OutboxMessage
from orders import apres_vente as av
from orders import services as cs
from orders.models import Canal, Commande, Reservation, StatutLogistique, StatutPaiement, StatutReservation
from orders.tests.test_composition_d05 import creer_compose
from payments.models import TentativePaiement
from promotions.models import Promotion, StatutPromotion, TypePromotion, TypeRemise, UtilisationPromotion
from reservations import services as rs
from reservations.models import (
    AffectationCommande,
    AlerteLocale,
    DemandeReservation,
    DetentionDemande,
    Etat,
    LimiteProduit,
    RemiseDemande,
    StatutDetention,
)

from .outils import activer, catalogue, creer

TEL = "699000111"
INSTANT_FIXE = datetime(2026, 12, 4, 10, 15, tzinfo=UTC)  # milieu d'heure : clés d'alerte horaires stables


def stock(v):
    v = Variante.objects.get(pk=v.pk)
    return v.stock_physique, v.stock_reserve


def promo(**kw):
    defauts = {
        "nom": "Offre test",
        "slug": f"offre-{Promotion.objects.count() + 1}",
        "type": TypePromotion.AUTOMATIQUE,
        "type_remise": TypeRemise.POURCENTAGE,
        "valeur": 10,
        "statut": StatutPromotion.ACTIVE,
    }
    defauts.update(kw)
    return Promotion.objects.create(**defauts)


def agent(role=LOGISTIQUE, email="log@nevarys.test"):
    return creer_compte(email=email, role=role)


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=10)
        activer()
        self.agent = agent()
        self.res = creer(quantite=2)
        self.d = self.res.demande

    def confirmer(self, demande=None):
        return rs.confirmer((demande or self.d).pk, acteur=self.agent)

    def convertir(self, demande=None, **kw):
        options = {"acteur": self.agent, "zone_id": self.zone.pk, "accord_client": True}
        options.update(kw)
        return rs.convertir_en_commande((demande or self.d).pk, **options)


# --- DEC-274 : conversion ----------------------------------------------------------------------------------------


class Conversion(Base):
    def test_conversion_affecte_le_stock_sans_double_deduction(self):
        self.confirmer()
        avant = stock(self.variante)
        outbox_avant = OutboxMessage.objects.count()
        commande, creee = self.convertir(repere="Face pharmacie")
        self.assertTrue(creee)
        self.assertEqual(stock(self.variante), avant)  # (10, 2) : ni déduction ni libération
        self.assertEqual(
            (commande.canal, commande.email, commande.operateur, commande.client_id), (Canal.RESA, "", "", None)
        )
        self.assertEqual((commande.statut_paiement, commande.statut_logistique), ("en_attente", "a_preparer"))
        self.assertEqual((commande.sous_total, commande.remise, commande.frais_livraison), (29000, 0, 1500))
        self.assertEqual(commande.total, 30500)
        self.assertEqual(commande.repere, "Face pharmacie")
        ligne = commande.lignes.get()
        self.assertEqual((ligne.sku, ligne.quantite, ligne.prix_unitaire, ligne.total), ("SERUM-30", 2, 14500, 29000))
        r = Reservation.objects.get(commande=commande)
        self.assertEqual((r.quantite, r.statut), (2, StatutReservation.ACTIVE))
        self.assertEqual(DetentionDemande.objects.get(demande=self.d).statut, StatutDetention.TRANSFEREE)
        self.d.refresh_from_db()
        self.assertEqual((self.d.etat, self.d.commande_id), (Etat.CONVERTIE, commande.pk))
        self.assertEqual(rs.verifier_invariants(), [])
        self.assertFalse(TentativePaiement.objects.filter(commande=commande).exists())  # aucun paiement lancé
        self.assertEqual(OutboxMessage.objects.count(), outbox_avant)  # aucune notification : pas d'adresse
        types = list(commande.evenements.values_list("type", flat=True))
        self.assertEqual(types, ["commande_creee", "accord_client"])
        self.assertIn(fcfa(30500), commande.evenements.get(type="accord_client").libelle)
        a = AffectationCommande.objects.get(commande=commande)
        self.assertAlmostEqual(
            (a.echeance_reexamen - timezone.now()).total_seconds(), 48 * 3600, delta=60
        )  # hypothèse pilote configurable
        self.assertEqual(a.plafond_le - a.echeance_reexamen, timedelta(hours=48))  # 2 prolongations de 24 h
        # La date de réservation de la commande suit le plafond de l'affectation (jamais celui, proche, de la demande).
        self.assertEqual(commande.reservation_expire_le, a.plafond_le)

    def test_une_seule_commande_par_demande_meme_rejouee(self):
        self.confirmer()
        premiere, _c = self.convertir()
        seconde, creee = self.convertir()
        self.assertFalse(creee)
        self.assertEqual(premiere.pk, seconde.pk)
        self.assertEqual(Commande.objects.count(), 1)
        self.assertEqual(Reservation.objects.count(), 1)
        self.assertEqual(stock(self.variante), (10, 2))

    def test_refus_sans_confirmation_sans_accord_ou_zone_invalide(self):
        with self.assertRaises(rs.DemandeRefusee) as r:
            self.convertir()
        self.assertEqual(r.exception.code, "etat")
        self.confirmer()
        with self.assertRaises(rs.DemandeRefusee) as r:
            self.convertir(accord_client=False)
        self.assertEqual(r.exception.code, "accord")
        non_validee = zone(self.marche, slug="garoua-test", validee=False)
        for zone_id in (None, non_validee.pk, 999999):
            with self.assertRaises(rs.DemandeRefusee) as r:
                self.convertir(zone_id=zone_id)
            self.assertEqual(r.exception.code, "zone")
        self.assertEqual(Commande.objects.count(), 0)
        self.assertEqual(stock(self.variante), (10, 2))

    def test_demande_echue_expiree_et_non_convertie(self):
        self.confirmer()
        DemandeReservation.objects.filter(pk=self.d.pk).update(
            detention_jusqu_a=timezone.now() - timedelta(minutes=1),
            plafond_absolu_le=timezone.now() - timedelta(minutes=1),
        )
        with self.assertRaises(rs.DemandeRefusee) as r:
            self.convertir()
        self.assertEqual(r.exception.code, "expiree")
        self.d.refresh_from_db()
        self.assertEqual(self.d.etat, Etat.EXPIREE)  # l'expiration est validée, pas annulée par le refus
        self.assertEqual(stock(self.variante), (10, 0))
        self.assertEqual(Commande.objects.count(), 0)

    def test_permission_serveur(self):
        self.confirmer()
        catalogue_seul = creer_compte(email="cat@nevarys.test", role=CATALOGUE)
        with self.assertRaises(rs.ConversionNonAutorisee):
            self.convertir(acteur=catalogue_seul)
        # Peut traiter les demandes, mais n'a pas la permission dédiée à la conversion.
        sans_conversion = creer_compte(email="log2@nevarys.test")
        sans_conversion.user_permissions.add(Permission.objects.get(codename="traiter_demandes"))
        sans_conversion = get_user_model().objects.get(pk=sans_conversion.pk)
        self.assertTrue(sans_conversion.has_perm(rs.PERM_TRAITER))
        with self.assertRaises(rs.ConversionNonAutorisee):
            self.convertir(acteur=sans_conversion)
        self.assertEqual(Commande.objects.count(), 0)

    def test_parcours_historiques_exigent_toujours_email_et_operateur(self):
        """DEC-274 ne relâche que le modèle : les formulaires et services historiques gardent leurs exigences."""
        coord = cs.Coordonnees("Client Test", "+237699000000", "", "douala-pilote", "Akwa", "")
        with self.assertRaises(cs.CommandeRefusee):
            cs.creer_commande(
                self.marche, [cs.LigneDemandee("SERUM-30", 1)], coord, "mtn", Canal.WEB, fournisseur="simule"
            )
        coord = cs.Coordonnees("Client Test", "+237699000000", "c@example.com", "douala-pilote", "Akwa", "")
        with self.assertRaises(cs.CommandeRefusee) as r:
            cs.creer_commande(
                self.marche, [cs.LigneDemandee("SERUM-30", 1)], coord, "", Canal.WEB, fournisseur="simule"
            )
        self.assertIn("operateur", r.exception.champs)
        self.assertEqual(Commande.objects.count(), 0)

    def test_workshop_conversion_puis_fiche_commande(self):
        self.confirmer()
        nav = client_workshop()
        connecter(nav, self.agent)
        page = nav.get(f"/reservations/{self.d.pk}/")
        self.assertContains(page, 'value="convertir"')
        self.assertContains(page, "livraison 1500 XAF, total 30500 XAF")
        reponse = nav.post(
            f"/reservations/{self.d.pk}/action/",
            {"action": "convertir", "zone": str(self.zone.pk), "accord_client": "1"},
        )
        commande = Commande.objects.get()
        self.assertEqual((reponse.status_code, reponse["Location"]), (303, f"/commandes/{commande.reference}/"))
        fiche = nav.get(f"/commandes/{commande.reference}/")
        self.assertEqual(fiche.status_code, 200)
        self.assertContains(fiche, commande.reference)
        page = nav.get(f"/reservations/{self.d.pk}/")
        self.assertContains(page, "Commande et stock affecté")
        self.assertContains(page, "0 / 2")
        # Double clic : même commande, aucun doublon.
        nav.post(
            f"/reservations/{self.d.pk}/action/",
            {"action": "convertir", "zone": str(self.zone.pk), "accord_client": "1"},
        )
        self.assertEqual(Commande.objects.count(), 1)

    def test_workshop_sans_permission_ne_voit_pas_le_formulaire(self):
        self.confirmer()
        nav = client_workshop()
        compte = creer_compte(email="dir@nevarys.test", role=DIRECTION)
        connecter(nav, compte)
        self.assertContains(nav.get(f"/reservations/{self.d.pk}/"), 'value="convertir"')  # Direction habilitée
        nav = client_workshop()
        connecter(nav, creer_compte(email="cat@nevarys.test", role=CATALOGUE))
        self.assertEqual(nav.get(f"/reservations/{self.d.pk}/").status_code, 403)


# --- Stock après conversion (DEC-274 §3) ----------------------------------------------------------------------------


class StockApresConversion(Base):
    def setUp(self):
        super().setUp()
        self.confirmer()
        self.commande, _c = self.convertir()
        self.nav = client_workshop()
        connecter(self.nav, self.agent)

    def etape(self, action, **extra):
        return self.nav.post(f"/commandes/{self.commande.reference}/", {"action": action, **extra}, follow=True)

    def test_annulation_equipe_libere_une_seule_fois(self):
        av.annuler(self.commande, par="equipe", motif="Client ne souhaite plus", acteur=self.agent)
        self.assertEqual(stock(self.variante), (10, 0))
        self.assertEqual(Reservation.objects.get().statut, StatutReservation.LIBEREE)
        self.commande.refresh_from_db()
        self.assertIsNotNone(self.commande.annulee_le)
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.AUCUNE)
        self.assertEqual(self.commande.statut_paiement, StatutPaiement.EN_ATTENTE)  # aucun « paiement expiré » inventé
        with self.assertRaises(av.ApresVenteRefuse):
            av.annuler(self.commande, par="equipe", motif="encore", acteur=self.agent)
        self.assertEqual(stock(self.variante), (10, 0))
        self.assertEqual(rs.verifier_invariants(), [])
        self.assertFalse(OutboxMessage.objects.filter(type="annulation").exists())  # aucune adresse : rien en file

    def test_annulation_motif_obligatoire_et_client_refuse(self):
        with self.assertRaises(av.ApresVenteRefuse):
            av.annuler(self.commande, par="equipe", motif="", acteur=self.agent)
        with self.assertRaises(av.ApresVenteRefuse):
            av.annuler(self.commande, par="client")
        self.assertEqual(stock(self.variante), (10, 2))

    def test_preparation_refusee_tant_que_paiement_a_la_livraison_non_decide(self):
        reponse = self.etape("preparer")
        self.assertContains(reponse, "paiement non confirmé")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.A_PREPARER)

    @override_settings(NEVARYS_RESA_EXPEDITION_SANS_PAIEMENT=True)
    def test_expedition_simulee_consomme_une_seule_fois(self):
        self.etape("preparer")
        self.etape("expedier", **{"exp-transporteur": "Coursier test", "exp-numero_suivi": ""})
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.EXPEDIEE)
        self.assertEqual(stock(self.variante), (8, 0))  # consommé à l'expédition, réservation soldée
        self.assertEqual(Reservation.objects.get().statut, StatutReservation.CONVERTIE)
        mouvement = MouvementStock.objects.get(variante=self.variante, type=TypeMouvement.VENTE)
        self.assertEqual(mouvement.quantite, -2)
        self.assertEqual(rs.verifier_invariants(), [])
        # Après expédition : ni annulation (retour par procédure distincte), ni livraison sans paiement.
        ok, _raison = av.peut_annuler(self.commande, par="equipe")
        self.assertFalse(ok)
        self.assertContains(self.etape("livrer"), "paiement non confirmé")
        self.assertEqual(stock(self.variante), (8, 0))  # jamais de réintégration automatique

    @override_settings(NEVARYS_RESA_EXPEDITION_SANS_PAIEMENT=True)
    def test_expedition_d_une_commande_annulee_entre_temps_refusee(self):
        from payments.fournisseurs.base import ErreurDefinitive
        from workshop.commandes import _etape

        self.etape("preparer")
        perimee = Commande.objects.get(pk=self.commande.pk)  # vue chargée avant l'annulation concurrente
        av.annuler(self.commande, par="equipe", motif="Annulée au téléphone", acteur=self.agent)
        requete = RequestFactory().post("/")
        requete.user = self.agent
        with self.assertRaises(ErreurDefinitive) as r:  # revérifié sous verrou : jamais expédiée une fois annulée
            _etape(perimee, requete, StatutLogistique.EXPEDIEE, "Expédiée", expediee_le=timezone.now())
        self.assertIn("vient de changer", str(r.exception))
        self.assertContains(self.etape("expedier", **{"exp-transporteur": "Coursier test"}), "paiement non confirmé")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.AUCUNE)
        self.assertEqual(stock(self.variante), (10, 0))
        self.assertFalse(MouvementStock.objects.filter(type=TypeMouvement.VENTE).exists())

    def test_prolongation_motivee_et_plafonnee_sans_annulation_automatique(self):
        with self.assertRaises(rs.DemandeRefusee) as r:
            rs.prolonger_affectation(self.d.pk, acteur=self.agent, motif="")
        self.assertEqual(r.exception.code, "motif")
        a = AffectationCommande.objects.get()
        echeance = a.echeance_reexamen
        rs.prolonger_affectation(self.d.pk, acteur=self.agent, motif="Client en déplacement")
        rs.prolonger_affectation(self.d.pk, acteur=self.agent, motif="Livraison groupée")
        a.refresh_from_db()
        self.assertEqual((a.prolongations, a.echeance_reexamen), (2, a.plafond_le))
        self.assertGreater(a.echeance_reexamen, echeance)
        with self.assertRaises(rs.DemandeRefusee) as r:
            rs.prolonger_affectation(self.d.pk, acteur=self.agent, motif="Encore")
        self.assertEqual(r.exception.code, "plafond")
        # Plafond dépassé : alerte critique, mais la commande n'est jamais annulée automatiquement.
        bilan = rs.cycle(a.plafond_le + timedelta(minutes=1))
        self.assertEqual((bilan["resa_reexamens_dus"], bilan["resa_plafonds_depasses"]), (1, 1))
        self.assertTrue(AlerteLocale.objects.filter(type="plafond_affectation", niveau="critique").exists())
        self.commande.refresh_from_db()
        self.assertIsNone(self.commande.annulee_le)
        self.assertEqual(stock(self.variante), (10, 2))
        bilan = rs.cycle(a.plafond_le + timedelta(minutes=2))  # alerte non répétée
        self.assertEqual((bilan["resa_reexamens_dus"], bilan["resa_plafonds_depasses"]), (0, 0))
        evenements = list(self.commande.evenements.filter(type="prolongation").values_list("libelle", flat=True))
        self.assertEqual(len(evenements), 2)

    def test_reexamen_du_visible_et_compte(self):
        a = AffectationCommande.objects.get()
        rs.cycle(a.echeance_reexamen + timedelta(minutes=1))
        alerte = AlerteLocale.objects.get(type="reexamen")
        self.assertIn(self.commande.reference, alerte.message)
        page = self.nav.get("/reservations/alertes/")
        self.assertContains(page, self.commande.reference)
        self.assertEqual(rs.affectations_a_reexaminer(a.echeance_reexamen + timedelta(minutes=1)).count(), 1)
        av.annuler(self.commande, par="equipe", motif="Réexamen : client injoignable", acteur=self.agent)
        self.assertEqual(rs.affectations_a_reexaminer(a.echeance_reexamen + timedelta(minutes=1)).count(), 0)
        with self.assertRaises(rs.DemandeRefusee):
            rs.prolonger_affectation(self.d.pk, acteur=self.agent, motif="trop tard")


@override_settings(NEVARYS_RESA_EXPEDITION_SANS_PAIEMENT=True)
class CoffretConverti(TestCase):
    """Invariants composants : un coffret converti affecte puis consomme les composants, jamais le coffret."""

    def setUp(self):
        self.marche, self.zone, self.a = catalogue(stock=4, sku="A-1", slug="soin-a")
        _m, _z, self.b = catalogue(stock=6, sku="B-1", slug="soin-b")
        self.coffret = creer_compose("coffret-1", "CF-1", [(self.a, 1, False), (self.b, 2, False)])
        activer(coffrets_reservables=True)
        self.agent = agent()

    def test_coffret_de_bout_en_bout(self):
        d = creer(sku="CF-1").demande
        rs.confirmer(d.pk, acteur=self.agent)
        commande, _c = rs.convertir_en_commande(d.pk, acteur=self.agent, zone_id=self.zone.pk, accord_client=True)
        self.assertEqual(dict(commande.reservations.values_list("variante__sku", "quantite")), {"A-1": 1, "B-1": 2})
        self.assertEqual((stock(self.a), stock(self.b), stock(self.coffret)[1]), ((4, 1), (6, 2), 0))
        nav = client_workshop()
        connecter(nav, self.agent)
        nav.post(f"/commandes/{commande.reference}/", {"action": "preparer"})
        nav.post(f"/commandes/{commande.reference}/", {"action": "expedier", "exp-transporteur": "Coursier"})
        self.assertEqual((stock(self.a), stock(self.b)), ((3, 0), (4, 0)))
        self.assertEqual(rs.verifier_invariants(), [])


# --- R-45 : abus et disponibilité ----------------------------------------------------------------------------------


class PartNonVerifiee(TestCase):
    def setUp(self):
        _m, self.zone, self.variante = catalogue(stock=4)
        activer(part_non_verifiee_pct=50)  # hypothèse pilote, non validée commercialement
        self.agent = agent()

    def test_part_du_stock_detenable_par_des_demandes_non_verifiees(self):
        premiere = creer(quantite=1).demande
        creer(quantite=1, telephone="699000222")
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer(quantite=1, telephone="699000333")  # 2 unités sur 4 déjà retenues sans vérification
        self.assertEqual(r.exception.code, "saturation")
        self.assertEqual(stock(self.variante), (4, 2))
        self.assertTrue(AlerteLocale.objects.filter(type="saturation").exists())  # écrite hors transaction annulée
        rs.confirmer(premiere.pk, acteur=self.agent)  # vérifiée par l'équipe : ne compte plus dans la part
        creer(quantite=1, telephone="699000333")
        self.assertEqual(stock(self.variante), (4, 3))
        self.assertEqual(rs.verifier_invariants(), [])

    def test_saisie_assistee_non_soumise_a_la_part(self):
        creer(quantite=2)
        demande = rs.creer_demande(
            rs.DonneesDemande(
                sku="SERUM-30",
                quantite=2,
                prenom="Ali",
                nom="Test",
                telephone="699000444",
                ville="Douala",
                quartier="Akwa",
            ),
            canal="assistee",
            acteur=self.agent,
        ).demande
        self.assertEqual(demande.canal, "assistee")
        self.assertEqual(stock(self.variante), (4, 4))

    def test_petit_stock_derniere_unite(self):
        Variante.objects.filter(pk=self.variante.pk).update(stock_physique=1)
        creer(quantite=1)  # max(1, 50 % de 1) : la dernière unité reste réservable par une demande
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer(quantite=1, telephone="699000222")
        self.assertEqual(r.exception.code, "stock")  # plus aucune unité : refus de stock, pas de saturation
        self.assertEqual(stock(self.variante), (1, 1))

    def test_part_plafonnee_refus_saturation_distinct_du_stock(self):
        Variante.objects.filter(pk=self.variante.pk).update(stock_physique=3)
        creer(quantite=1)  # 50 % de 3 → plafond 1 unité détenue par des demandes non vérifiées
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer(quantite=1, telephone="699000222")
        self.assertEqual(r.exception.code, "saturation")  # 2 unités restent physiquement disponibles
        self.assertEqual(stock(self.variante), (3, 1))

    def test_limite_par_produit_et_derogation_direction(self):
        LimiteProduit.objects.create(variante=self.variante, quantite_max=1)
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer(quantite=2)
        self.assertIn("quantite", r.exception.champs)
        direction = creer_compte(email="dir@nevarys.test", role=DIRECTION)
        donnees = rs.DonneesDemande(
            sku="SERUM-30", quantite=3, prenom="Ali", nom="Test", telephone=TEL, ville="Douala", quartier="Akwa"
        )
        with self.assertRaises(rs.DemandeRefusee) as r:  # la Logistique ne peut pas déroger
            rs.creer_demande(donnees, canal="assistee", acteur=self.agent, derogation_motif="Client fidèle")
        self.assertEqual(r.exception.code, "derogation")
        with self.assertRaises(rs.DemandeRefusee) as r:  # jamais en ligne
            rs.creer_demande(donnees, canal="en_ligne", acteur=direction, derogation_motif="x")
        self.assertEqual(r.exception.code, "derogation")
        d = rs.creer_demande(
            donnees, canal="assistee", acteur=direction, derogation_motif="Commande d'un salon"
        ).demande
        self.assertEqual(d.lignes.get().quantite, 3)
        self.assertEqual(d.derogation_motif, "Commande d'un salon")
        self.assertTrue(d.evenements.filter(type="derogation").exists())
        trop = rs.DonneesDemande(
            sku="SERUM-30", quantite=5, prenom="Ali", nom="Test", telephone="699000555", ville="Douala", quartier="Akwa"
        )
        with self.assertRaises(rs.DemandeRefusee) as r:  # la dérogation ne crée jamais de stock
            rs.creer_demande(trop, canal="assistee", acteur=direction, derogation_motif="x")
        self.assertEqual(r.exception.code, "stock")

    def test_derogation_leve_le_plafond_par_numero(self):
        activer(part_non_verifiee_pct=100, max_actives_par_numero=1)
        creer(quantite=1)
        with self.assertRaises(rs.DemandeRefusee):
            creer(quantite=1)
        direction = creer_compte(email="dir@nevarys.test", role=DIRECTION)
        donnees = rs.DonneesDemande(
            sku="SERUM-30", quantite=1, prenom="Awa", nom="Fictive", telephone=TEL, ville="Douala", quartier="Akwa"
        )
        rs.creer_demande(donnees, canal="assistee", acteur=direction, derogation_motif="Deux adresses de livraison")
        self.assertEqual(DemandeReservation.objects.count(), 2)

    def test_verification_renforcee_proportionnee(self):
        activer(part_non_verifiee_pct=100, quantite_verification_renforcee=3)
        petite = creer(quantite=1).demande
        grande = creer(quantite=3, telephone="699000222").demande
        self.assertEqual((petite.verification_renforcee, grande.verification_renforcee), (False, True))
        with self.assertRaises(rs.DemandeRefusee) as r:
            rs.confirmer(grande.pk, acteur=self.agent)
        self.assertEqual(r.exception.code, "verification")
        rs.confirmer(grande.pk, acteur=self.agent, verification_attestee=True)
        grande.refresh_from_db()
        self.assertIsNotNone(grande.verification_attestee_le)
        rs.confirmer(petite.pk, acteur=self.agent)  # proportionné : rien de plus pour une unité


class LimitationReseau(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=200)
        activer(demandes_par_heure_reseau=3, max_actives_par_numero=5)
        self.agent = agent()

    def test_reseau_partage_credite_par_les_confirmations(self):
        demandes = [creer(telephone=f"6990001{i:02d}", reseau="198.51.100.9").demande for i in range(3)]
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer(telephone="699000199", reseau="198.51.100.9")
        self.assertEqual(r.exception.code, "limite")
        self.assertTrue(AlerteLocale.objects.filter(type="reseau_limite").exists())
        for d in demandes[:2]:  # clients réels confirmés au téléphone
            rs.confirmer(d.pk, acteur=self.agent)
        hmac_reseau = demandes[0].reseau_hmac
        self.assertNotIn("198.51.100.9", hmac_reseau)  # empreinte, jamais l'adresse
        self.assertEqual(rs.limite_reseau(hmac_reseau, rs.ParametresReservation.courant()), 5)
        creer(telephone="699000198", reseau="198.51.100.9")  # 4e demande acceptée grâce aux confirmations

    @mock.patch("django.utils.timezone.now", return_value=INSTANT_FIXE)  # clés d'alerte horaires : pas de bascule
    def test_attaque_de_saturation_n_empeche_pas_les_autres_reseaux(self, _now):
        refus = 0
        for i in range(10):
            try:
                creer(telephone=f"6990002{i:02d}", reseau="203.0.113.66")
            except rs.DemandeRefusee as r:
                self.assertEqual(r.code, "limite")
                refus += 1
        self.assertEqual(refus, 7)
        creer(telephone="699000300", reseau="192.0.2.10")  # client légitime ailleurs : servi
        self.assertEqual(AlerteLocale.objects.filter(type="reseau_limite").count(), 1)  # dédupliquée
        self.assertEqual(AlerteLocale.objects.get(type="reseau_limite").occurrences, 7)

    @mock.patch("django.utils.timezone.now", return_value=INSTANT_FIXE)
    def test_alerte_d_activite_inhabituelle_sans_blocage(self, _now):
        activer(demandes_par_heure_reseau=50, seuil_alerte_demandes_heure=4)
        for i in range(5):
            creer(telephone=f"6990003{i:02d}", reseau=f"192.0.2.{i + 1}")
        alerte = AlerteLocale.objects.get(type="activite")
        self.assertEqual(alerte.occurrences, 2)  # 4e puis 5e demande
        self.assertEqual(DemandeReservation.objects.count(), 5)  # aucune demande refusée pour autant


# --- DEC-297 : prix et promotions ----------------------------------------------------------------------------------


class Prix_(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=10, montant=14500)
        activer()
        self.agent = agent()

    def test_promotion_publique_figee_dans_la_demande(self):
        p = promo(valeur=10, fin=timezone.now() + timedelta(days=2))
        d = creer(quantite=3).demande
        self.assertEqual((d.sous_total, d.remise, d.total, d.devise), (43500, 4350, 39150, "XAF"))
        self.assertEqual(list(d.remises.values_list("promotion_id", "montant")), [(p.pk, 4350)])

    def test_promotions_non_publiques_codes_et_personnelles_ignorees(self):
        promo(valeur=50, public=False)
        promo(valeur=40, type=TypePromotion.CODE, code="SECRET40")
        promo(valeur=30, reserve_a="vip@example.com")
        promo(valeur=20, niveau_minimum="gold")
        d = creer(quantite=1).demande
        self.assertEqual((d.remise, d.total), (0, 14500))

    def test_pas_de_cumul_non_autorise(self):
        promo(valeur=10)
        meilleure = promo(valeur=15)
        d = creer(quantite=1).demande
        self.assertEqual(list(d.remises.values_list("promotion_id", flat=True)), [meilleure.pk])
        self.assertEqual(d.remise, 2175)

    def test_meme_prix_affiche_et_enregistre_et_changement_refuse(self):
        p = promo(valeur=10, fin=timezone.now() + timedelta(hours=3))
        client = client_beauty()
        page = client.get("/reserver/SERUM-30/")
        self.assertContains(page, "Offre test")
        self.assertContains(page, fcfa(13050))  # 14 500 − 10 %
        self.assertContains(page, f'name="promos" value="{p.pk}|1|13050"')
        formulaire = {
            "quantite": "1",
            "prenom": "Awa",
            "nom": "Fictive",
            "telephone": "6 99 00 01 11",
            "ville": "Douala",
            "quartier": "Akwa",
            "email": "",
            "cle": "cle-formulaire-prix-0000001",
            "prix": "14500",
            "promos": f"{p.pk}|1|13050",
        }
        Promotion.objects.filter(pk=p.pk).update(fin=timezone.now() - timedelta(seconds=1))  # expire entre-temps
        reponse = client.post("/reserver/SERUM-30/", formulaire)
        self.assertEqual(reponse.status_code, 409)  # jamais de hausse silencieuse
        self.assertContains(reponse, "Montant à vérifier", status_code=409)
        self.assertContains(reponse, fcfa(14500), status_code=409)
        self.assertContains(reponse, 'name="promos" value="|1|14500"', status_code=409)  # nouvelle offre affichée
        self.assertEqual(DemandeReservation.objects.count(), 0)
        formulaire["promos"] = "|1|14500"  # renvoi après lecture du nouveau montant : acceptation explicite
        self.assertEqual(client.post("/reserver/SERUM-30/", formulaire).status_code, 303)
        self.assertEqual(DemandeReservation.objects.get().total, 14500)

    def test_limite_d_usage_comptee_pour_les_demandes_actives(self):
        p = promo(valeur=10, limite_globale=1)
        premiere = creer(quantite=1).demande
        seconde = creer(quantite=1, telephone="699000222").demande
        self.assertEqual((premiere.remise, seconde.remise), (1450, 0))
        rs.annuler(premiere.pk, motif="test", acteur=self.agent)  # quota rendu à la fin de la demande
        troisieme = creer(quantite=1, telephone="699000333").demande
        self.assertEqual(troisieme.remise, 1450)
        self.assertEqual(RemiseDemande.objects.filter(promotion=p).count(), 2)

    def test_conversion_preserve_le_prix_convenu_meme_apres_changements(self):
        p = promo(valeur=10)
        d = creer(quantite=3).demande
        rs.confirmer(d.pk, acteur=self.agent, verification_attestee=True)  # 3 unités : vérification renforcée
        Prix.objects.filter(variante=self.variante).update(montant=19900)  # hausse concurrente
        Promotion.objects.filter(pk=p.pk).update(statut=StatutPromotion.SUSPENDUE)  # promotion close
        commande, _c = rs.convertir_en_commande(d.pk, acteur=self.agent, zone_id=self.zone.pk, accord_client=True)
        self.assertEqual((commande.sous_total, commande.remise, commande.frais_livraison), (43500, 4350, 1500))
        self.assertEqual(commande.total, 40650)
        self.assertEqual(commande.lignes.get().prix_unitaire, 14500)
        utilisation = UtilisationPromotion.objects.get(promotion=p)
        self.assertEqual((utilisation.commande_id, utilisation.montant), (commande.pk, 4350))
        from promotions import services as promos

        self.assertEqual(promos.utilisations(p), 1)  # la commande compte, la demande convertie plus (jamais deux)

    def test_le_comptage_groupe_des_listes_egale_le_comptage_unitaire(self):
        """E02-N N02 : la liste WORKSHOP lit les usages en bloc ; mêmes règles que `utilisations`."""
        from promotions import services as promos

        convertie, retenue, sans_usage = promo(valeur=10), promo(valeur=5, cumulable=True), promo(valeur=3)
        Promotion.objects.filter(pk=sans_usage.pk).update(statut=StatutPromotion.SUSPENDUE)
        Promotion.objects.filter(pk=retenue.pk).update(statut=StatutPromotion.SUSPENDUE)
        d = creer(quantite=1).demande
        rs.confirmer(d.pk, acteur=self.agent)
        rs.convertir_en_commande(d.pk, acteur=self.agent, zone_id=self.zone.pk, accord_client=True)
        Promotion.objects.filter(pk=retenue.pk).update(statut=StatutPromotion.ACTIVE)
        Promotion.objects.filter(pk=convertie.pk).update(statut=StatutPromotion.SUSPENDUE)
        creer(quantite=1, telephone="699000555")  # demande active : retient « retenue »
        liste = list(Promotion.objects.all())
        attendu = {p.pk: promos.utilisations(p) for p in liste}
        self.assertEqual(promos.utilisations_par_promotion(liste), attendu)
        self.assertEqual(sorted(attendu.values()), [0, 1, 1])
        Commande.objects.filter(utilisations_promo__promotion=convertie).update(statut_paiement="echoue")
        attendu = {p.pk: promos.utilisations(p) for p in liste}
        self.assertEqual(promos.utilisations_par_promotion(liste), attendu)
        self.assertEqual(sorted(attendu.values()), [0, 0, 1])

    def test_arrondi_entier_et_plafond_de_remise(self):
        promo(valeur=33, plafond=5000)
        d = creer(quantite=1).demande
        self.assertEqual((d.remise, d.total), (4785, 9715))  # 14 500 × 33 % = 4 785 (entier, arrondi inférieur)
        d2 = creer(quantite=2, telephone="699000222").demande
        self.assertEqual((d2.remise, d2.total), (5000, 24000))  # plafond appliqué


# --- R-37 : alertes locales ----------------------------------------------------------------------------------------


class Alertes(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=5)
        activer()
        self.d = creer(quantite=1).demande

    @override_settings(NEVARYS_RESA_ALERTE_RETARD_SECONDES=60)
    def test_retard_d_expiration_alerte_puis_reprise(self):
        from unittest import mock

        DemandeReservation.objects.update(detention_jusqu_a=timezone.now() - timedelta(minutes=10))
        with mock.patch.object(rs, "expirer", return_value={"resa_expirees": 0, "resa_expiration_erreurs": 0}):
            with self.assertLogs("nevarys.reservations", "ERROR"):
                rs.cycle()  # tâche bloquée simulée : rien n'expire, l'alerte est levée
        alerte = AlerteLocale.objects.get(type="expiration_retard")
        self.assertEqual(alerte.niveau, "critique")
        bilan = rs.cycle()  # reprise : la passe suivante rattrape le retard
        self.assertEqual((bilan["resa_expirees"], bilan["resa_retard_s"]), (1, 0))
        self.assertEqual(stock(self.variante), (5, 0))

    def test_erreur_d_expiration_alerte(self):
        from unittest import mock

        DemandeReservation.objects.update(detention_jusqu_a=timezone.now() - timedelta(minutes=1))
        with mock.patch.object(rs, "expirer_une", side_effect=rs.IncoherenceStock("simulée")):
            with self.assertLogs("nevarys.reservations", "ERROR"):
                rs.cycle()
        self.assertTrue(AlerteLocale.objects.filter(type="expiration_erreur", niveau="critique").exists())

    def test_acquittement_trace_et_compteur(self):
        rs.alerter("activite", "activite:test", "Activité test")
        direction = creer_compte(email="dir@nevarys.test", role=DIRECTION)
        nav = client_workshop()
        connecter(nav, direction)
        page = nav.get("/reservations/alertes/")
        self.assertContains(page, "Activité test")
        self.assertIn("no-store", page["Cache-Control"])
        alerte = AlerteLocale.objects.get()
        self.assertEqual(nav.post("/reservations/alertes/", {"alerte": str(alerte.pk)}).status_code, 303)
        alerte.refresh_from_db()
        self.assertEqual(alerte.acquittee_par, direction)
        self.assertEqual(nav.post("/reservations/alertes/", {"alerte": "abc"}).status_code, 303)  # sans erreur 500
