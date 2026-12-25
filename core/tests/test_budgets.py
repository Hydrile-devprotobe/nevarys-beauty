"""C06 (V02) : garde-fou permanent des budgets de transfert, pour chacun des 24 écrans et les deux thèmes.

Mesure sans navigateur : feuilles bloquantes allégées comme en production, scripts et HTML, compressés par gzip.
Les polices ont leur garde-fou (test_polices). Les images dépendent des données : leur poids, le total réel et les
requêtes restent mesurés au navigateur par scripts/e02/visuel/budgets.js, qui sort en erreur au premier dépassement."""

import gzip
import json
import os
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.staticfiles import finders
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.roles import DIRECTION
from accounts.tests.outils import MOT_DE_PASSE, client_beauty, client_workshop, connecter, creer_compte
from affiliation.tests.outils import MDP as MDP_AFFILIE
from affiliation.tests.outils import actif, ouvrir
from core.stockage import alleger
from customers.models import Client as CompteClient
from reservations.tests.outils import catalogue

RACINE = Path(settings.BASE_DIR)
ECRANS = json.loads((RACINE / "scripts/e02/visuel/ecrans.json").read_text(encoding="utf-8"))
# Plafonds contractuels en Ko. Le premier rendu (300) réserve les 60 Ko de polices, gardés par test_polices.
PLAFONDS = {"css": 35, "js": 40, "html_css_js": 300 - 60}
# Octets d'en-têtes par fichier servi, que le navigateur compte dans le transfert. Calé sur sa mesure de W08, l'écran
# le plus juste : 34,7 Ko pour 8 feuilles et 31,5 Ko de contenu compressé. Le navigateur reste la mesure de référence.
ENTETES = 415


def depassements(poids_ko, plafonds=PLAFONDS):
    return sorted(cle for cle, limite in plafonds.items() if poids_ko[cle] > limite)


def fichier(adresse):
    nom = adresse.split("?")[0].removeprefix(settings.STATIC_URL)
    chemin = finders.find(nom)
    assert chemin, f"fichier statique introuvable : {adresse}"
    return Path(chemin).read_bytes()


def peser(html):
    """Ko transférés par une page : {css, js, html_css_js}."""
    texte = html.decode("utf-8")
    feuilles = [
        re.search(r'href="([^"]+)"', balise)[1]
        for balise in re.findall(r"<link\b[^>]*>", texte)
        if 'rel="stylesheet"' in balise and not re.search(r'media="(print|not all)"', balise)
    ]
    scripts = re.findall(r'<script\b[^>]*?\bsrc="([^"]+)"', texte)
    css = sum(len(gzip.compress(alleger(fichier(f).decode("utf-8")).encode("utf-8"), 9)) + ENTETES for f in feuilles)
    js = sum(len(gzip.compress(fichier(s), 9)) + ENTETES for s in scripts)
    page = len(gzip.compress(html, 6)) + ENTETES
    return {"css": css / 1024, "js": js / 1024, "html_css_js": (css + js + page) / 1024, "feuilles": len(feuilles)}


@override_settings(NEVARYS_THEMES_ETUDE=True)
class BudgetsDesVingtQuatreEcransTests(TestCase):
    def navigateurs(self):
        _, _, variante = catalogue(stock=10, slug="lattafa-hayaati")
        direction = creer_compte(role=DIRECTION)
        equipe = client_workshop()
        connecter(equipe, direction)
        acheteur = client_beauty()
        acheteur.post("/panier/ajouter/", {"sku": variante.sku})
        compte = CompteClient(email="cliente@example.com", prenom="Awa", email_verifie_le=timezone.now())
        compte.mot_de_passe = make_password(MOT_DE_PASSE)
        compte.save()
        cliente = client_beauty()
        cliente.post("/compte/connexion/", {"email": compte.email, "mot_de_passe": MOT_DE_PASSE})
        ouvrir()
        affilie = actif(direction)
        affiliee = client_beauty()
        affiliee.post("/affilies/connexion/", {"email": affilie.email, "mot_de_passe": MDP_AFFILIE})
        anonymes = {"beauty": client_beauty(), "workshop": client_workshop()}
        profils = {"ws": equipe, "panier": acheteur, "client": cliente, "affilie": affiliee}
        return lambda ecran: profils.get(ecran["profil"]) or anonymes[ecran["hote"]]

    def test_chaque_ecran_tient_les_plafonds_dans_les_deux_themes(self):
        navigateur = self.navigateurs()
        self.assertEqual(len(ECRANS), 24)
        releve = []
        for theme in ("imperial", "quiet"):
            for identifiant, ecran in ECRANS.items():
                with self.subTest(ecran=identifiant, theme=theme):
                    nav = navigateur(ecran)
                    nav.cookies["nv_theme"] = theme
                    reponse = nav.get(ecran["url"])
                    # L'écran visé, pas une redirection vers la connexion : sinon la mesure ne garde rien.
                    self.assertEqual(reponse.status_code, 200, f"{identifiant} {ecran['url']}")
                    mesure = peser(reponse.content)
                    releve.append(
                        f"{identifiant};{theme};{mesure['css']:.2f};{mesure['js']:.2f};{mesure['html_css_js']:.2f}"
                    )
                    self.assertGreaterEqual(mesure["feuilles"], 2, identifiant)
                    self.assertEqual(depassements(mesure), [], f"{identifiant} {theme} : {mesure}")

        if os.environ.get("NEVARYS_BUDGETS_RELEVE"):
            Path(os.environ["NEVARYS_BUDGETS_RELEVE"]).write_text("\n".join(releve) + "\n", encoding="utf-8")

    def test_un_depassement_est_signale(self):
        self.assertEqual(depassements({"css": 35.01, "js": 40, "html_css_js": 240}), ["css"])
        self.assertEqual(depassements({"css": 35, "js": 40.01, "html_css_js": 240.1}), ["html_css_js", "js"])
        self.assertEqual(depassements({"css": 35, "js": 40, "html_css_js": 240}), [])
