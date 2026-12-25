"""E02-A A02 V03 — sémantique des réservations métier au niveau des routes (V03-04).

- une soumission invalide ne consomme pas le quota de contact (réservation libérée) ;
- une création réussie consomme exactement une fois le quota de contact ;
- un rejeu (même clé d'idempotence) ne consomme rien de plus ;
- une transaction de commande annulée libère la réservation ;
- un quota atteint refuse sans rien réserver.
"""

import json
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.test import override_settings

from core.tests.test_api_commandes import Base
from customers import limitation
from customers import services as comptes_services
from customers.models import LimiteClient
from orders import services as commandes
from orders.models import Commande

PETIT = {nom: dict(reglage, ip=50, jeton=50, contact=2, session=2) for nom, reglage in settings.NEVARYS_DEBIT.items()}
COURRIEL = "aicha@example.com"


def _xff(valeur):
    return {"HTTP_X_FORWARDED_FOR": valeur}


def _compteur_contact(courriel=COURRIEL):
    cle = comptes_services._cles_de_lecture("creer:contact", limitation.pseudonyme(courriel))[0]
    ligne = LimiteClient.objects.filter(cle=cle).first()
    return 0 if ligne is None else ligne.compteur


@override_settings(NEVARYS_PROXY_COUNT=1, NEVARYS_DEBIT=PETIT)
class ReservationsRouteTests(Base):
    def _creer(self, corps, cle, ip="203.0.113.90"):
        return self.api.post(
            "/api/checkouts",
            json.dumps(corps),
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY=cle,
            **_xff(ip),
        )

    def test_soumission_invalide_ne_consomme_pas_le_quota_de_contact(self):
        corps = self.corps_commande()
        corps["acceptedTerms"] = False  # refus métier après réservation : la réservation doit être libérée
        r = self._creer(corps, "cle-invalide-v03-01", ip="203.0.113.91")
        self.assertEqual(r.status_code, 422)
        self.assertEqual(_compteur_contact(), 0, "une soumission invalide ne consomme pas le quota")

    def test_creation_reussie_consomme_exactement_une_fois(self):
        r = self._creer(self.corps_commande(), "cle-reussie-v03-01", ip="203.0.113.92")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(_compteur_contact(), 1)

    def test_rejeu_ne_consomme_rien_de_plus(self):
        corps = self.corps_commande()
        self.assertEqual(self._creer(corps, "cle-rejeu-v03-001", ip="203.0.113.93").status_code, 201)
        self.assertEqual(_compteur_contact(), 1)
        r = self._creer(corps, "cle-rejeu-v03-001", ip="203.0.113.94")
        self.assertIn(r.status_code, (200, 201), r.content)
        self.assertEqual(_compteur_contact(), 1, "un rejeu idempotent ne consomme pas à nouveau")
        self.assertEqual(Commande.objects.filter(cle_idempotence="cle-rejeu-v03-001").count(), 1)

    def test_transaction_annulee_libere_la_reservation(self):
        with patch.object(
            commandes, "creer_commande", side_effect=commandes.CommandeRefusee("stock", "rupture simulée")
        ):
            r = self._creer(self.corps_commande(), "cle-annulee-v03-01", ip="203.0.113.95")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(_compteur_contact(), 0, "une transaction annulée ne laisse aucune consommation")

    def test_quota_atteint_refuse_sans_reserver(self):
        for _ in range(2):  # plafond de contact = 2 : déjà consommé deux fois
            comptes_services.consommer_lot(
                [comptes_services.Demande("creer:contact", limitation.pseudonyme(COURRIEL), 2, timedelta(minutes=10))]
            )
        avant = Commande.objects.count()
        r = self._creer(self.corps_commande(), "cle-plafond-v03-01", ip="203.0.113.96")
        self.assertEqual(r.status_code, 429)
        self.assertEqual(Commande.objects.count(), avant)
        self.assertEqual(_compteur_contact(), 2, "un refus ne réserve ni n'incrémente rien")
