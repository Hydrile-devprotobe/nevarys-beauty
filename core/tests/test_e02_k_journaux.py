"""E02-K K13, K16, K17 : journaux sans donnée personnelle ni secret, refus tracés, identifiant de requête."""

import io
import logging
import re

from django.test import TestCase, override_settings

from accounts.roles import DIRECTION
from accounts.tests.outils import client_beauty, client_workshop, creer_compte
from affiliation import comptes as affilies
from catalog.tests.fabriques import marche_cm
from core.journal import FiltreSansSecret
from customers import services as comptes
from customers.tests.test_comptes import inscrit

ADRESSE = "203.0.113.45"
SAISIE = "Secret-Devine-2027!"


class _Capture:
    """Lignes telles que la console les écrirait (même filtre), pour les journaux nommés."""

    def __init__(self, *noms):
        self.flux = io.StringIO()
        self.gestionnaire = logging.StreamHandler(self.flux)
        self.gestionnaire.addFilter(FiltreSansSecret())
        self.gestionnaire.setFormatter(logging.Formatter("[%(id_requete)s] %(name)s %(message)s"))
        self.journaux = [logging.getLogger(n) for n in noms]
        self.niveaux = [j.level for j in self.journaux]

    def __enter__(self):
        for journal in self.journaux:
            journal.addHandler(self.gestionnaire)
            journal.setLevel(logging.INFO)  # les réglages de test coupent les avertissements
        return self.flux

    def __exit__(self, *exc):
        for journal, niveau in zip(self.journaux, self.niveaux, strict=True):
            journal.removeHandler(self.gestionnaire)
            journal.setLevel(niveau)


class JournauxTests(TestCase):
    def test_le_verrou_d_equipe_n_ecrit_ni_courriel_ni_adresse(self):
        creer_compte(email="direction@example.com", role=DIRECTION)
        with _Capture("axes") as flux:
            for _ in range(6):
                client_workshop(REMOTE_ADDR=ADRESSE).post(
                    "/comptes/connexion/", {"username": "direction@example.com", "password": SAISIE}
                )
        texte = flux.getvalue()
        self.assertIn("Locking out", texte)
        for interdit in ("direction@example.com", ADRESSE, SAISIE):
            self.assertNotIn(interdit, texte)
        self.assertRegex(texte, r"compte: [0-9a-f]{12}, origine: [0-9a-f]{12}")

    def test_un_essai_au_dela_de_la_limite_est_trace_sans_donnee_personnelle(self):
        marche_cm()
        _nav, client = inscrit()
        with _Capture("nevarys") as flux:
            for _ in range(7):
                comptes.authentifier(client.email, SAISIE, ADRESSE)
        texte = flux.getvalue()
        self.assertIn("essais épuisés", texte)
        self.assertIn("connexion", texte)
        for interdit in (client.email, ADRESSE, SAISIE):
            self.assertNotIn(interdit, texte)

    def test_la_connexion_affilie_refusee_est_tracee_sans_donnee_personnelle(self):
        with _Capture("nevarys") as flux:
            for _ in range(7):
                affilies.authentifier("affilie@example.com", SAISIE, ADRESSE)
        texte = flux.getvalue()
        self.assertIn("connexion affilié refusée", texte)
        self.assertIn("essais épuisés", texte)
        for interdit in ("affilie@example.com", ADRESSE, SAISIE):
            self.assertNotIn(interdit, texte)


class IdentifiantRequeteTests(TestCase):
    def test_chaque_reponse_porte_un_identifiant_propre_repris_dans_les_journaux(self):
        creer_compte(email="direction@example.com", role=DIRECTION)
        with _Capture("axes") as flux:
            reponse = client_workshop().post(
                "/comptes/connexion/", {"username": "direction@example.com", "password": SAISIE}
            )
        identifiant = reponse["X-Request-ID"]
        self.assertRegex(identifiant, r"^[0-9a-f]{32}$")
        self.assertIn(f"[{identifiant}]", flux.getvalue())
        autre = client_beauty().get("/api/app/config", HTTP_X_REQUEST_ID="fourni-par-le-client")
        self.assertTrue(re.fullmatch(r"[0-9a-f]{32}", autre["X-Request-ID"]))  # jamais celui fourni
        self.assertNotEqual(autre["X-Request-ID"], identifiant)

    def test_un_fichier_statique_ne_porte_pas_d_identifiant(self):
        # Aucune trace à corréler ; l'en-tête (48 octets par fichier) faisait dépasser le budget des polices de B01.
        with override_settings(WHITENOISE_USE_FINDERS=True, WHITENOISE_AUTOREFRESH=True):
            reponse = client_beauty().get("/static/css/na.css")
        self.assertEqual(reponse.status_code, 200)
        self.assertNotIn("X-Request-ID", reponse.headers)

    def test_hors_requete_les_journaux_restent_lisibles(self):
        with _Capture("nevarys.essai") as flux:
            logging.getLogger("nevarys.essai").warning("passage de tâches")
        self.assertEqual(flux.getvalue(), "[-] nevarys.essai passage de tâches\n")
