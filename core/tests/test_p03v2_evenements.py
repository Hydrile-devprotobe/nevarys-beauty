"""P03 V02 C06 — événements de sécurité et de finance : une ligne JSON horodatée UTC, corrélée à la requête,
sans courriel ni adresse. Le contrôle d'état de la VM les compte dans les journaux des conteneurs."""

import json
import logging
import logging.config
from io import StringIO
from unittest import mock

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings

from customers import services as clients
from storefront.invariants import Ecart

JOURNAL = "nevarys.evenement"


def lus(capture):
    return [json.loads(ligne.getMessage()) for ligne in capture.records]


class Horodatage(SimpleTestCase):
    def test_les_lignes_de_journal_sont_en_utc(self):
        configuration = settings.LOGGING["formatters"]["ligne"]
        formateur = logging.config.DictConfigurator(settings.LOGGING).configure_formatter(dict(configuration))
        ligne = logging.LogRecord("x", logging.INFO, "f", 1, "essai", (), None)
        ligne.created, ligne.msecs, ligne.id_requete = 0.0, 0.0, "-"

        self.assertTrue(formateur.format(ligne).startswith("1970-01-01T00:00:00.000Z INFO "))


class Securite(TestCase):
    @override_settings(AXES_FAILURE_LIMIT=2)
    def test_le_verrouillage_d_un_compte_equipe_emet_un_evenement_sans_identite(self):
        with self.assertLogs(JOURNAL, level="WARNING") as capture:
            for _ in range(3):
                self.client.post(
                    "/comptes/connexion/",
                    {"username": "equipe@exemple.test", "password": "faux-mot-de-passe"},
                    headers={"host": settings.NEVARYS_WORKSHOP_HOST},
                )

        [evenement, *_] = lus(capture)
        self.assertEqual(evenement["evenement"], "auth.verrouillage")
        self.assertRegex(evenement["ts"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertRegex(evenement["requete"], r"^[0-9a-f]{32}$")
        texte = json.dumps(lus(capture))
        self.assertNotIn("equipe@exemple.test", texte)
        self.assertNotIn("127.0.0.1", texte)

    @override_settings(NEVARYS_CLIENT_CONNEXION_ECHECS_MAX=1)
    def test_le_blocage_d_une_connexion_cliente_emet_un_evenement(self):
        clients.authentifier("cliente@exemple.test", "faux", "203.0.113.9")
        with self.assertLogs(JOURNAL, level="WARNING") as capture:
            _, motif = clients.authentifier("cliente@exemple.test", "faux", "203.0.113.9")

        self.assertEqual(motif, "bride")
        [evenement] = lus(capture)
        self.assertEqual(evenement["evenement"], "auth.blocage_client")
        self.assertNotIn("cliente@exemple.test", json.dumps(evenement))
        self.assertNotIn("203.0.113.9", json.dumps(evenement))


class Finance(SimpleTestCase):
    def test_un_ecart_d_invariant_emet_un_evenement_critique(self):
        ecart = Ecart("paiement_sans_commande", "REF-1", "détail")
        with mock.patch("storefront.invariants.controler", return_value=[ecart, ecart]):
            with self.assertLogs(JOURNAL, level="WARNING") as capture, self.assertRaises(SystemExit):
                call_command("nevarys_controle_invariants", stdout=StringIO())

        [evenement] = lus(capture)
        self.assertEqual(
            (evenement["evenement"], evenement["gravite"], evenement["nombre"]), ("finance.invariants", "critique", 2)
        )
        self.assertEqual(evenement["codes"], ["paiement_sans_commande"])
