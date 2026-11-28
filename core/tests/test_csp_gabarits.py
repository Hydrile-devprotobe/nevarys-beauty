"""Non-régression CSP : la politique de sécurité (`style-src 'self'`, `script-src 'self'`) bloque les styles et les
gestionnaires d'événements en ligne. Un seul gabarit qui en contient casserait silencieusement l'interface en
production (barres invisibles, boutons muets) : on l'interdit dans TOUS les gabarits du dépôt."""

import re
from pathlib import Path

from django.test import SimpleTestCase

RACINE = Path(__file__).resolve().parents[2]
EXCLUS = {".venv", "node_modules", "staticfiles", "var", "mobile", "design"}


def gabarits():
    for f in RACINE.rglob("*.html"):
        if EXCLUS & set(f.relative_to(RACINE).parts):
            continue
        yield f


class GabaritsCspTests(SimpleTestCase):
    def test_aucun_style_en_ligne(self):
        fautifs = [str(f.relative_to(RACINE)) for f in gabarits() if re.search(r"<[^>]+\sstyle=", f.read_text("utf-8"))]
        self.assertEqual(
            fautifs, [], "attribut style= interdit par la CSP : utiliser une classe CSS ou un attribut SVG"
        )

    def test_aucun_gestionnaire_d_evenement_en_ligne(self):
        motif = re.compile(r"<[^>]+\son(click|focus|blur|change|input|submit|load|mouseover|keydown|keyup)\s*=", re.I)
        fautifs = [str(f.relative_to(RACINE)) for f in gabarits() if motif.search(f.read_text("utf-8"))]
        self.assertEqual(fautifs, [], "gestionnaire en ligne interdit par la CSP : utiliser un écouteur dans static/js")

    def test_aucun_script_en_ligne(self):
        fautifs = []
        for f in gabarits():
            for m in re.finditer(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", f.read_text("utf-8"), re.S):
                if m.group(1).strip() and "application/ld+json" not in m.group(0):
                    fautifs.append(str(f.relative_to(RACINE)))
        self.assertEqual(fautifs, [])
