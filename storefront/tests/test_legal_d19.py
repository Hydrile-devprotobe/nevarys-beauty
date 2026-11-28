"""D19 — espaces légaux : six pages, textes provisoires non présentés comme définitifs, cookies conformes aux faits."""

from django.test import TestCase

from accounts.tests.outils import client_beauty
from orders.models import Politique, TypePolitique
from payments.tests.outils import catalogue

ESPACES = ["cgv", "cgu", "confidentialite", "livraison", "retours", "cookies"]


class LegalTests(TestCase):
    def setUp(self):
        self.marche, _z, _v = catalogue()
        self.nav = client_beauty()

    def politique(self, type_, validee=False, **kw):
        return Politique.objects.create(
            marche=self.marche,
            type=type_,
            version="v1",
            titre="T",
            contenu="Premier paragraphe.\n\nSecond paragraphe.",
            validee=validee,
            **kw,
        )

    def test_six_espaces_repondent_et_le_hub_les_liste(self):
        hub = self.nav.get("/legal/")
        self.assertEqual(hub.status_code, 200)
        for cle in ESPACES:
            with self.subTest(cle=cle):
                self.assertEqual(self.nav.get(f"/legal/{cle}/").status_code, 200)
                self.assertContains(hub, f"/legal/{cle}/")
        self.assertEqual(self.nav.get("/legal/inconnu/").status_code, 404)

    def test_texte_absent_annonce_sans_rien_inventer(self):
        page = self.nav.get("/legal/cgu/").content.decode()
        self.assertIn("en cours de rédaction", page)
        self.assertNotIn("texte-edito", page)

    def test_texte_non_valide_est_marque_provisoire_puis_valide_affiche_sa_validation(self):
        p = self.politique(TypePolitique.CGV)
        page = self.nav.get("/legal/cgv/").content.decode()
        self.assertIn("Texte provisoire", page)
        self.assertIn("Premier paragraphe", page)
        self.assertIn("Texte provisoire", self.nav.get("/legal/").content.decode())
        Politique.objects.filter(pk=p.pk).update(validee=True, validee_par="Cabinet X", validee_le="2026-12-01")
        page = self.nav.get("/legal/cgv/").content.decode()
        self.assertNotIn("Texte provisoire", page)
        self.assertIn("validée le", page)

    def test_la_page_cookies_dit_la_verite_et_reste_provisoire(self):
        page = self.nav.get("/legal/cookies/").content.decode()
        self.assertIn("strictement nécessaires", page)
        self.assertIn("Aucun cookie publicitaire", page)
        self.assertIn("Texte provisoire", page)
        for banni in ("google-analytics", "facebook", "gtag", "hotjar"):
            self.assertNotIn(banni, page.lower())

    def test_liens_dans_le_pied_de_page_et_aucun_cookie_depose_par_les_pages_legales(self):
        accueil = self.nav.get("/").content.decode()
        self.assertIn("/legal/", accueil)
        self.assertIn("/legal/cookies/", accueil)
        neuf = client_beauty()
        reponse = neuf.get("/legal/cookies/")
        self.assertNotIn("sessionid", reponse.cookies)

    def test_les_espaces_non_legaux_existants_restent_accessibles(self):
        self.assertEqual(self.nav.get("/aide/").status_code, 200)
