"""Mesure de GET /api/subscriptions avec 0, 1, 10 et 100 abonnements fictifs ; tout est annulé à la fin.

DJANGO_SETTINGS_MODULE=nevarys.settings.test python manage.py shell < scripts/e02/mesure_abonnements.py
Base de développement jetable uniquement (aucune donnée n'est conservée).
"""

import statistics
import time
import tracemalloc

from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext, setup_test_environment

from accounts.tests.outils import client_beauty
from boxes.models import Abonnement, Echeance
from boxes.tests.test_abonnements import ADRESSE
from boxes.tests.test_p03v2_liste_api import ListeDesAbonnementsTests
from customers import services as comptes

setup_test_environment()
with transaction.atomic():
    t = ListeDesAbonnementsTests("test_requetes_constantes_de_1_a_100_elements")
    t.setUp()
    _a, echeance = t.souscrire()
    modele = Abonnement.objects.get()
    Abonnement.objects.all().delete()
    entete = {"HTTP_AUTHORIZATION": f"Bearer {comptes.creer_jeton(t.client_obj)}"}
    client = client_beauty()
    print("elements;requetes_sql;mediane_ms;maximum_ms;pic_memoire_kio;octets_reponse")
    total = 0
    for cible in (0, 1, 10, 100):
        for _i in range(cible - total):
            a = Abonnement.objects.create(
                client=t.client_obj, formule=t.mensuelle, operateur="mtn", statut="resilie", **ADRESSE(t.zone)
            )
            Echeance.objects.create(
                abonnement=a, numero=1, date_echeance=echeance.date_echeance, commande=echeance.commande
            )
        total = cible
        client.get("/api/subscriptions", **entete)  # échauffement
        durees = []
        for _i in range(20):
            debut = time.perf_counter()
            client.get("/api/subscriptions", **entete)
            durees.append((time.perf_counter() - debut) * 1000)
        tracemalloc.start()
        with CaptureQueriesContext(connection) as requetes:
            reponse = client.get("/api/subscriptions", **entete)
        pic = tracemalloc.get_traced_memory()[1] // 1024
        tracemalloc.stop()
        assert reponse.status_code == 200 and len(reponse.json()["items"]) == cible
        print(
            f"{cible};{len(requetes)};{statistics.median(durees):.1f};{max(durees):.1f};{pic};{len(reponse.content)}"
        )
    assert modele.client_id == t.client_obj.pk
    transaction.set_rollback(True)
