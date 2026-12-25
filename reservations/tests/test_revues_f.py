"""Phase F : non-régression des constats des revues indépendantes (agents, non humaines) du LOT 02."""

import logging
from datetime import timedelta
from unittest import mock

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.roles import DIRECTION
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from catalog.models import Variante
from core.journal import FiltreSansSecret
from operations.outbox import traiter_file
from reservations import securite
from reservations import services as rs
from reservations.models import DemandeReservation, Etat, LimiteAbus, PlageHoraire

from .outils import activer, catalogue, creer
from .test_vues_client import FORMULAIRE


def reserve(variante):
    return Variante.objects.get(pk=variante.pk).stock_reserve


class LimiteurReseau(TestCase):
    """Revue sécurité H / revue exactitude H2 : derrière Caddy, la limite est par client, pas globale."""

    def setUp(self):
        catalogue(stock=10)
        activer(demandes_par_heure_reseau=1)

    @override_settings(NEVARYS_PROXY_COUNT=1, NEVARYS_PROXIES_APPROUVES=["10.0.0.2"])
    def test_limite_par_adresse_client_vue_par_le_proxy(self):
        def envoyer(ip, n):
            donnees = {**FORMULAIRE, "telephone": f"69900{n:04d}", "cle": f"cle-proxy-test-{n:010d}"}
            return client_beauty(REMOTE_ADDR="10.0.0.2", HTTP_X_FORWARDED_FOR=ip).post("/reserver/SERUM-30/", donnees)

        self.assertEqual(envoyer("198.51.100.1", 1).status_code, 303)
        self.assertEqual(envoyer("198.51.100.2", 2).status_code, 303)  # autre client, même proxy : accepté
        self.assertEqual(envoyer("198.51.100.1", 3).status_code, 429)  # même client : limité

    @override_settings(NEVARYS_PROXY_COUNT=1, NEVARYS_PROXIES_APPROUVES=["10.0.0.2"])
    def test_acces_direct_la_limite_ne_suit_pas_l_en_tete(self):
        def envoyer(ip, n):
            donnees = {**FORMULAIRE, "telephone": f"69900{n:04d}", "cle": f"cle-direct-test-{n:010d}"}
            return client_beauty(REMOTE_ADDR="203.0.113.9", HTTP_X_FORWARDED_FOR=ip).post(
                "/reserver/SERUM-30/", donnees
            )

        self.assertEqual(envoyer("198.51.100.1", 1).status_code, 303)
        self.assertEqual(envoyer("198.51.100.2", 2).status_code, 429)  # en-tête ignoré : même client

    def test_ipv6_regroupee_par_64(self):
        self.assertEqual(securite.reseau_de("2001:db8:1:2::5"), securite.reseau_de("2001:db8:1:2:ffff::9"))
        self.assertNotEqual(securite.reseau_de("2001:db8:1:2::5"), securite.reseau_de("2001:db8:1:3::5"))
        self.assertEqual(securite.reseau_de("::ffff:192.0.2.7"), "192.0.2.7")
        self.assertEqual(securite.reseau_de("pas-une-ip"), "")


class RejeuEtSession(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=2)
        activer()
        self.client = client_beauty()

    def test_rejeu_de_la_derniere_unite_n_est_pas_un_404(self):
        """Revue exactitude H1 : la première requête a pris tout le stock, le renvoi reste un rejeu (303)."""
        self.assertEqual(self.client.post("/reserver/SERUM-30/", FORMULAIRE).status_code, 303)
        self.assertEqual(reserve(self.variante), 2)
        self.assertEqual(self.client.post("/reserver/SERUM-30/", FORMULAIRE).status_code, 303)
        self.assertEqual(DemandeReservation.objects.count(), 1)
        autre = {**FORMULAIRE, "telephone": "699000222", "cle": "cle-formulaire-000000009"}
        page = client_beauty().post("/reserver/SERUM-30/", autre)
        self.assertEqual(page.status_code, 409)  # stock épuisé : refus explicite, pas 404
        self.assertEqual(reserve(self.variante), 2)

    def test_rejeu_d_une_demande_terminee_ne_casse_pas_le_suivi(self):
        """Revue exactitude M3."""
        self.client.post("/reserver/SERUM-30/", FORMULAIRE)
        suivi_avant = self.client.session["resa_suivi"]
        rs.annuler(DemandeReservation.objects.get().pk, motif="test", acteur=None)
        page = self.client.post("/reserver/SERUM-30/", FORMULAIRE)
        self.assertEqual(page.status_code, 409)
        self.assertContains(page, "déjà terminée", status_code=409)
        self.assertEqual(self.client.session["resa_suivi"], suivi_avant)
        self.assertEqual(self.client.get("/reservation/suivi/").status_code, 200)

    def test_jeton_jamais_en_clair_dans_la_session_apres_confirmation(self):
        """Revue sécurité 3 et 7 : la session ne garde que la clé du jeton, le lien n'est affiché qu'une fois."""
        self.client.post("/reserver/SERUM-30/", FORMULAIRE)
        jeton = self.client.session["resa_confirmation"]
        self.assertContains(self.client.get("/reservation/confirmee/"), f"/reservation/suivi/{jeton}/")
        self.assertNotIn(jeton, str(dict(self.client.session.items())))
        self.assertIsInstance(self.client.session["resa_suivi"], int)
        second = self.client.get("/reservation/confirmee/")
        self.assertEqual((second.status_code, second["Location"]), (302, "/reservation/suivi/"))
        self.assertNotContains(self.client.get("/reservation/suivi/"), jeton)


class Expiration(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=5)
        activer()
        self.premiere = creer(quantite=1).demande
        self.seconde = creer(quantite=1, telephone="699000222").demande
        DemandeReservation.objects.update(detention_jusqu_a=timezone.now() - timedelta(minutes=5))

    def test_une_demande_en_erreur_ne_bloque_pas_les_autres(self):
        """Revue exactitude M1."""
        vraie = rs.expirer_une

        def capricieuse(pk, maintenant=None):
            if pk == self.premiere.pk:
                raise rs.IncoherenceStock("simulée")
            return vraie(pk, maintenant)

        with mock.patch.object(rs, "expirer_une", side_effect=capricieuse), self.assertLogs("nevarys.reservations"):
            bilan = rs.expirer()
        self.assertEqual(bilan, {"resa_expirees": 1, "resa_expiration_erreurs": 1})
        self.seconde.refresh_from_db()
        self.assertEqual(self.seconde.etat, Etat.EXPIREE)

    def test_annuler_une_demande_echue_l_expire(self):
        """Revue exactitude B3 : état et statistiques justes, refus levé après l'expiration validée."""
        with self.assertRaises(rs.DemandeRefusee) as refus:
            rs.annuler(self.premiere.pk, motif="trop tard", acteur=None)
        self.assertEqual(refus.exception.code, "expiree")
        self.premiere.refresh_from_db()
        self.assertEqual(self.premiere.etat, Etat.EXPIREE)
        self.assertEqual(reserve(self.variante), 1)


class Divers(TestCase):
    def setUp(self):
        catalogue(stock=10)
        activer(telephone_contact="+237600000000")

    def test_jour_affiche_dans_les_horaires(self):
        """Revue exactitude M2."""
        PlageHoraire.objects.create(jour=2, ouverture="09:00", fermeture="17:00")
        client = client_beauty()
        client.post("/reserver/SERUM-30/", FORMULAIRE)
        self.assertContains(client.get("/reservation/confirmee/"), "Mercredi")

    @override_settings(NEVARYS_RESA_EMAIL_EQUIPE="", NEVARYS_RESA_ACCUSES_PAR_JOUR=2)
    def test_quota_d_accuses_par_adresse(self):
        """Revue sécurité 4 : adresse non vérifiée, accusés bornés ; les demandes, elles, sont acceptées."""
        for i in range(3):
            creer(quantite=1, telephone=f"69900{i:04d}", email="cible@example.com")
        traiter_file()
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(DemandeReservation.objects.count(), 3)
        rs.purger_limites(timezone.now() + timedelta(hours=3))  # le quota survit à la purge des compteurs courts
        self.assertTrue(LimiteAbus.objects.filter(portee="email").exists())

    def test_rotation_de_cle_ne_remet_pas_le_plafond_a_zero(self):
        """Revue exactitude B4."""
        from django.conf import settings

        ancienne = settings.NEVARYS_RESA_CLE_HMAC
        for i in range(3):
            creer(quantite=1, cle=f"cle-rotation-test-{i:06d}")
        nouvelle = "nouvelle-cle-de-test-rotation-0123456789abcdef"
        with self.settings(NEVARYS_RESA_CLE_HMAC=nouvelle, NEVARYS_RESA_CLES_ANCIENNES=[ancienne]):
            with self.assertRaises(rs.DemandeRefusee) as refus:
                creer(quantite=1, cle="cle-rotation-test-000099")
        self.assertEqual(refus.exception.code, "plafond")

    def test_ancienne_cle_trop_courte_ignoree(self):
        with self.settings(NEVARYS_RESA_CLES_ANCIENNES=["courte"]):
            self.assertEqual(len(securite.empreintes_acceptees("jeton", "x" * 43)), 1)

    def test_filtre_de_journal_masque_les_jetons(self):
        """Revue sécurité 5 : « Not Found: /reservation/suivi/<jeton>/ » ne fuit plus dans les journaux."""
        enregistrement = logging.LogRecord(
            "django.request",
            logging.WARNING,
            __file__,
            1,
            "Not Found: %s",
            ("/reservation/suivi/" + "a" * 43 + "/",),
            None,
        )
        FiltreSansSecret().filter(enregistrement)
        self.assertEqual(enregistrement.getMessage(), "Not Found: /reservation/suivi/***/")


class WorkshopRobuste(TestCase):
    def test_entrees_invalides_sans_erreur_500(self):
        """Revue sécurité (info) et exactitude B5."""
        catalogue(stock=5)
        nav = client_workshop()
        connecter(nav, creer_compte(email="dir@nevarys.test", role=DIRECTION))
        reponse = nav.post("/reservations/reglages/", {"action": "supprimer_plage", "plage": "abc"})
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(nav.get("/reservations/?page=99999999999999999999").status_code, 200)
