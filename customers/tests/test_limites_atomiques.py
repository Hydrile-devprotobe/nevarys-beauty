"""E02 V02 §1 : une limite « vérifier puis compter » en deux temps se contourne par des demandes simultanées.
Les chemins qui comptent chaque demande décident désormais en une seule opération atomique."""

import threading

from django.db import connection
from django.test import TransactionTestCase

from accounts.tests.outils import client_beauty
from customers import services
from customers.models import Client

SIMULTANEES = 14


def en_parallele(action, nombre=SIMULTANEES):
    depart, resultats, erreurs = threading.Barrier(nombre), [], []

    def travail(i):
        try:
            depart.wait(timeout=30)
            resultats.append(action(i))
        except Exception as exc:  # noqa: BLE001 — remontée au fil principal
            erreurs.append(repr(exc))
        finally:
            connection.close()

    fils = [threading.Thread(target=travail, args=(i,)) for i in range(nombre)]
    for f in fils:
        f.start()
    for f in fils:
        f.join(timeout=90)
    return resultats, erreurs


class LimitesSimultanees(TransactionTestCase):
    def test_codes_par_e_mail_jamais_plus_de_cinq(self):
        client = Client.objects.create(email="rafale@example.com", prenom="A", nom="B")
        resultats, erreurs = en_parallele(lambda _i: services.envoyer_code(client, "verification"))
        self.assertEqual(erreurs, [])
        self.assertEqual(sum(1 for r in resultats if r), 5)

    def test_inscriptions_par_adresse_jamais_plus_de_dix(self):
        def inscrire(i):
            donnees = {
                "email": f"rafale{i}@example.com",
                "mot_de_passe": "Prune-et-Or-2026-client!",
                "prenom": "A",
                "nom": "B",
                "cgv": "on",
            }
            return client_beauty(REMOTE_ADDR="203.0.113.50").post("/compte/inscription/", donnees).status_code

        _resultats, erreurs = en_parallele(inscrire)
        self.assertEqual(erreurs, [])
        self.assertEqual(Client.objects.filter(email__startswith="rafale").count(), 10)
