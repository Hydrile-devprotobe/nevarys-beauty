"""V7 / B117 — garde-fou issu de l'audit des cookies et traceurs (docs/v7/05-AUDIT-COOKIES-TRACEURS.md).

Si un de ces tests échoue, un cookie, un stockage navigateur ou une ressource tierce vient d'apparaître :
la page « Cookies » (B117) et la politique de confidentialité doivent être revues avant de livrer.
"""

import re
from pathlib import Path

from django.conf import settings
from django.test import TestCase

from accounts.tests.outils import client_beauty, client_workshop
from catalog import publication
from catalog.tests.fabriques import marche_cm, produit_complet, zone

RACINE = Path(__file__).resolve().parents[2]


def actifs(client):
    """Cookies conservés par le navigateur (un cookie supprimé par le serveur a une valeur vide)."""
    return {nom for nom, morceau in client.cookies.items() if morceau.value}


class CookiesBeautyTests(TestCase):
    def setUp(self):
        zone(marche_cm())
        publication.publier(produit_complet(slug="serum-eclat"), None)

    def test_visiteur_anonyme_ne_recoit_que_le_cookie_de_securite_csrf(self):
        client = client_beauty()
        for url in ("/", "/boutique/", "/produit/serum-eclat/", "/aide/", "/suivi/"):
            client.get(url)
        self.assertEqual(actifs(client), {settings.CSRF_COOKIE_NAME})

    def test_session_creee_seulement_a_l_ajout_au_panier(self):
        client = client_beauty()
        client.get("/")
        self.assertNotIn(settings.SESSION_COOKIE_NAME, client.cookies)
        client.post("/panier/ajouter/", {"sku": "SERUM-30"}, follow=True)  # le message flash est affiché puis supprimé
        self.assertEqual(actifs(client), {settings.CSRF_COOKIE_NAME, settings.SESSION_COOKIE_NAME})

    def test_cookies_httponly_samesite_lax(self):
        client = client_beauty()
        client.get("/")
        client.post("/panier/ajouter/", {"sku": "SERUM-30"}, follow=True)
        for nom in (settings.CSRF_COOKIE_NAME, settings.SESSION_COOKIE_NAME):
            self.assertTrue(client.cookies[nom]["httponly"], nom)
            self.assertEqual(client.cookies[nom]["samesite"], "Lax", nom)

    def test_cookie_de_message_flash_transitoire_supprime_apres_affichage(self):
        client = client_beauty()
        reponse = client.post("/panier/ajouter/", {"sku": "SERUM-30"})  # redirection : message posé en cookie
        self.assertIn("messages", client.cookies)
        client.get(reponse["Location"])
        self.assertNotIn("messages", actifs(client))

    def test_session_limitee_dans_le_temps(self):
        self.assertLessEqual(settings.SESSION_COOKIE_AGE, 12 * 3600)

    def test_workshop_connexion_seulement_csrf_avant_authentification(self):
        client = client_workshop()
        client.get("/comptes/connexion/")
        self.assertEqual(actifs(client), {settings.CSRF_COOKIE_NAME})


class TraceursTests(TestCase):
    def test_aucun_stockage_navigateur_ni_cookie_javascript(self):
        for js in (RACINE / "static" / "js").glob("*.js"):
            texte = js.read_text(encoding="utf-8")
            for motif in ("localStorage", "sessionStorage", "document.cookie", "indexedDB", "navigator.sendBeacon"):
                self.assertNotIn(motif, texte, f"{js.name} utilise {motif}")

    def test_aucune_ressource_tierce_dans_les_gabarits(self):
        externes = re.compile(r"""(?:src|href|action)\s*=\s*["']https?://""")
        for dossier in ("storefront/templates", "workshop/templates", "accounts/templates", "templates"):
            for gabarit in (RACINE / dossier).rglob("*.html"):
                for ligne in gabarit.read_text(encoding="utf-8").splitlines():
                    if "w3.org" in ligne:
                        continue
                    self.assertIsNone(
                        externes.search(ligne), f"{gabarit.name} : ressource externe « {ligne.strip()[:80]} »"
                    )

    def test_politique_de_securite_du_contenu_sans_origine_tierce(self):
        csp = client_beauty().get("/").get("Content-Security-Policy", "")
        self.assertNotRegex(csp, r"https?://")
        self.assertIn("default-src 'self'", csp)

    def test_aucune_dependance_de_mesure_d_audience_dans_l_application(self):
        paquets = (RACINE / "mobile" / "package.json").read_text(encoding="utf-8").lower()
        for nom in (
            "analytics",
            "firebase",
            "sentry",
            "amplitude",
            "segment",
            "mixpanel",
            "adjust",
            "appsflyer",
            "facebook",
        ):
            self.assertNotIn(nom, paquets, nom)
