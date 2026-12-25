"""Finalisation LOT 02 : tests ajoutés après les revues indépendantes (agents IA, pas un audit humain).

Chaque test vise un constat précis des revues architecture/concurrence, sécurité, métier et QA.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings

from accounts.roles import CATALOGUE, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from catalog.models import ClasseFiscale, Produit, Variante
from catalog.templatetags.catalogue import fcfa
from catalog.tests.fabriques import zone
from orders import apres_vente as av
from orders import services as cs
from orders.models import Commande, Reservation, StatutLogistique, StatutPaiement, StatutReservation
from promotions.models import Promotion
from reservations import services as rs
from reservations.models import AffectationCommande, AlerteLocale, DemandeReservation, ParametresReservation

from .outils import activer, catalogue, creer
from .test_finalisation import promo, stock


def formulaire(**extra):
    donnees = {
        "quantite": "1",
        "prenom": "Awa",
        "nom": "Fictive",
        "telephone": "6 99 00 01 11",
        "ville": "Douala",
        "quartier": "Akwa",
        "email": "",
        "cle": "cle-formulaire-revue-0000001",
        "prix": "14500",
    }
    donnees.update(extra)
    return donnees


def compte_avec(*codenames, email="perm@nevarys.test"):
    u = creer_compte(email=email)
    get_user_model().objects.filter(pk=u.pk).update(is_staff=True)  # accès WORKSHOP, permissions unitaires seules
    u.user_permissions.add(*Permission.objects.filter(codename__in=codenames))
    return get_user_model().objects.get(pk=u.pk)


class Defauts(TestCase):
    def test_hypotheses_pilotes_par_defaut(self):
        p = ParametresReservation.courant()
        self.assertEqual(
            (p.max_actives_par_numero, p.detention_minutes, p.plafond_absolu_minutes, p.part_non_verifiee_pct),
            (3, 240, 1440, 50),
        )
        self.assertEqual(p.objectif_rappel_minutes, 30)
        self.assertFalse(p.mode_actif)  # parcours désactivé par défaut


class PrixParQuantite(TestCase):
    """Revues métier/sécurité : la signature de l'offre affichée ne valait que pour 1 article (refus en boucle)."""

    def setUp(self):
        catalogue(stock=10, montant=14500)
        activer()

    def test_promotion_proportionnelle_acceptee_pour_toute_quantite(self):
        p = promo(valeur=10)
        reponse = client_beauty().post("/reserver/SERUM-30/", formulaire(quantite="3", promos=f"{p.pk}|1|13050"))
        self.assertEqual(reponse.status_code, 303)  # 3 × 13 050 = 39 150 exactement : montant vu = montant enregistré
        self.assertEqual(DemandeReservation.objects.get().total, 39150)

    def test_seuil_de_remise_presente_le_montant_exact_puis_accepte_sans_boucle(self):
        p = promo(valeur=10, minimum_panier=30000)  # applicable dès 3 articles seulement
        client = client_beauty()
        page = client.get("/reserver/SERUM-30/")
        self.assertContains(page, 'name="promos" value="|1|14500"')  # pour 1 article : pas de remise
        reponse = client.post("/reserver/SERUM-30/", formulaire(quantite="3", promos="|1|14500"))
        self.assertEqual(reponse.status_code, 409)  # montant non proportionnel : jamais enregistré sans l'avoir vu
        self.assertContains(reponse, fcfa(39150), status_code=409)
        self.assertContains(reponse, "Montant pour 3 articles", status_code=409)
        signature = f"{p.pk}|3|39150"
        self.assertContains(reponse, f'name="promos" value="{signature}"', status_code=409)
        self.assertEqual(DemandeReservation.objects.count(), 0)
        reponse = client.post("/reserver/SERUM-30/", formulaire(quantite="3", promos=signature))
        self.assertEqual(reponse.status_code, 303)  # renvoi avec la même quantité : accepté (pas de boucle)
        d = DemandeReservation.objects.get()
        self.assertEqual((d.sous_total, d.remise, d.total), (43500, 4350, 39150))

    def test_signature_illisible_refusee_sans_erreur_serveur(self):
        reponse = client_beauty().post("/reserver/SERUM-30/", formulaire(promos="nimporte|quoi"))
        self.assertEqual(reponse.status_code, 409)
        self.assertEqual(DemandeReservation.objects.count(), 0)

    def test_promotion_limitee_par_client_exclue_du_parcours_sans_identite(self):
        promo(valeur=20, limite_par_client=1)
        d = creer(quantite=1).demande
        self.assertEqual((d.remise, d.total), (0, 14500))  # aucune limite par client applicable : jamais retenue
        d2 = creer(quantite=1, telephone="699000222").demande
        self.assertEqual(d2.remise, 0)
        self.assertEqual(Promotion.objects.get().utilisations.count(), 0)


class ConversionBranches(TestCase):
    """Revue QA : branches de la conversion non couvertes."""

    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=10)
        activer()
        self.agent = creer_compte(email="log@nevarys.test", role=LOGISTIQUE)
        self.d = creer(quantite=2).demande
        rs.confirmer(self.d.pk, acteur=self.agent)

    def convertir(self, **kw):
        options = {"acteur": self.agent, "zone_id": self.zone.pk, "accord_client": True}
        options.update(kw)
        return rs.convertir_en_commande(self.d.pk, **options)

    def test_taxes_incluses_calculees_sur_le_montant_net(self):
        ClasseFiscale.objects.create(marche=self.marche, code="tva-test", libelle="TVA test", taux_pb=1925)
        Produit.objects.filter(pk=self.variante.produit_id).update(code_fiscal="tva-test")
        commande, _c = self.convertir()
        attendu = round(29000 * 1925 / 11925)
        self.assertEqual(commande.taxes_incluses, attendu)
        self.assertEqual(commande.lignes.get().taxe_incluse, attendu)

    def test_zone_non_autorisee_pour_le_produit(self):
        autre = zone(self.marche, slug="yaounde-test")
        self.variante.produit.zones_autorisees.add(autre)
        with self.assertRaises(rs.DemandeRefusee) as r:
            self.convertir()
        self.assertEqual(r.exception.code, "zone")
        self.assertEqual(Commande.objects.count(), 0)
        self.assertEqual(stock(self.variante), (10, 2))

    def test_incoherence_de_stock_refusee_et_signalee_dans_workshop(self):
        Variante.objects.filter(pk=self.variante.pk).update(stock_reserve=0)
        nav = client_workshop()
        connecter(nav, self.agent)
        reponse = nav.post(
            f"/reservations/{self.d.pk}/action/",
            {"action": "convertir", "zone": str(self.zone.pk), "accord_client": "1"},
            follow=True,
        )
        self.assertContains(reponse, "Incohérence de stock détectée")
        self.assertEqual(Commande.objects.count(), 0)

    def test_traiter_sans_convertir_ne_voit_ni_conversion_ni_prolongation(self):
        nav = client_workshop()
        # Rôle Catalogue (accès WORKSHOP) + traitement des demandes, sans la permission de conversion.
        u = creer_compte(email="cat-resa@nevarys.test", role=CATALOGUE)
        u.user_permissions.add(*Permission.objects.filter(codename__in=["traiter_demandes"]))
        connecter(nav, get_user_model().objects.get(pk=u.pk))
        page = nav.get(f"/reservations/{self.d.pk}/")
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'value="convertir"')
        self.convertir()
        page = nav.get(f"/reservations/{self.d.pk}/")
        self.assertNotContains(page, 'value="prolonger"')


class ApresConversion(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=10)
        activer()
        self.agent = creer_compte(email="log@nevarys.test", role=LOGISTIQUE)
        self.d = creer(quantite=2).demande
        rs.confirmer(self.d.pk, acteur=self.agent)
        self.commande, _c = rs.convertir_en_commande(
            self.d.pk, acteur=self.agent, zone_id=self.zone.pk, accord_client=True
        )

    def test_annulation_jamais_proposee_au_client(self):
        self.assertEqual(av.peut_annuler(self.commande)[0], False)  # vitrine et API mobile (canCancel)
        self.assertEqual(av.peut_annuler(self.commande, par="equipe"), (True, ""))

    def test_reaffecter_refuse_pour_une_commande_issue_de_reservation(self):
        """Revue architecture : « réaffecter » passait la commande PAYÉE sans paiement et gonflait le stock réservé."""
        with self.assertRaises(cs.CommandeRefusee) as r:
            cs.reaffecter_stock(self.commande, self.agent)
        self.assertEqual(r.exception.code, "canal")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_paiement, StatutPaiement.EN_ATTENTE)
        self.assertEqual(stock(self.variante), (10, 2))
        self.assertEqual(rs.verifier_invariants(), [])

    def test_actions_de_paiement_refusees_dans_workshop(self):
        nav = client_workshop()
        connecter(nav, creer_compte(email="dir@nevarys.test", role="Direction"))
        for action in ("verifier", "reaffecter", "cloturer"):
            reponse = nav.post(f"/commandes/{self.commande.reference}/", {"action": action, "motif": "x"}, follow=True)
            self.assertContains(reponse, "aucun paiement en ligne à traiter")
        self.commande.refresh_from_db()
        self.assertEqual((self.commande.statut_paiement, self.commande.annulee_le), (StatutPaiement.EN_ATTENTE, None))
        self.assertEqual(stock(self.variante), (10, 2))

    def test_prolongation_reservee_aux_habilites_et_idempotente(self):
        with self.assertRaises(rs.DemandeRefusee) as r:
            rs.prolonger_affectation(self.d.pk, acteur=compte_avec("traiter_demandes"), motif="Course")
        self.assertEqual(r.exception.code, "permission")
        rs.prolonger_affectation(self.d.pk, acteur=self.agent, motif="Client absent", prolongations_vues=0)
        with self.assertRaises(rs.DemandeRefusee) as r:  # double clic / rejeu réseau
            rs.prolonger_affectation(self.d.pk, acteur=self.agent, motif="Client absent", prolongations_vues=0)
        self.assertEqual(r.exception.code, "rejeu")
        self.assertEqual(AffectationCommande.objects.get().prolongations, 1)

    def test_prolongation_par_le_formulaire_workshop_double_envoi(self):
        nav = client_workshop()
        connecter(nav, self.agent)
        envoi = {"action": "prolonger", "motif": "Client en déplacement", "prolongations_vues": "0"}
        nav.post(f"/reservations/{self.d.pk}/action/", envoi)
        reponse = nav.post(f"/reservations/{self.d.pk}/action/", envoi, follow=True)
        self.assertContains(reponse, "Prolongation déjà enregistrée")
        self.assertEqual(AffectationCommande.objects.get().prolongations, 1)

    def test_nouvelle_alerte_de_reexamen_apres_prolongation(self):
        a = AffectationCommande.objects.get()
        rs.cycle(a.echeance_reexamen + timedelta(minutes=1))
        rs.prolonger_affectation(self.d.pk, acteur=self.agent, motif="Report")
        a.refresh_from_db()
        self.assertIsNone(a.alerte_echeance_le)
        bilan = rs.cycle(a.echeance_reexamen + timedelta(minutes=1))
        self.assertEqual(bilan["resa_reexamens_dus"], 1)
        self.assertEqual(AlerteLocale.objects.filter(type="reexamen").count(), 2)  # une par échéance

    def test_surveillance_ignore_une_echeance_repoussee_entre_lecture_et_ecriture(self):
        """Constat TOCTOU : l'UPDATE conditionnel revérifie l'échéance ; une prolongation concurrente gagne."""
        a = AffectationCommande.objects.get()
        instant = a.echeance_reexamen + timedelta(minutes=1)
        AffectationCommande.objects.filter(pk=a.pk).update(echeance_reexamen=instant + timedelta(hours=24))
        original = AffectationCommande.objects.filter

        def lecture_perimee(*args, **kwargs):  # simule la lecture faite avant la prolongation concurrente
            if kwargs.get("echeance_reexamen__lte") == instant and "pk" not in kwargs:
                return AffectationCommande.objects.all().select_related("commande")
            return original(*args, **kwargs)

        from unittest import mock

        with mock.patch.object(AffectationCommande.objects, "filter", side_effect=lecture_perimee):
            bilan = rs.surveiller_affectations(instant)
        self.assertEqual(bilan["resa_reexamens_dus"], 0)
        a.refresh_from_db()
        self.assertIsNone(a.alerte_echeance_le)  # l'échéance réelle sera bien signalée le moment venu
        self.assertFalse(AlerteLocale.objects.filter(type="reexamen").exists())

    @override_settings(NEVARYS_RESA_EXPEDITION_SANS_PAIEMENT=True)
    def test_expedition_sans_stock_affecte_refusee(self):
        from payments.fournisseurs.base import ErreurDefinitive
        from workshop.commandes import _etape

        Commande.objects.filter(pk=self.commande.pk).update(statut_logistique=StatutLogistique.EN_PREPARATION)
        Reservation.objects.filter(commande=self.commande).update(statut=StatutReservation.LIBEREE)
        Variante.objects.filter(pk=self.variante.pk).update(stock_reserve=0)
        from django.test import RequestFactory

        requete = RequestFactory().post("/")
        requete.user = self.agent
        with self.assertRaises(ErreurDefinitive):
            _etape(self.commande, requete, StatutLogistique.EXPEDIEE, "Expédiée")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut_logistique, StatutLogistique.EN_PREPARATION)  # rollback
        self.assertEqual(stock(self.variante), (10, 0))


class ReaffectationWeb(TestCase):
    """Correctif annexe (préexistant) : la réaffectation ne reprend que les réservations libérées."""

    def test_reservation_encore_active_non_comptee_deux_fois(self):
        marche, z, variante = catalogue(stock=10)
        coord = cs.Coordonnees("Client Test", "+237699000009", "c@example.com", z.slug, "Akwa", "")
        commande = cs.creer_commande(
            marche, [cs.LigneDemandee("SERUM-30", 2)], coord, "mtn", "web", fournisseur="simule"
        )
        self.assertEqual(stock(variante), (10, 2))
        agent = creer_compte(email="dir@nevarys.test", role="Direction")
        # Paiement vérifié mais commande bloquée, réservation restée active (E02-L : réaffecter exige ce paiement).
        commande.tentatives.update(statut="reussie", active=False)
        commande.paye_le, commande.statut_paiement = timezone_now(), StatutPaiement.A_VERIFIER
        commande.save(update_fields=["paye_le", "statut_paiement", "maj_le"])
        cs.reaffecter_stock(commande, agent)
        self.assertEqual(stock(variante), (8, 0))  # avant correctif : (8, 2), stock réservé gonflé
        with self.assertRaises(cs.CommandeRefusee):
            cs.reaffecter_stock(commande, agent)  # déjà payée : rien à reprendre
        self.assertEqual(stock(variante), (8, 0))


class Requetes(TestCase):
    """Pas de requêtes N+1 sur les pages ajoutées : le nombre de requêtes ne croît pas avec le nombre de lignes."""

    def setUp(self):
        catalogue(stock=50)
        activer(max_actives_par_numero=20)
        self.nav = client_workshop()
        self.agent = creer_compte(email="log@nevarys.test", role=LOGISTIQUE)
        connecter(self.nav, self.agent)

    def compter(self, url):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as ctx:
            self.assertEqual(self.nav.get(url).status_code, 200)
        return len(ctx.captured_queries)

    def test_page_alertes_nombre_de_requetes_constant(self):
        for i in range(2):
            rs.alerter("test", f"cle-{i}", f"Alerte {i}")
        AlerteLocale.objects.filter(cle="cle-0").update(acquittee_le=timezone_now(), acquittee_par=self.agent)
        peu = self.compter("/reservations/alertes/")
        for i in range(2, 22):
            rs.alerter("test", f"cle-{i}", f"Alerte {i}")
        AlerteLocale.objects.filter(cle__in=[f"cle-{i}" for i in range(2, 12)]).update(
            acquittee_le=timezone_now(), acquittee_par=self.agent
        )
        self.assertEqual(self.compter("/reservations/alertes/"), peu)

    def test_fiche_convertie_avec_remises_nombre_de_requetes_constant(self):
        promo(valeur=10)
        d = creer(quantite=1).demande
        rs.confirmer(d.pk, acteur=self.agent)
        rs.convertir_en_commande(d.pk, acteur=self.agent, zone_id=self.zone_id(), accord_client=True)
        une = self.compter(f"/reservations/{d.pk}/")
        for i in range(2):  # prolongations = nouveaux événements dans l'historique affiché
            rs.prolonger_affectation(d.pk, acteur=self.agent, motif=f"motif {i}")
        self.assertEqual(self.compter(f"/reservations/{d.pk}/"), une)  # historique allongé : pas de N+1

    def test_file_nombre_de_requetes_constant(self):
        creer(quantite=1)
        peu = self.compter("/reservations/")
        for i in range(15):
            creer(quantite=1, telephone=f"6990010{i:02d}")
        self.assertEqual(self.compter("/reservations/"), peu)

    def zone_id(self):
        from catalog.models import ZoneLivraison

        return ZoneLivraison.objects.get(slug="douala-pilote").pk


def timezone_now():
    from django.utils import timezone

    return timezone.now()
