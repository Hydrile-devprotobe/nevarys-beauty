"""E02-J, FN1/FN2 : chaque appel d'API de l'application existe côté serveur, avec sa méthode et sa protection."""

import importlib.util
import json
import uuid
from pathlib import Path

from django.test import TestCase
from django.urls import Resolver404, resolve

from accounts.tests.outils import client_beauty
from catalog.tests.fabriques import marche_cm
from customers.tests.test_comptes import inscrit

MDP = "Prune-et-Or-2026!"
RACINE = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("contrats_mobile", RACINE / "scripts/e02/contrats_mobile.py")
contrats = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(contrats)

EXEMPLES = {
    "id": "987654",
    "slug": "absent-du-catalogue",
    "reference": "NV-ABSENTE",
    "token": "appareil-fictif",
}


def adresse(appel):
    chemin = appel["chemin"]
    if chemin == "/api/checkouts/{id}":
        return f"/api/checkouts/{uuid.UUID(int=1)}"
    return chemin.format(**EXEMPLES)


class ContratsMobileTests(TestCase):
    def setUp(self):
        self.appels = contrats.appels()
        self.api = client_beauty()

    def demander(self, appel, **entete):
        corps = {} if appel["methode"] == "GET" else {"data": "{}", "content_type": "application/json"}
        return self.api.generic(appel["methode"], adresse(appel), **corps, **entete)

    def test_le_releve_lit_tous_les_appels_du_client(self):
        self.assertEqual(len(self.appels), contrats.nombre_attendu())
        self.assertEqual(len(self.appels), 74)
        self.assertEqual(len({(a["methode"], a["chemin"]) for a in self.appels}), 73)

    def test_chaque_appel_a_une_route_et_une_methode_acceptee(self):
        marche_cm()
        self.verifier_les_appels()

    def test_sans_marche_actif_aucun_appel_ne_provoque_d_erreur_500(self):
        self.verifier_les_appels()
        for corps in ({"phone": "699000000"}, {}):
            r = self.api.post(
                "/api/account/addresses", json.dumps(corps), content_type="application/json", **self.entete
            )
            self.assertEqual((r.status_code, r.json()["error"]), (503, "market_unavailable"))
        r = self.api.patch(
            "/api/account/profile", json.dumps({"phone": "699000000"}), content_type="application/json", **self.entete
        )
        self.assertEqual((r.status_code, r.json()["error"]), (503, "market_unavailable"))
        r = self.api.post(
            "/api/account/register",
            json.dumps({"email": "n@example.com", "password": MDP, "phone": "699000000", "acceptedTerms": True}),
            content_type="application/json",
        )
        self.assertEqual((r.status_code, r.json()["error"]), (503, "market_unavailable"))

    def jeton(self):
        r = self.api.post(
            "/api/account/token",
            json.dumps({"email": "contrats@example.com", "password": MDP}),
            content_type="application/json",
        )
        return {"HTTP_AUTHORIZATION": f"Bearer {r.json()['token']}"}

    def verifier_les_appels(self):
        inscrit(email="contrats@example.com")
        entete_compte = self.jeton()
        ecarts = []
        # la déconnexion révoque le jeton : elle passe en dernier
        for a in sorted(self.appels, key=lambda a: a["fonction"] == "logout"):
            try:
                resolve(adresse(a), urlconf="nevarys.urls_beauty")
            except Resolver404:
                ecarts.append((a["fonction"], "route absente"))
                continue
            entete = {} if a["anonyme"] else entete_compte
            r = self.demander(a, **entete)
            # refus métier (400, 404 d'objet, 422…) admis : ici on vérifie la route, la méthode et la protection
            if r.status_code in (401, 403, 405) and a["fonction"] not in ("trackOrder", "login"):
                ecarts.append((a["fonction"], r.status_code))
            elif r.status_code >= 500 and r.status_code != 503:
                ecarts.append((a["fonction"], r.status_code))
            elif r.status_code not in (204,) and "json" not in r.headers.get("Content-Type", ""):
                ecarts.append((a["fonction"], r.headers.get("Content-Type")))
        self.assertEqual(ecarts, [])
        self.entete = self.jeton()

    def test_les_appels_du_compte_refusent_un_visiteur_et_un_faux_jeton(self):
        # checkout : le jeton n'y est qu'un rattachement facultatif (parcours sans compte) ;
        # logout : une déconnexion déjà faite répond 204, sans rien révéler ni modifier
        prives = [a for a in self.appels if not a["anonyme"] and a["fonction"] not in ("checkout", "logout")]
        self.assertGreater(len(prives), 40)
        for entete in ({}, {"HTTP_AUTHORIZATION": "Bearer faux-jeton"}):
            with self.subTest(entete=bool(entete)):
                acceptes = [(a["fonction"], s) for a in prives if (s := self.demander(a, **entete).status_code) != 401]
                self.assertEqual(acceptes, [])
