"""LOT 03 — Phase D : centre d'appels (file, prise en charge, tentatives, horaires, fiche) et canal d'alertes B-15."""

from datetime import UTC, datetime, time, timedelta
from unittest import mock

from django.core import mail
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from accounts.roles import CATALOGUE, LOGISTIQUE, VENTES
from accounts.tests.outils import client_workshop, connecter, creer_compte
from operations.models import AuditEvent, OutboxMessage
from operations.outbox import traiter_file
from reservations import canal_alertes
from reservations import centre_appels as ca
from reservations import services as rs
from reservations.models import AlerteLocale, AppelDemande, DemandeReservation, JourFerme, PlageHoraire

from .outils import activer, catalogue, creer
from .test_concurrence import codes, sans_interblocage, simultanement

# Jeudi 3 décembre 2026, 10 h 00 à Douala (UTC+1) = 09 h 00 UTC.
JEUDI_10H = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)


def horaires_semaine():
    for jour in range(0, 6):  # lundi → samedi, 8 h – 18 h ; dimanche fermé
        PlageHoraire.objects.create(jour=jour, ouverture=time(8), fermeture=time(18))


class Horaires(TestCase):
    def setUp(self):
        horaires_semaine()

    def test_ouvert_ferme_dimanche_et_jour_ferme(self):
        self.assertTrue(ca.est_ouvert(JEUDI_10H))
        self.assertFalse(ca.est_ouvert(JEUDI_10H + timedelta(hours=9)))  # 19 h
        dimanche = JEUDI_10H + timedelta(days=3)
        self.assertFalse(ca.est_ouvert(dimanche))
        JourFerme.objects.create(date=timezone.localtime(JEUDI_10H).date(), motif="Jour férié fictif")
        self.assertFalse(ca.est_ouvert(JEUDI_10H))

    def test_prochaine_ouverture_saute_dimanche_et_jour_ferme(self):
        samedi_19h = JEUDI_10H + timedelta(days=2, hours=9)
        lundi = timezone.localtime(ca.prochaine_ouverture(samedi_19h))
        self.assertEqual((lundi.weekday(), lundi.hour), (0, 8))
        JourFerme.objects.create(date=lundi.date())
        mardi = timezone.localtime(ca.prochaine_ouverture(samedi_19h))
        self.assertEqual((mardi.weekday(), mardi.hour), (1, 8))

    def test_minutes_ouvrees_ignorent_la_nuit(self):
        mercredi_17h = JEUDI_10H - timedelta(hours=17)
        self.assertEqual(ca.minutes_ouvrees_ecoulees(mercredi_17h, JEUDI_10H), 60 + 120)

    def test_sans_horaires_aucune_promesse(self):
        PlageHoraire.objects.all().delete()
        self.assertIsNone(ca.prochaine_ouverture(JEUDI_10H))


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=20)
        activer()
        horaires_semaine()
        self.a1 = creer_compte(email="v1@nevarys.test", role=VENTES)
        self.a2 = creer_compte(email="v2@nevarys.test", role=VENTES)


class FileEtPrise(Base):
    def test_ordre_de_priorite(self):
        d1 = creer(telephone="699000201").demande
        d2 = creer(telephone="699000202").demande
        d3 = creer(telephone="699000203").demande
        rs.noter_rappel(d1.pk, acteur=self.a1, joint=False)
        DemandeReservation.objects.filter(pk=d3.pk).update(prochain_rappel_le=timezone.now() - timedelta(minutes=1))
        ordre = [d.pk for d in ca.file_priorisee()]
        self.assertEqual(ordre[0], d3.pk)  # rappel programmé échu
        self.assertLess(ordre.index(d2.pk), ordre.index(d1.pk))  # jamais appelée avant déjà tentée

    def test_prise_exclusive_et_reprise_apres_abandon(self):
        d = creer().demande
        ca.prendre(d.pk, self.a1)
        with self.assertRaises(ca.AppelRefuse) as e:
            ca.prendre(d.pk, self.a2)
        self.assertEqual(e.exception.code, "prise")
        with self.assertRaises(ca.AppelRefuse):
            ca.noter_appel(d.pk, agent=self.a2, resultat="joint")
        DemandeReservation.objects.filter(pk=d.pk).update(prise_le=timezone.now() - timedelta(minutes=16))
        ca.prendre(d.pk, self.a2)  # prise abandonnée : reprise possible
        self.assertEqual(DemandeReservation.objects.get(pk=d.pk).agent, self.a2)

    def test_prendre_suivante_ignore_rappel_futur_et_permission(self):
        d = creer().demande
        DemandeReservation.objects.filter(pk=d.pk).update(prochain_rappel_le=timezone.now() + timedelta(hours=1))
        self.assertIsNone(ca.prendre_suivante(self.a1))
        catalogue_user = creer_compte(email="c@nevarys.test", role=CATALOGUE)
        with self.assertRaises(ca.AppelRefuse):
            ca.prendre_suivante(catalogue_user)


class Tentatives(Base):
    @mock.patch("django.utils.timezone.now", return_value=JEUDI_10H)
    def test_tentative_horodatee_rappel_dans_les_horaires_et_borne(self, _now):
        d = creer().demande  # détention 4 h → 14 h
        ca.prendre(d.pk, self.a1)
        ca.noter_appel(
            d.pk, agent=self.a1, resultat="injoignable", note="Sonnerie sans réponse", rappel_dans_minutes=30
        )
        d.refresh_from_db()
        appel = AppelDemande.objects.get()
        self.assertEqual(d.tentatives_rappel, 1)
        self.assertIsNone(d.agent)  # l'appel clôt la prise en charge
        self.assertEqual(d.prochain_rappel_le, JEUDI_10H + timedelta(minutes=30))
        self.assertFalse(appel.hors_horaires)
        # Un rappel demandé après l'échéance du stock n'est pas promis.
        ca.noter_appel(d.pk, agent=self.a1, resultat="rappel", rappel_dans_minutes=1440)
        d.refresh_from_db()
        self.assertIsNone(d.prochain_rappel_le)
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.CENTRE_APPELS).exists())

    def test_numero_invalide_aucun_rappel_et_etat_controle(self):
        d = creer().demande
        ca.noter_appel(d.pk, agent=self.a1, resultat="invalide", rappel_dans_minutes=30)
        self.assertIsNone(DemandeReservation.objects.get(pk=d.pk).prochain_rappel_le)
        rs.annuler(d.pk, motif="Numéro erroné", acteur=self.a1)
        with self.assertRaises(ca.AppelRefuse) as e:
            ca.noter_appel(d.pk, agent=self.a1, resultat="joint")
        self.assertEqual(e.exception.code, "etat")
        with self.assertRaises(ca.AppelRefuse):
            ca.noter_appel(d.pk, agent=self.a1, resultat="sms_auto")


class FicheClient(Base):
    def test_quatre_derniers_chiffres_refuses_numero_complet_sans_fusion(self):
        creer(telephone="699000301", prenom="Awa")
        creer(telephone="699000301", prenom="Brice")  # même téléphone, autre personne : jamais fusionnées
        self.assertIsNone(ca.fiche_par_numero("0301", self.a1))
        self.assertIsNone(ca.fiche_par_numero("00301", self.a1))
        fiche = ca.fiche_par_numero("6 99 00 03 01", self.a1)
        self.assertEqual(fiche["numero"], "+237699000301")
        self.assertEqual(sorted(d.prenom for d in fiche["demandes"]), ["Awa", "Brice"])
        self.assertEqual(DemandeReservation.objects.count(), 2)

    def test_ecran_fiche_et_droits(self):
        nav = client_workshop()
        connecter(nav, self.a1)
        self.assertContains(nav.get("/centre-appels/fiche/?numero=0301"), "numéro complet")
        catalogue_nav = client_workshop()
        connecter(catalogue_nav, creer_compte(email="c@nevarys.test", role=CATALOGUE))
        self.assertEqual(catalogue_nav.get("/centre-appels/").status_code, 403)
        self.assertEqual(catalogue_nav.get("/centre-appels/fiche/").status_code, 403)


class Ecran(Base):
    def test_prendre_la_suivante_et_noter_par_l_ecran(self):
        d = creer().demande
        nav = client_workshop()
        connecter(nav, self.a1)
        self.assertEqual(nav.get("/centre-appels/").status_code, 200)
        nav.post("/centre-appels/agir/", {"action": "suivante"})
        self.assertContains(nav.get("/centre-appels/"), d.reference)
        nav.post(
            "/centre-appels/agir/",
            {"action": "appel", "demande": str(d.pk), "resultat": "joint", "canal": "whatsapp", "rappel": "0"},
        )
        appel = AppelDemande.objects.get()
        self.assertEqual((appel.resultat, appel.canal), ("joint", "whatsapp"))
        logistique = creer_compte(email="l@nevarys.test", role=LOGISTIQUE)
        nav2 = client_workshop()
        connecter(nav2, logistique)
        self.assertEqual(nav2.get("/centre-appels/").status_code, 200)  # la logistique traite aussi les demandes


class ConcurrencePrise(TransactionTestCase):
    def setUp(self):
        catalogue(stock=20)
        activer()
        horaires_semaine()
        self.agents = [creer_compte(email=f"v{i}@nevarys.test", role=VENTES) for i in range(4)]
        creer(telephone="699000401")
        creer(telephone="699000402")

    def test_quatre_agents_deux_demandes_jamais_la_meme(self):
        sorties = simultanement(*[(lambda a=a: ca.prendre_suivante(a)) for a in self.agents])
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["ok"] * 4)
        prises = [r.pk for r, _e in sorties if r is not None]
        self.assertEqual(len(prises), 2)
        self.assertEqual(len(set(prises)), 2)

    def test_deux_agents_meme_demande_un_seul_gagnant(self):
        d = DemandeReservation.objects.first()
        sorties = simultanement(lambda: ca.prendre(d.pk, self.agents[0]), lambda: ca.prendre(d.pk, self.agents[1]))
        sans_interblocage(sorties)
        self.assertEqual(codes(sorties), ["ok", "prise"])


class CanalAlertes(TestCase):
    def test_desactive_sans_adresse(self):
        rs.alerter("activite", "activite:1", "Activité inhabituelle")
        self.assertEqual(canal_alertes.signaler(), 0)
        self.assertFalse(OutboxMessage.objects.exists())

    @override_settings(NEVARYS_ALERTES_EMAIL="alertes@nevarys.test")
    def test_deduplique_par_palier_sans_pii_et_capture_locale(self):
        rs.alerter("reseau", "reseau:abc", "Réseau 203.0.113.7 au-delà de la limite (+237699000111)")
        self.assertEqual(canal_alertes.signaler(), 1)
        self.assertEqual(canal_alertes.signaler(), 0)  # même palier : rien de nouveau
        AlerteLocale.objects.update(occurrences=12)
        self.assertEqual(canal_alertes.signaler(), 1)  # palier 10 : une aggravation signalée
        AlerteLocale.objects.update(acquittee_le=timezone.now(), occurrences=150)
        self.assertEqual(canal_alertes.signaler(), 0)  # acquittée : plus rien
        traiter_file()
        self.assertEqual(len(mail.outbox), 2)  # backend de test : capture locale, aucun SMTP
        corps = mail.outbox[0].body
        self.assertIn("reseau", corps)
        self.assertNotIn("203.0.113.7", corps)
        self.assertNotIn("699000111", corps)
        self.assertEqual(OutboxMessage.objects.filter(type="alerte_equipe", statut="envoye").count(), 2)

    def test_paliers(self):
        self.assertEqual([canal_alertes.palier(n) for n in (1, 9, 10, 99, 100, 1500)], [1, 1, 10, 10, 100, 1000])


class CorrectionsRevue(Base):
    def test_rappel_futur_en_fin_de_file_affichee(self):
        d1 = creer(telephone="699000501").demande
        d2 = creer(telephone="699000502").demande
        DemandeReservation.objects.filter(pk=d1.pk).update(prochain_rappel_le=timezone.now() + timedelta(hours=1))
        self.assertEqual([d.pk for d in ca.file_priorisee()], [d2.pk, d1.pk])

    def test_rappel_non_programme_signale_a_l_agent(self):
        PlageHoraire.objects.all().delete()  # aucun horaire : aucun rappel ne peut être promis
        d = creer().demande
        nav = client_workshop()
        connecter(nav, self.a1)
        reponse = nav.post(
            "/centre-appels/agir/",
            {"action": "appel", "demande": str(d.pk), "resultat": "injoignable", "canal": "telephone", "rappel": "30"},
            follow=True,
        )
        self.assertContains(reponse, "aucun rappel n’est programmé")


class AppelSurDemandeEchue(Base):
    def test_l_expiration_est_conservee_et_le_stock_libere(self):
        d = creer().demande
        DemandeReservation.objects.filter(pk=d.pk).update(detention_jusqu_a=timezone.now() - timedelta(minutes=1))
        with self.assertRaises(ca.AppelRefuse):
            ca.noter_appel(d.pk, agent=self.a1, resultat="joint")
        d.refresh_from_db()
        self.assertEqual(d.etat, "expiree")
        self.assertFalse(AppelDemande.objects.exists())
        self.assertEqual(rs.verifier_invariants(), [])


class RequetesFile(Base):
    def test_nombre_de_requetes_independant_de_la_taille_de_la_file(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        nav = client_workshop()
        connecter(nav, self.a1)
        nav.get("/centre-appels/")
        for i in range(3):
            creer(telephone=f"69900060{i}")
        with CaptureQueriesContext(connection) as petit:
            nav.get("/centre-appels/")
        for i in range(3, 9):
            creer(telephone=f"69900060{i}")
        with CaptureQueriesContext(connection) as grand:
            nav.get("/centre-appels/")
        self.assertEqual(len(grand), len(petit))
