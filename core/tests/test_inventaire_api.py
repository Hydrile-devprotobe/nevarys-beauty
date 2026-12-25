"""E02-K K01 : chaque route est inventoriée et classée ; une route d'API nouvelle ou non protégée fait échouer."""

import importlib.util
import re
from pathlib import Path

from django.test import SimpleTestCase

_CHEMIN = Path(__file__).resolve().parents[2] / "scripts/e02/inventaire_api.py"
_spec = importlib.util.spec_from_file_location("inventaire_api", _CHEMIN)
inventaire_api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(inventaire_api)

# Routes d'API volontairement ouvertes sans jeton : catalogue public, devis, commande invitée, ouverture de compte.
API_ANONYMES = {
    "api/account/password/forgot",
    "api/account/password/reset",
    "api/account/register",
    "api/account/resend",
    "api/account/token",
    "api/account/verify",
    "api/app/config",
    "api/boxes",
    "api/boxes/<slug:slug>",
    "api/boxes/<slug:slug>/validate",
    "api/cart/quote",
    "api/catalog",
    "api/checkouts",
    "api/checkouts/<uuid:identifiant>",  # accès par le jeton de la seule commande (vérifié dans la vue)
    "api/coffrets",
    "api/coffrets/<slug:slug>",
    "api/collections",
    "api/collections/<slug:slug>",
    "api/content/articles",
    "api/content/articles/<slug:slug>",
    "api/content/faq",
    "api/filters",
    "api/gift-cards/offers",
    "api/home",
    "api/products",
    "api/products/<slug:slug>",
    "api/promotions",
}


class TestInventaireApi(SimpleTestCase):
    def setUp(self):
        self.routes = inventaire_api.inventaire()
        self.api = [r for r in self.routes if r["route"].startswith("api/")]

    def test_les_deux_hotes_sont_inventories(self):
        self.assertEqual({r["hote"] for r in self.routes}, {"beauty", "workshop"})
        self.assertEqual({r["hote"] for r in self.api}, {"beauty"}, "aucune API sur l'hôte WORKSHOP")

    def test_chaque_route_d_api_borne_ses_methodes(self):
        self.assertEqual([r["route"] for r in self.api if not r["methodes"]], [])

    def test_chaque_route_d_api_exige_un_jeton_sauf_liste_explicite(self):
        sans_jeton = {r["route"] for r in self.api if "jeton" not in r["gardes"]}
        self.assertEqual(sorted(sans_jeton - API_ANONYMES), [], "route d'API ouverte non déclarée")
        self.assertEqual(sorted(API_ANONYMES - sans_jeton), [], "exemption devenue inutile")

    def test_les_gardes_de_session_web_sont_vues(self):
        gardes = {(r["hote"], r["route"]): r["gardes"] for r in self.routes}
        self.assertIn("client", gardes["beauty", "compte/securite/mot-de-passe/"])
        self.assertIn("affilie", gardes["beauty", "affilies/liens/"])
        self.assertIn("equipe", gardes["workshop", "catalogue/"])

    def test_les_exemptions_csrf_sont_limitees_a_l_api_et_aux_notifications(self):
        exemptees = [r["route"] for r in self.routes if r["csrf_exempte"]]
        hors = [r for r in exemptees if not (r.startswith("api/") or r.startswith("paiements/notifications/"))]
        self.assertEqual(hors, [])


class TestAppelsDeLApplicationMobile(SimpleTestCase):
    """E02-K K03 : chaque appel de mobile/src/client.ts vise une route d'API existante, avec une méthode admise."""

    METHODES = {"get": "GET", "blob": "GET", "post": "POST", "put": "PUT", "patch": "PATCH", "del": "DELETE"}

    def test_chaque_appel_mobile_a_sa_route_et_sa_methode(self):
        source = (_CHEMIN.parents[2] / "mobile/src/client.ts").read_text(encoding="utf-8")
        appels = re.findall(r"\bhttp\.(get|post|put|patch|del|blob)\b[^\n]*?[`'](/[^`'?]*)", source)
        self.assertEqual(len(appels), len(re.findall(r"\bhttp\.(?:get|post|put|patch|del|blob)\b", source)))
        self.assertGreater(len(appels), 60)
        routes = [
            (re.compile(re.sub(r"<[^>]+>", "[^/]+", r["route"]) + r"\Z"), r["methodes"])
            for r in inventaire_api.inventaire()
            if r["route"].startswith("api/")
        ]
        orphelins = []
        for methode, chemin_ts in appels:
            chemin = "api" + re.sub(r"\$\{[^}]*\}", "x", chemin_ts)
            if not any(motif.match(chemin) and self.METHODES[methode] in admises for motif, admises in routes):
                orphelins.append(f"{self.METHODES[methode]} {chemin_ts}")
        self.assertEqual(orphelins, [])
