"""E02-N N02 : le nombre de requêtes SQL d'une page WORKSHOP ne croît pas avec le nombre d'éléments.

Même jeu de données fictif que le test des listes d'API (E02-K K14) : 1 élément de chaque, puis 6."""

import os

from django.core.cache import cache
from django.db import connection
from django.urls import URLPattern, URLResolver, get_resolver

from accounts.tests.outils import client_workshop, connecter, creer_compte
from boxes.tests.test_abonnements import BaseBox
from storefront.tests import test_e02_k_requetes as listes


def pages():
    """Toutes les pages du WORKSHOP sans paramètre d'adresse, hors connexion et sondes."""

    def parcourir(motifs, prefixe=""):
        for motif in motifs:
            route = prefixe + str(motif.pattern)
            if "<" in route or route.startswith(("comptes/", "admin")):
                continue
            if isinstance(motif, URLResolver):
                yield from parcourir(motif.url_patterns, route)
            elif isinstance(motif, URLPattern) and "^" not in route:
                yield "/" + route

    return sorted(set(parcourir(get_resolver("nevarys.urls_workshop").url_patterns)) - {"/healthz", "/readyz"})


def compter(navigateur, chemin):
    """Réponse et nombre de requêtes SQL (compteur propre : le journal de Django est plafonné)."""
    requetes = []

    def noter(execute, sql, *reste):
        requetes.append(sql)
        return execute(sql, *reste)

    with connection.execute_wrapper(noter):
        reponse = navigateur.get(chemin)
    return reponse, len(requetes)


class PagesWorkshop(BaseBox):
    ajouter = listes.NombreDeRequetesTests.ajouter

    def setUp(self):
        super().setUp()
        self.rang = 0
        self.direction = creer_compte(role="Direction")
        self.navigateur = client_workshop()
        connecter(self.navigateur, self.direction)

    def mesurer(self):
        mesures = {}
        for chemin in pages():
            cache.clear()
            reponse, nombre = compter(self.navigateur, chemin)
            if reponse.status_code == 200:
                mesures[chemin] = nombre
        return mesures

    def test_les_pages_ne_multiplient_pas_les_requetes(self):
        self.ajouter()
        self.mesurer()  # premier passage : créations paresseuses (réglages)
        un = self.mesurer()
        for _ in range(5):
            self.ajouter()
        six = self.mesurer()
        self.assertGreater(len(un), 100)
        if os.environ.get("NEVARYS_MESURES"):  # relevé facultatif pour le rapport
            print(*(f"{c};{un[c]};{six.get(c)}" for c in un), sep="\n")
        self.maxDiff = None
        self.assertEqual({c: (un[c], six[c]) for c in un if c in six and six[c] > un[c]}, {})
