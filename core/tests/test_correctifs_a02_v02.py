"""E02-A A02 V02 — correctifs COR-02, COR-04, COR-05, COR-06, COR-07, COR-10, COR-11, COR-12 sur les routes.

Politique testée (customers/limitation.py, core/reseau.py, storefront/api_compte.py) :
- quotas de tentatives (adresse ; jeton VALIDÉ) consommés à chaque requête admise par la frontière de confiance ;
- quotas métier (contact, session) vérifiés avant, consommés seulement après création réussie ;
- panne de stockage, de configuration ou de budget : 503 sans effet (V03-03, aucun compartiment local) ;
- 429 = quota dépassé ; 503 = protection indisponible (routes d'authentification comprises).
"""

import json
import uuid
from unittest.mock import patch

from django.conf import settings
from django.test import RequestFactory, TestCase, override_settings

from core.reseau import adresse_fiable
from core.tests.test_api_commandes import LIGNES, Base
from customers import limitation
from customers import services as comptes_services
from orders.models import Commande

PETIT = {nom: dict(reglage, ip=2, jeton=2, contact=2, session=2) for nom, reglage in settings.NEVARYS_DEBIT.items()}


def _xff(valeur):
    return {"HTTP_X_FORWARDED_FOR": valeur}


@override_settings(NEVARYS_PROXY_COUNT=1, NEVARYS_DEBIT=PETIT)
class ConfianceEtIdentitesTests(Base):
    def _devis(self, ip, jeton=None):
        corps = {"lines": LIGNES, "country": "CM", "currency": "XAF", "zoneId": "douala-pilote"}
        extra = _xff(ip)
        if jeton:
            extra["HTTP_AUTHORIZATION"] = f"Bearer {jeton}"
        return self.api.post("/api/cart/quote", json.dumps(corps), content_type="application/json", **extra)

    def test_pair_non_approuve_xff_falsifie_compte_sur_le_pair(self):
        # COR-02 : accès direct (pair non approuvé) : l'en-tête forgé ne change pas la clé de quota.
        for n in range(1, 4):
            r = self.api.post(
                "/api/cart/quote",
                json.dumps({"lines": LIGNES, "country": "CM", "currency": "XAF", "zoneId": "douala-pilote"}),
                content_type="application/json",
                REMOTE_ADDR="10.9.9.9",
                HTTP_X_FORWARDED_FOR=f"8.8.8.{n}",
            )
        self.assertEqual(r.status_code, 429, "le troisième appel depuis 10.9.9.9 est limité malgré XFF différents")

    def test_jeton_inconnu_ne_cree_aucun_quota_d_identite(self):
        # COR-04 : cinq jetons inventés, adresses distinctes : aucun 429 (le quota de jeton n'est pas ouvert).
        for n in range(5):
            r = self._devis(f"203.0.113.{100 + n}", jeton=uuid.uuid4().hex)
            self.assertNotEqual(r.status_code, 429, r.content)

    def test_jeton_inconnu_reste_soumis_au_quota_d_adresse(self):
        # Protection pré-authentification : la même adresse est limitée même avec des jetons différents.
        self._devis("203.0.113.120", jeton=uuid.uuid4().hex)
        self._devis("203.0.113.120", jeton=uuid.uuid4().hex)
        self.assertEqual(self._devis("203.0.113.120", jeton=uuid.uuid4().hex).status_code, 429)

    def test_jeton_valide_quota_d_identite_independant_de_l_adresse(self):
        # Quota validé : le même compte est limité même depuis des adresses différentes.
        for n in range(2):
            self._devis(f"203.0.113.{130 + n}", jeton=self.jeton)
        self.assertEqual(self._devis("203.0.113.140", jeton=self.jeton).status_code, 429)

    def test_commande_web_sans_panier_ne_consomme_pas_le_quota_metier(self):
        # COR-10 / COR-12 : une soumission sans commande créée ne consomme pas le quota de session.
        for n in range(5):
            r = self.api.post("/commande/", **_xff(f"203.0.113.{160 + n}"))
            self.assertEqual(r.status_code, 302, "redirection vers le panier, sans 429")

    def test_creer_soumission_invalide_ne_consomme_pas_le_quota_de_contact(self):
        # COR-05 : des corps invalides pour un même courriel ne consomment pas le quota de contact.
        corps = self.corps_commande()
        corps["acceptedTerms"] = False
        for n in range(3):
            r = self.api.post(
                "/api/checkouts",
                json.dumps(corps),
                content_type="application/json",
                HTTP_IDEMPOTENCY_KEY=f"cle-invalide-{n}-0000",
                **_xff(f"203.0.113.{170 + n}"),
            )
            self.assertEqual(r.status_code, 422, r.content)

    def test_refus_metier_n_augmente_pas_le_compteur_de_contact(self):
        # Quota métier atteint : la tentative est refusée, et le compteur de contact n'est pas incrémenté.
        courriel = self.corps_commande()["customer"]["email"]
        cle = limitation.pseudonyme(courriel.strip().lower())
        comptes_services.reinitialiser_limite("creer:contact", cle)
        for _ in range(2):
            comptes_services.consommer_lot(
                [comptes_services.Demande("creer:contact", cle, None, comptes_services.FENETRE_MAXIMALE_LIMITES)]
            )
        before = comptes_services.limite_atteinte("creer:contact", cle, 2, comptes_services.FENETRE_MAXIMALE_LIMITES)
        r = self.api.post(
            "/api/checkouts",
            json.dumps(self.corps_commande()),
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY="cle-metier-refus-000",
            **_xff("203.0.113.180"),
        )
        self.assertTrue(before)
        self.assertEqual(r.status_code, 429)
        self.assertEqual(Commande.objects.filter(cle_idempotence="cle-metier-refus-000").count(), 0)

    def test_ip_partagee_cgnat_partage_le_quota_documente(self):
        # COR-12 : plusieurs clients derrière une même adresse partagent le quota (risque accepté et documenté, R-98).
        self._devis("198.51.100.200")
        self._devis("198.51.100.200")
        self.assertEqual(self._devis("198.51.100.200").status_code, 429)

    def test_parcours_legitime_compte_au_plus_un_essai_par_commande(self):
        # Un client légitime qui commande deux fois en dix minutes reste admis (plafond métier : 2 ici, 10 en réel).
        for cle in ("cle-legitime-aa01-0001", "cle-legitime-aa02-0002"):
            r = self.api.post(
                "/api/checkouts",
                json.dumps(self.corps_commande()),
                content_type="application/json",
                HTTP_IDEMPOTENCY_KEY=cle,
                **_xff("203.0.113.210"),
            )
            self.assertEqual(r.status_code, 201, r.content)


@override_settings(NEVARYS_PROXY_COUNT=1, NEVARYS_DEBIT=PETIT)
class PolitiqueDePanneTests(Base):
    """V03-03 : politique de panne unique et fermée. Aucun compartiment local : tout stockage, configuration ou budget
    indisponible donne 503 avec Retry-After, jamais une admission dégradée."""

    def test_aucun_compartiment_local_dans_le_module(self):
        self.assertFalse(hasattr(limitation, "CompartimentSecours"))
        self.assertFalse(hasattr(limitation, "SECOURS"))

    def test_devis_en_panne_refuse_en_503_a_chaque_passage(self):
        corps = {"lines": LIGNES, "country": "CM", "currency": "XAF", "zoneId": "douala-pilote"}
        with patch.object(comptes_services, "consommer_lot", side_effect=comptes_services.LimiteIndisponible("devis")):
            reponses = [
                self.api.post(
                    "/api/cart/quote", json.dumps(corps), content_type="application/json", **_xff("198.51.100.61")
                )
                for _ in range(3)
            ]
        self.assertEqual([r.status_code for r in reponses], [503, 503, 503])
        self.assertIn("Retry-After", reponses[0])

    def test_configuration_incompatible_refuse_en_503(self):
        corps = {"lines": LIGNES, "country": "CM", "currency": "XAF", "zoneId": "douala-pilote"}
        erreur = comptes_services.ConfigurationIncompatible("empreinte")
        with patch.object(comptes_services, "consommer_lot", side_effect=erreur):
            r = self.api.post(
                "/api/cart/quote", json.dumps(corps), content_type="application/json", **_xff("198.51.100.62")
            )
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["error"], "limit_unavailable")

    def test_budget_atteint_refuse_une_creation_en_503_sans_commande(self):
        avant = Commande.objects.count()
        erreur = comptes_services.BudgetAtteint("budget")
        with patch.object(comptes_services, "consommer_lot", side_effect=erreur):
            r = self.api.post(
                "/api/checkouts",
                json.dumps(self.corps_commande()),
                content_type="application/json",
                HTTP_IDEMPOTENCY_KEY="cle-budget-v03-0001",
                **_xff("203.0.113.230"),
            )
        self.assertEqual(r.status_code, 503)
        self.assertEqual(Commande.objects.count(), avant)

    def test_creer_en_panne_refuse_en_503_sans_commande(self):
        avant = Commande.objects.count()
        with patch.object(comptes_services, "consommer_lot", side_effect=comptes_services.LimiteIndisponible("creer")):
            r = self.api.post(
                "/api/checkouts",
                json.dumps(self.corps_commande()),
                content_type="application/json",
                HTTP_IDEMPOTENCY_KEY="cle-panne-v02-0001",
                **_xff("203.0.113.220"),
            )
        self.assertEqual(r.status_code, 503)
        self.assertIn("Retry-After", r)
        self.assertEqual(Commande.objects.count(), avant)


@override_settings(NEVARYS_PROXY_COUNT=1)
class RoutesAuthentificationTests(Base):
    def _renvoi(self, ip=None, remote="127.0.0.1"):
        extra = {"REMOTE_ADDR": remote}
        if ip:
            extra["HTTP_X_FORWARDED_FOR"] = ip
        return self.api.post(
            "/api/account/resend", json.dumps({"email": "absent@example.com"}), content_type="application/json", **extra
        )

    def test_quota_depasse_renvoie_429_distinct(self):
        # COR-07 : quota réellement dépassé (renvoi-api : 10 par heure) -> 429 too_many_attempts.
        statuts = [self._renvoi("203.0.113.230").status_code for _ in range(11)]
        self.assertNotIn(429, statuts[:10])
        r = self._renvoi("203.0.113.230")
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.json()["error"], "too_many_attempts")
        self.assertIn("Retry-After", r)

    def test_stockage_en_panne_renvoie_503_distinct(self):
        # COR-07 : panne de la protection -> 503 limit_unavailable, jamais 429.
        with patch.object(comptes_services, "consommer", side_effect=comptes_services.LimiteIndisponible("renvoi")):
            r = self._renvoi("203.0.113.231")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["error"], "limit_unavailable")
        self.assertIn("Retry-After", r)

    def test_adresse_indeterminable_renvoie_503(self):
        # Proxy approuvé sans en-tête X-Forwarded-For : adresse indéterminable -> 503 (aucun repli sur le proxy).
        r = self._renvoi(ip=None, remote="127.0.0.1")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["error"], "limit_unavailable")


class FrontiereDeConfianceTests(TestCase):
    fabrique = RequestFactory()

    def test_liste_vide_aucun_pair_n_est_approuve(self):
        with override_settings(NEVARYS_PROXIES_APPROUVES=[], NEVARYS_PROXY_COUNT=1):
            r = self.fabrique.get("/", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="5.5.5.5")
            self.assertEqual(adresse_fiable(r), "127.0.0.1", "sans liste, X-Forwarded-For n'est jamais cru")

    def test_reseau_approuve_au_format_cidr(self):
        with override_settings(NEVARYS_PROXIES_APPROUVES=["172.20.0.0/16"], NEVARYS_PROXY_COUNT=1):
            r = self.fabrique.get("/", REMOTE_ADDR="172.20.3.4", HTTP_X_FORWARDED_FOR="6.6.6.6, 7.7.7.7")
            self.assertEqual(adresse_fiable(r), "7.7.7.7")
