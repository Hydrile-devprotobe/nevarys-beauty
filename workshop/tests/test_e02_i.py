"""E02-I : écrans W01 à W08 — niveaux de présentation sans effet sur les droits, panneau FORTRESS réservé, protections
relues et non supposées, graphiques exacts, feuilles de style bornées et budget tenu."""

import gzip
import re
from pathlib import Path

from django.contrib.auth.models import Permission
from django.db import connection
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase, override_settings

from accounts.models import Invitation
from accounts.roles import ADMINISTRATION, CATALOGUE, DIRECTION, FINANCE, LOGISTIQUE, NOMS
from accounts.tests.outils import client_workshop, connecter, creer_compte
from core import graphes
from core.stockage import alleger
from core.tests.test_r2 import alternatives, borne, selecteurs
from workshop import pilotage_equipe
from workshop.indicateurs import indicateur

from .test_menu_regroupe import liens_menu

CSS = Path(__file__).resolve().parents[2] / "static" / "css"
CHEMINS = ("/", "/catalogue/", "/stock/", "/commandes/", "/campagnes/", "/finance/", "/affilies/", "/securite/")


def ouvrir_session(role, email=None):
    nav = client_workshop()
    user = creer_compte(email=email or f"{role[:4].lower()}@nevarys.test", role=role)
    connecter(nav, user)
    return nav, user


class NiveauxDePresentation(TestCase):
    def test_trois_niveaux_poses_sur_la_page(self):
        nav, _u = ouvrir_session(DIRECTION)
        self.assertContains(nav.get("/"), 'data-nv-densite="pro"')
        for choix, niveau in (("quotidien", "quotidien"), ("compacte", "expert"), ("confortable", "pro")):
            nav.post("/reglages/affichage/", {"densite": choix})
            self.assertContains(nav.get("/"), f'data-nv-densite="{niveau}"')
            self.assertRegex(
                nav.get("/reglages/affichage/").content.decode(),
                rf'value="{choix}"[^>]* checked|checked[^>]* value="{choix}"',
            )

    def test_aucun_effet_sur_les_droits_ni_sur_le_menu(self):
        for role in (DIRECTION, CATALOGUE, LOGISTIQUE, FINANCE):
            nav, user = ouvrir_session(role)
            permissions = user.get_all_permissions()
            etats = []
            for choix in ("confortable", "quotidien", "compacte"):
                nav.post("/reglages/affichage/", {"densite": choix})
                codes = [nav.get(c).status_code for c in CHEMINS]
                etats.append((codes, liens_menu(nav.get("/").content.decode())))
            self.assertEqual(etats[0], etats[1], role)
            self.assertEqual(etats[0], etats[2], role)
            self.assertEqual(type(user).objects.get(pk=user.pk).get_all_permissions(), permissions)

    def test_temoin_signe_propre_au_compte(self):
        nav, _u = ouvrir_session(DIRECTION)
        nav.post("/reglages/affichage/", {"densite": "quotidien"})
        temoin = nav.cookies["nw_niveau"]
        self.assertTrue(temoin["httponly"])
        self.assertEqual(temoin["samesite"], "Lax")
        autre, _a = ouvrir_session(CATALOGUE)
        autre.cookies["nw_niveau"] = temoin.value  # témoin d'un autre compte
        self.assertContains(autre.get("/"), 'data-nv-densite="pro"')
        autre.cookies["nw_niveau"] = "quotidien:faux"
        self.assertContains(autre.get("/"), 'data-nv-densite="pro"')


class PanneauFortress(TestCase):
    PANNEAU = 'id="t-niveau"'

    def test_visible_avec_la_permission_seulement(self):
        for role in (DIRECTION, ADMINISTRATION):
            nav, _u = ouvrir_session(role)
            for chemin in ("/securite/", "/reglages/"):
                self.assertContains(nav.get(chemin), self.PANNEAU)
        nav, user = ouvrir_session(LOGISTIQUE)
        user.user_permissions.add(*Permission.objects.filter(codename__in=["gerer_equipe", "gerer_reglages"]))
        for chemin in ("/securite/", "/reglages/"):
            page = nav.get(chemin)
            self.assertEqual(page.status_code, 200)
            self.assertNotContains(page, self.PANNEAU)
            self.assertNotContains(page, "nw-garanties")
            self.assertNotContains(page, 'href="/supervision/"')

    def test_protections_relues_et_non_supposees(self):
        creer_compte(email="avec@nevarys.test", role=DIRECTION)
        etat = {c["libelle"]: c["ok"] for c in pilotage_equipe.protections()["controles"]}
        self.assertTrue(etat["Journal d’audit"])
        self.assertTrue(etat["Hôte isolé"])
        with override_settings(SECURE_SSL_REDIRECT=False, SESSION_COOKIE_SECURE=False):
            faible = pilotage_equipe.protections()
        self.assertEqual({c["libelle"]: c["ok"] for c in faible["controles"]}["Accès chiffré"], False)
        self.assertEqual(faible["etat"][0], "attente")
        with override_settings(SECURE_SSL_REDIRECT=True, SESSION_COOKIE_SECURE=True, NEVARYS_MFA_OBLIGATOIRE=True):
            self.assertEqual(pilotage_equipe.protections()["pourcent"], 100)
            creer_compte(email="sans@nevarys.test", role=LOGISTIQUE, mfa=False)
            self.assertEqual(pilotage_equipe.protections()["ok"], 4)  # un compte sans second facteur se voit

    def test_journal_desarme_signale(self):
        with connection.cursor() as c:
            c.execute("ALTER TABLE operations_auditevent DISABLE TRIGGER operations_audit_append_only")
        etat = {c["libelle"]: c["ok"] for c in pilotage_equipe.protections()["controles"]}
        self.assertFalse(etat["Journal d’audit"])


class AdministrationHub(TestCase):
    def setUp(self):
        self.nav, self.direction = ouvrir_session(DIRECTION)
        self.vendeur = creer_compte(email="compta@nevarys.test", role=FINANCE, mfa=False)

    def test_filtres_et_recherche(self):
        self.assertContains(self.nav.get("/securite/?role=Finance"), "compta@nevarys.test")
        self.assertNotContains(self.nav.get("/securite/?role=Logistique"), "compta@nevarys.test")
        self.assertContains(self.nav.get("/securite/?facteur=sans"), "compta@nevarys.test")
        self.assertNotContains(self.nav.get("/securite/?facteur=avec"), "compta@nevarys.test")
        self.assertContains(self.nav.get("/securite/?q=COMPTA"), "compta@nevarys.test")
        self.assertContains(self.nav.get("/securite/?q=inconnu"), "Aucun compte ne correspond")

    def test_gestion_ouverte_sur_demande_et_jamais_pour_soi(self):
        action = f'action="/securite/{self.vendeur.pk}/membre/"'
        self.assertNotContains(self.nav.get("/securite/"), action)
        page = self.nav.get(f"/securite/?compte={self.vendeur.pk}")
        self.assertContains(page, action)
        self.assertContains(page, "data-confirmer-danger")
        soi = self.nav.get(f"/securite/?compte={self.direction.pk}")
        self.assertNotContains(soi, f'action="/securite/{self.direction.pk}/membre/"')
        self.assertEqual(self.nav.get("/securite/?compte=abc").status_code, 200)

    def test_invitation_visible_et_revocable(self):
        self.nav.post("/securite/inviter/", {"email": "nouvelle@nevarys.test", "roles": [LOGISTIQUE]})
        invitation = Invitation.objects.get(email="nouvelle@nevarys.test")
        self.assertContains(self.nav.get("/securite/"), f"/securite/invitations/{invitation.pk}/revoquer/")

    def test_matrice_complete(self):
        page = self.nav.get("/securite/").content.decode()
        matrice = page[page.index('id="t-permissions"') :]
        for nom in NOMS:
            self.assertIn(nom.replace("'", "&#x27;"), matrice)


class PasserelleDeConnexion(TestCase):
    def test_deux_etapes_annoncees_sans_promesse_d_appareil_memorise(self):
        page = client_workshop().get("/comptes/connexion/").content.decode()
        self.assertEqual(page.count("<h1"), 1)
        self.assertIn("sans appareil mémorisé", page)
        self.assertNotIn("Se souvenir", page)
        self.assertEqual(page.count('type="password"'), 1)
        self.assertIn("Après 5 échecs, la connexion est suspendue 15 minutes", page)


class Barres(SimpleTestCase):
    def test_hauteurs_proportionnelles_et_total(self):
        g = graphes.barres([("lun.", 10), ("mar.", 5), ("mer.", 0)])
        self.assertEqual(g["total"], 15)
        base = float(g["traits"][0]["y"])
        hauteurs = [base - float(b["y"]) for b in g["barres"]]
        self.assertAlmostEqual(hauteurs[0], 2 * hauteurs[1], delta=0.3)
        self.assertEqual(hauteurs[2], 0)
        self.assertEqual(g["barres"][2]["barre"], "")  # une valeur nulle ne dessine rien

    def test_sans_donnee(self):
        self.assertEqual(graphes.barres([("lun.", 0)])["total"], 0)


class GrandsNombres(SimpleTestCase):
    def rendre(self, valeur):
        kpi = indicateur("Chiffre d’affaires", valeur, "e-pieces", "or", unite="FCFA")
        return render_to_string("workshop/nw/indicateurs.html", {"kpis": [kpi]})

    def test_corps_reduit_des_neuf_chiffres(self):
        """Un montant ne doit jamais être coupé ; en dessous, le corps de la maquette est conservé."""
        for valeur, reduit in ((99_999_999, False), (100_000_000, True), (-9_999_999, False), (-10_000_000, True)):
            page = self.rendre(valeur)
            self.assertEqual("nw-kpi__long" in page, reduit, valeur)
            self.assertInHTML("<small>FCFA</small>", page)
            self.assertEqual(page.count("<span"), page.count("</span>"))


class FeuillesBornees(SimpleTestCase):
    ECRANS = (
        "nw-w02.css",
        "nw-w03.css",
        "nw-w04.css",
        "nw-w05.css",
        "nw-w06.css",
        "nw-w07.css",
        "nw-w08.css",
        "nw-a06.css",
    )
    FEUILLES = ("nw.css", "nw-ecrans.css", "nw-acces.css", *ECRANS)

    def test_selecteurs_bornes(self):
        autres = ("[data-nv-densite", "[data-choisi", ".infobulle")
        for nom in self.FEUILLES:
            hors = [
                s
                for s in selecteurs((CSS / nom).read_text("utf-8"))
                if not borne(s) and not all(x.startswith((".nw", *autres)) for x in alternatives(s))
            ]
            self.assertEqual(hors, [], nom)

    def test_ressources_locales_jetons_seulement(self):
        for nom in self.FEUILLES:
            css = re.sub(r"/\*.*?\*/", "", (CSS / nom).read_text("utf-8"), flags=re.S)
            self.assertNotRegex(css, r"@import|https?://", nom)
            self.assertNotRegex(css, r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", f"{nom} : aucune couleur littérale")
            for url in re.findall(r"url\(([^)#]+)\)", css):
                cible = url.strip("\"'")
                self.assertRegex(cible, r"^\.\./(fonts|img|v3)/", nom)
                self.assertTrue((CSS / cible).resolve().exists(), cible)

    def test_budget_par_page(self):
        """Poids réellement transféré : feuille allégée par core.stockage, compressée, avec ses en-têtes de réponse
        (480 octets par fichier, mesurés dans le navigateur)."""
        commun = ("nv-jetons.css", "nevarys.css", "nv-composants.css")
        for propre in (
            *(("nv-espaces.css", "nw.css", "nw-ecrans.css", propre) for propre in self.ECRANS),
            ("nevarys-atelier.css", "nv-espaces.css", "nw.css"),
            ("nv-polices.css", "nw-acces.css"),
        ):
            poids = sum(
                480 + len(gzip.compress(alleger((CSS / n).read_text("utf-8")).encode(), 9)) for n in (*commun, *propre)
            )
            self.assertLessEqual(poids, 35 * 1024, f"{propre} : {poids} o")


class PagesHistoriques(TestCase):
    """Défauts relevés par le parcours des 160 pages atteignables."""

    def test_une_liste_a_choix_multiple_porte_une_etiquette(self):
        nav, _u = ouvrir_session(DIRECTION)
        self.assertContains(nav.get("/promotions/nouvelle/"), '<label for="id_produits">')
