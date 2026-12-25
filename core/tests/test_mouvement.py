"""E02-F — mouvement : jetons, trois niveaux, mouvement réduit, préférence locale."""

import re
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.test import Client, SimpleTestCase, TestCase

RACINE = Path(settings.BASE_DIR)
CSS = {f.name: f.read_text() for f in (RACINE / "static/css").glob("*.css")}


class ClientBoutique(Client):
    def __init__(self, *args, **options):
        super().__init__(*args, HTTP_HOST="beauty.localhost", **options)


class ReglesMouvementTests(SimpleTestCase):
    def test_inventaire_a_jour_et_sans_defaut(self):
        r = subprocess.run(
            [sys.executable, RACINE / "scripts/jetons/mouvement.py", "--verifier"], capture_output=True, text=True
        )
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_mouvement_reduit_couvre_tout_par_une_seule_regle(self):
        blocs = [n for n, t in CSS.items() for _ in re.findall(r"@media \(prefers-reduced-motion: ?reduce\)", t)]
        self.assertEqual(blocs, ["nevarys.css"])
        regle = CSS["nevarys.css"].split("@media (prefers-reduced-motion: reduce)")[1].split("\n")[0]
        for attendu in (
            "*::before",
            "*::after",
            "*::backdrop",
            "::view-transition-old(*)",
            "animation: none !important",
            "transition: none !important",
        ):
            self.assertIn(attendu, regle)
        # La règle vaut pour les quatre interfaces : chacune charge nevarys.css par la même tête de page.
        for base in (
            "storefront/templates/storefront/base.html",
            "workshop/templates/workshop/base.html",
            "affiliation/templates/affiliation/_base_espace.html",
            "accounts/templates/comptes/base.html",
        ):
            self.assertIn("includes/tete.html", (RACINE / base).read_text(), base)

    def test_choix_essentiel_neutralise_comme_le_reglage_systeme(self):
        self.assertRegex(
            CSS["nevarys.css"], r'\[data-nv-mouvement="essentiel"\], \[data-animations="reduites"\]\) :is\(\*, #nv\)'
        )

    def test_transition_entre_pages_reservee_aux_navigateurs_avec_scripts(self):
        """Sans JavaScript, Chromium n'achève pas la transition : la page ne reçoit plus aucun clic."""
        css = "".join(CSS.values())
        self.assertEqual(css.count("@view-transition"), 1)
        self.assertRegex(css, r"@media \(scripting: enabled\) \{ @view-transition \{")

    def test_valeurs_et_erreurs_jamais_retardees(self):
        css = CSS["nevarys.css"]
        self.assertNotIn(".indicateurs > * { animation", css)
        self.assertIn(".avis:not(.avis--erreur) { animation", css)

    def test_aucune_bibliotheque_ni_webgl_ni_video_imposee(self):
        code = "".join(f.read_text() for f in (RACINE / "static/js").glob("*.js"))
        self.assertNotRegex(code, r"getContext\(|THREE\.|gsap|lottie|https?://")
        for gabarit in RACINE.glob("*/templates/**/*.html"):
            texte = gabarit.read_text()
            self.assertNotRegex(texte, r"<canvas|autoplay", gabarit)
            for video in re.findall(r"<video[^>]*>", texte):  # seulement lancée par la personne
                self.assertIn("controls", video, gabarit)

    def test_plafond_standard_pour_les_espaces_de_travail(self):
        js = (RACINE / "static/js/nv-mouvement.js").read_text()
        self.assertIn("/^(affilier|workshop)$/", js)
        self.assertLess(js.index("calme.matches"), js.index("choix || automatique()"))


class PreferenceTests(TestCase):
    client_class = ClientBoutique

    def test_choix_enregistre_puis_applique_sans_javascript(self):
        r = self.client.post("/affichage/", {"mouvement": "essentiel"})
        self.assertRedirects(r, "/affichage/", fetch_redirect_response=False)
        temoin = r.cookies["nv_mouvement"]
        self.assertEqual((temoin.value, temoin["samesite"], bool(temoin["httponly"])), ("essentiel", "Lax", True))
        page = self.client.get("/affichage/")
        self.assertContains(page, 'data-nv-mouvement="essentiel"')
        self.assertContains(page, 'value="essentiel" checked')

    def test_retour_au_mode_automatique(self):
        self.client.post("/affichage/", {"mouvement": "immersif"})
        self.client.post("/affichage/", {"mouvement": "auto"})
        self.assertNotContains(self.client.get("/affichage/"), "data-nv-mouvement=")

    def test_valeur_hors_liste_refusee_et_jamais_affichee(self):
        self.assertEqual(self.client.post("/affichage/", {"mouvement": "x"}).status_code, 400)
        self.client.cookies["nv_mouvement"] = '"><script>'
        page = self.client.get("/affichage/")
        self.assertNotContains(page, "data-nv-mouvement=")
        self.assertNotContains(page, '"><script>')

    def test_csrf_exige(self):
        self.assertEqual(
            ClientBoutique(enforce_csrf_checks=True).post("/affichage/", {"mouvement": "auto"}).status_code, 403
        )

    def test_page_cookies_declare_la_preference(self):
        self.assertContains(self.client.get("/legal/cookies/"), "nv_mouvement")
