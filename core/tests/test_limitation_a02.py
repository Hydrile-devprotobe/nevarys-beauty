"""E02-A A02 — limitation de débit des quatre routes (devis, box_valider, creer, commande web), politique de panne,
confiance dans les proxys (X-Forwarded-For falsifié, multiple, malformé, absent ; IPv6 /64 ; IPv4 mappée)."""

import json
from unittest.mock import patch

from django.conf import settings
from django.test import RequestFactory, TestCase, override_settings

from core.reseau import adresse_fiable, cle_adresse
from core.tests.test_api_commandes import LIGNES, Base
from customers import services as comptes_services
from orders.models import Commande

# Seuils réduits pour tester les limites exactes ; les valeurs de production restent dans settings.NEVARYS_DEBIT.
PETIT = {nom: dict(reglage, ip=2, jeton=2, contact=2, session=2) for nom, reglage in settings.NEVARYS_DEBIT.items()}


def _xff(valeur):
    return {"HTTP_X_FORWARDED_FOR": valeur}


@override_settings(NEVARYS_PROXY_COUNT=1, NEVARYS_DEBIT=PETIT)
class RouteLimiteTests(Base):
    def _devis(self, ip=None):
        corps = {"lines": LIGNES, "country": "CM", "currency": "XAF", "zoneId": "douala-pilote"}
        extra = _xff(ip) if ip else {}
        return self.api.post("/api/cart/quote", json.dumps(corps), content_type="application/json", **extra)

    def test_devis_refuse_au_dela_du_plafond_ip_avec_retry_after(self):
        self.assertNotEqual(self._devis("198.51.100.7").status_code, 429)
        self.assertNotEqual(self._devis("198.51.100.7").status_code, 429)
        r = self._devis("198.51.100.7")
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.json()["error"], "rate_limited")
        self.assertGreater(int(r["Retry-After"]), 0)
        self.assertNotIn("198.51.100.7", r.content.decode(), "l'adresse ne doit pas être renvoyée")
        self.assertNotIn("maximum", r.content.decode(), "le seuil ne doit pas être révélé")

    def test_devis_autre_adresse_non_bloquee(self):
        for _ in range(2):
            self._devis("198.51.100.8")
        self.assertNotEqual(self._devis("198.51.100.9").status_code, 429)

    def test_xff_falsifie_ne_contourne_pas_la_limite(self):
        # L'entrée fournie par le client (en tête) est ignorée ; seule la dernière, écrite par Caddy, compte.
        for n in (1, 2):
            self._devis(f"9.9.9.{n}, 7.7.7.7")
        self.assertEqual(self._devis("9.9.9.3, 7.7.7.7").status_code, 429)

    def test_box_valider_refuse_au_dela_du_plafond(self):
        url = "/api/boxes/inexistante/validate"
        for _ in range(2):
            self.assertEqual(
                self.api.post(url, "{}", content_type="application/json", **_xff("198.51.100.20")).status_code, 404
            )
        r = self.api.post(url, "{}", content_type="application/json", **_xff("198.51.100.20"))
        self.assertEqual(r.status_code, 429)

    def test_creer_limite_par_jeton_independamment_de_l_adresse(self):
        url = "/api/checkouts"
        for n in range(2):
            r = self.api.post(
                url,
                "pas du json",
                content_type="application/json",
                HTTP_IDEMPOTENCY_KEY=f"cle-jeton-{n}-000",
                HTTP_AUTHORIZATION=f"Bearer {self.jeton}",
                **_xff(f"203.0.113.{n + 1}"),
            )
            self.assertEqual(r.status_code, 422)
        r = self.api.post(
            url,
            "pas du json",
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY="cle-jeton-3-000",
            HTTP_AUTHORIZATION=f"Bearer {self.jeton}",
            **_xff("203.0.113.9"),
        )
        self.assertEqual(r.status_code, 429, "le jeton est limité quelle que soit l'adresse")

    def test_creer_limite_par_courriel_de_contact(self):
        corps = self.corps_commande()
        statuts = []
        for n in range(3):
            r = self.api.post(
                "/api/checkouts",
                json.dumps(corps),
                content_type="application/json",
                HTTP_IDEMPOTENCY_KEY=f"cle-contact-{n}-000",
                **_xff(f"203.0.113.{40 + n}"),
            )
            statuts.append(r.status_code)
        self.assertEqual(statuts[2], 429, statuts)

    def test_creer_sans_adresse_fiable_est_refuse_en_503(self):
        avant = Commande.objects.count()
        r = self.api.post(
            "/api/checkouts",
            json.dumps(self.corps_commande()),
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY="cle-sans-ip-000",
        )
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["error"], "limit_unavailable")
        self.assertIn("Retry-After", r)
        self.assertEqual(Commande.objects.count(), avant, "aucune commande sans compteur fiable")

    def test_devis_sans_adresse_fiable_est_refuse_en_503(self):
        # V03-03 : aucune décision fiable sans adresse : 503 (aucun compartiment partagé).
        self.assertEqual(self._devis().status_code, 503)

    def test_ipv6_meme_prefixe_64_partage_le_compteur(self):
        for n in (1, 2):
            self._devis(f"2001:db8:1:2::{n}")
        self.assertEqual(self._devis("2001:db8:1:2::3").status_code, 429)

    def test_commande_web_compte_seulement_les_envois(self):
        for _ in range(5):
            self.api.get("/commande/")  # affichage : jamais compté
        self.assertEqual(self.api.post("/commande/", **_xff("203.0.113.60")).status_code, 302)
        self.assertEqual(self.api.post("/commande/", **_xff("203.0.113.60")).status_code, 302)
        r = self.api.post("/commande/", **_xff("203.0.113.60"))
        self.assertEqual(r.status_code, 429)
        # COR-11 : page NÉVARYS (gabarit du storefront), en français, panier conservé, sans seuil ni adresse.
        self.assertEqual(r["Content-Type"], "text/html; charset=utf-8")
        self.assertIn("Retry-After", r)
        contenu = r.content.decode()
        self.assertIn("Trop de demandes", contenu)
        self.assertIn("Votre panier est conservé", contenu)
        self.assertNotIn("203.0.113.60", contenu)

    def test_stockage_indisponible_devis_refuse_en_503(self):
        # V03-03 : politique unique fermée : le devis n'est plus admis sans compteur fiable.
        with patch.object(comptes_services, "consommer_lot", side_effect=comptes_services.LimiteIndisponible("devis")):
            r = self._devis("198.51.100.50")
        self.assertEqual(r.status_code, 503)
        self.assertIn("Retry-After", r)

    def test_stockage_indisponible_creer_refuse_en_503(self):
        avant = Commande.objects.count()
        with patch.object(comptes_services, "consommer_lot", side_effect=comptes_services.LimiteIndisponible("creer")):
            r = self.api.post(
                "/api/checkouts",
                json.dumps(self.corps_commande()),
                content_type="application/json",
                HTTP_IDEMPOTENCY_KEY="cle-panne-000",
                **_xff("203.0.113.70"),
            )
        self.assertEqual(r.status_code, 503)
        self.assertEqual(Commande.objects.count(), avant)

    def test_stockage_indisponible_commande_web_refuse_en_503(self):
        with patch.object(
            comptes_services, "consommer_lot", side_effect=comptes_services.LimiteIndisponible("commande")
        ):
            r = self.api.post("/commande/", **_xff("203.0.113.71"))
        self.assertEqual(r.status_code, 503)

    def test_parcours_legitime_de_commande_reste_accepte(self):
        r = self.api.post(
            "/api/checkouts",
            json.dumps(self.corps_commande()),
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY="cle-legitime-0001",
            **_xff("203.0.113.90"),
        )
        self.assertEqual(r.status_code, 201, r.content)


@override_settings(NEVARYS_PROXY_COUNT=1)
class AdresseProxyTests(TestCase):
    fabrique = RequestFactory()

    # Pair par défaut : proxy approuvé (test settings). Un pair non approuvé est testé explicitement ci-dessous.
    def _req(self, xff=None, remote="127.0.0.1"):
        extra = {"REMOTE_ADDR": remote}
        if xff is not None:
            extra["HTTP_X_FORWARDED_FOR"] = xff
        return self.fabrique.get("/", **extra)

    def test_derniere_entree_retenue(self):
        self.assertEqual(adresse_fiable(self._req("1.1.1.1, 2.2.2.2")), "2.2.2.2")

    def test_entree_du_client_ignoree(self):
        self.assertEqual(adresse_fiable(self._req("6.6.6.6, 2.2.2.2")), "2.2.2.2")

    def test_en_tete_absent_donne_none(self):
        self.assertIsNone(adresse_fiable(self._req(None)))

    def test_en_tete_malforme_donne_none(self):
        self.assertIsNone(adresse_fiable(self._req("abc")))
        self.assertIsNone(adresse_fiable(self._req("1.2.3.4, unknown")))

    def test_en_tetes_multiples_concatenes(self):
        self.assertEqual(adresse_fiable(self._req("1.1.1.1 , 3.3.3.3")), "3.3.3.3")

    def test_pair_non_approuve_ignore_le_xff_falsifie(self):
        # COR-02 : un pair qui n'est pas un proxy approuvé est le client lui-même ; son en-tête est ignoré.
        self.assertEqual(adresse_fiable(self._req("1.1.1.1, 2.2.2.2", remote="10.9.9.9")), "10.9.9.9")

    def test_ipv6_en_prefixe_64(self):
        self.assertEqual(cle_adresse(self._req("2001:db8:aa:bb:cc:dd:ee:ff")), "2001:db8:aa:bb::/64")

    def test_ipv4_mappee_ramenee_a_l_ipv4(self):
        self.assertEqual(cle_adresse(self._req("::ffff:192.0.2.5")), "192.0.2.5")

    def test_sans_proxy_attendu_on_retient_remote_addr(self):
        with override_settings(NEVARYS_PROXY_COUNT=0):
            self.assertEqual(adresse_fiable(self._req("9.9.9.9", remote="10.1.2.3")), "10.1.2.3")
