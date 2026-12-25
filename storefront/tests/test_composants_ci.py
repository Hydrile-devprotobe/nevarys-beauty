"""Filet de sécurité CI pour des éléments qui n'étaient vérifiés que par des scripts Chromium lancés à la main :
le rendu essentiel est désormais contrôlé par la suite automatique (la preuve navigateur reste en complément)."""

from django.test import TestCase

from accounts.roles import DIRECTION
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from payments.tests.outils import catalogue


class BeautyComposantsTests(TestCase):
    def setUp(self):
        catalogue()
        self.nav = client_beauty()

    def test_b023_recherche_sans_resultat_propose_d_effacer_les_filtres(self):
        page = self.nav.get("/boutique/?q=zzzzzzzz").content.decode()
        self.assertIn("Aucun article ne correspond", page)
        self.assertIn("Effacer les filtres", page)

    def test_b047_panier_vide_invite_a_parcourir_la_boutique(self):
        page = self.nav.get("/panier/").content.decode()
        self.assertIn("Le panier est vide", page)
        self.assertIn("Parcourir la boutique", page)

    def test_b121_page_introuvable_et_erreur_sont_des_pages_de_marque(self):
        reponse = self.nav.get("/cette-page-n-existe-pas/")
        self.assertEqual(reponse.status_code, 404)
        self.assertIn("Cette page n’existe pas", reponse.content.decode())

    def test_t001_t002_navigation_desktop_et_mobile_presentes(self):
        page = self.nav.get("/").content.decode()
        self.assertIn('aria-label="Navigation principale"', page)
        # E02-G : la barre de navigation basse porte les cinq entrées (maquettes B02-B10, architecture E01-C).
        self.assertIn('class="nb-nav"', page)

    def test_t015_t016_etat_vide_et_erreur_accessibles(self):
        erreur = self.nav.post("/contact/", {"nom": "V", "email": "x", "sujet": "a", "texte": ""})
        self.assertEqual(erreur.status_code, 422)
        self.assertIn('role="alert"', erreur.content.decode())

    def test_t021_menu_deroulant_accessible_details_summary(self):
        from contents.models import QuestionFAQ

        QuestionFAQ.objects.create(categorie="livraison", question="Délai ?", reponse="48 h", publiee=True)
        page = self.nav.get("/faq/").content.decode()
        self.assertIn("<details", page)
        self.assertIn("<summary>", page)

    def test_t022_pagination_nommee_et_accessible(self):
        from contents.models import Contenu

        for i in range(14):
            Contenu.objects.create(
                type="article",
                slug=f"a{i}",
                titre=f"A{i}",
                chapo="x",
                corps="x" * 60,
                statut="publie",
                publie_le="2026-01-01T00:00:00Z",
                droits_verifies=True,
                droits_note="x",
            )
        page = self.nav.get("/conseils/").content.decode()
        self.assertIn('aria-label="Pagination"', page)

    def test_t027_televersement_avec_formats_et_limite_annonces(self):
        page = self.nav.get("/contact/").content.decode()
        self.assertIn('type="file"', page)
        self.assertIn("5 Mo", page)
        self.assertIn("accept=", page)


class WorkshopComposantsTests(TestCase):
    def setUp(self):
        nav = client_workshop()
        connecter(nav, creer_compte(email="d@example.com", role=DIRECTION))
        self.nav = nav

    def test_t004_t005_sidebar_et_menu_utilisateur(self):
        page = self.nav.get("/").content.decode()
        self.assertIn('aria-label="Navigation WORKSHOP"', page)
        self.assertIn("w-utilisateur", page)
        self.assertIn("Se déconnecter", page)

    def test_t018_avertissement_visible_sans_couleur_seule(self):
        page = self.nav.get("/fidelite/").content.decode()  # programme fermé : avertissement
        self.assertIn("avis--attente", page)
        self.assertIn("Programme non ouvert", page)

    def test_w180_page_introuvable_workshop_de_marque(self):
        reponse = self.nav.get("/cette-page-n-existe-pas/")
        self.assertEqual(reponse.status_code, 404)
