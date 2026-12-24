"""E02-H : espace AFFILIER (A01 à A05) — six entrées, états financiers séparés et nommés, seuil de confidentialité, page
publique sans promesse, graphiques exacts, feuilles de style bornées et droits inchangés."""

import gzip
import re
from datetime import timedelta
from html.parser import HTMLParser
from pathlib import Path

from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from accounts.tests.outils import client_beauty
from affiliation import tableau
from affiliation.models import ParametresAffiliation
from commissions import services as ledger
from commissions.models import Commission
from commissions.tests.outils import vente
from core import graphes
from core.tests.test_r2 import alternatives, selecteurs
from retraits import services as retraits
from retraits.tests.outils import preparer

from .outils import MDP, candidat, ouvrir

CSS = Path(__file__).resolve().parents[2] / "static" / "css"
PAGES = {
    "/affilies/espace/": "Pilotage",
    "/affilies/liens/": "Promotion",
    "/affilies/statistiques/": "Performances",
    "/affilies/retraits/": "Finance",
    "/affilies/commissions/": "Finance",
    "/affilies/securite/": "Mon compte",
    "/affilies/securite/double-authentification/": "Mon compte",
    "/affilies/aide/": "Assistance",
}
ENTREES = ["Pilotage", "Promotion", "Performances", "Finance", "Mon compte", "Assistance"]


def connecte(affilie):
    nav = client_beauty()
    nav.post("/affilies/connexion/", {"email": affilie.email, "mot_de_passe": MDP})
    return nav


def menu(page):
    """[(libellé, page courante ?)] du menu latéral."""
    bloc = page.split('id="w-menu"', 1)[1].split("</ul>", 1)[0]
    return [
        (re.sub(r"<small>.*?</small>|<[^>]+>|\s+", " ", li).strip(), 'aria-current="page"' in li)
        for li in re.findall(r"<li>(.*?)</li>", bloc, re.S)
    ]


class Liens(HTMLParser):
    """Relève les liens sans destination et les boutons sans effet."""

    def __init__(self):
        super().__init__()
        self.formulaire, self.inertes = 0, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.formulaire += 1
        if tag == "a" and a.get("href", "#") in ("", "#", None):
            self.inertes.append(self.get_starttag_text())
        if (
            tag == "button"
            and not self.formulaire
            and "disabled" not in a
            and not any(k.startswith("data-") for k in a)
        ):
            self.inertes.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if tag == "form":
            self.formulaire -= 1


@override_settings(NEVARYS_RETRAITS_SIMULATION=True, NEVARYS_COMMISSIONS_AFFILIES_SIMULATION=True)
class EspaceActif(TestCase):
    def setUp(self):
        preparer(self, solde=50000)
        self.nav = connecte(self.a1)

    def ajouter_ventes(self, nombre, *, attente=False):
        """Ventes livrées supplémentaires ; « attente » les laisse dans le délai de validation."""
        for _ in range(nombre):
            commande, _a = vente(self.marche, self.zone, self.a1, sous_total=20000)
            ledger.traiter_commande(commande.pk, maintenant=timezone.now() + timedelta(days=0 if attente else 20))

    def test_six_entrees_exactes_et_page_courante_annoncee(self):
        for url, courante in PAGES.items():
            r = self.nav.get(url)
            self.assertEqual(r.status_code, 200, url)
            entrees = menu(r.content.decode())
            self.assertEqual([n for n, _c in entrees], ENTREES, url)
            self.assertEqual([n for n, c in entrees if c], [courante], url)

    def test_aucun_lien_vide_ni_bouton_inerte(self):
        for url in PAGES:
            releve = Liens()
            releve.feed(self.nav.get(url).content.decode())
            self.assertEqual(releve.inertes, [], url)

    def test_commissions_et_retraits_sur_deux_pages_aux_etats_nommes(self):
        self.ajouter_ventes(5)
        retraits.demander_retrait(self.a1.pk, 5000, "e02h")
        page = self.nav.get("/affilies/retraits/").content.decode()
        for etat in ("Disponible pour un retrait", "En attente de validation", "Réservé", "Versé"):
            self.assertIn(etat, page)
        self.assertIn('href="/affilies/commissions/"', page)
        self.assertIn("SIMULATION", page)
        historique = self.nav.get("/affilies/commissions/").content.decode()
        self.assertIn('href="/affilies/retraits/"', historique)
        self.assertNotIn('name="montant"', historique)  # demander un retrait n'est possible que depuis les retraits

    def test_montants_affiches_egaux_au_ledger(self):
        self.ajouter_ventes(5)
        s = ledger.soldes_affilie(self.a1)
        c = tableau.commissions(self.a1)
        self.assertTrue(c["detail"])
        self.assertEqual(c["soldes"], s)
        page = self.nav.get("/affilies/espace/").content.decode()
        attendu = f"{s['disponible']:,}".replace(",", " ")
        lisible = re.sub(r"[\u00a0\u202f]|&nbsp;", " ", page)
        self.assertIn(attendu, lisible)

    def test_sous_le_seuil_aucun_montant_de_commission(self):
        self.assertEqual(Commission.objects.filter(affilie=self.a1).count(), 1)
        c = tableau.commissions(self.a1)
        self.assertFalse(c["detail"])
        self.assertIsNone(c["soldes"])
        self.assertEqual(tableau.dernieres_commissions(self.a1), [])
        self.assertContains(self.nav.get("/affilies/espace/"), str(tableau.SEUIL_DETAIL))

    def test_evolution_additionne_les_commissions_du_mois(self):
        self.ajouter_ventes(5)
        trace = tableau.evolution_commissions(self.a1, timezone.now() + timedelta(days=1))
        total = sum(Commission.objects.filter(affilie=self.a1).values_list("montant_net", flat=True))
        self.assertEqual(sum(p["valeur"] for p in trace["points"]), total)
        self.assertEqual(len(trace["points"]), tableau.MOIS_AFFICHES)

    @override_settings(NEVARYS_RETRAITS_SIMULATION=False, NEVARYS_COMMISSIONS_AFFILIES_SIMULATION=False)
    def test_commissions_et_retraits_non_actives_le_disent(self):
        from commissions.tests.outils import programme

        programme(False)
        for url in ("/affilies/espace/", "/affilies/retraits/", "/affilies/commissions/"):
            page = self.nav.get(url)
            self.assertRegex(page.content.decode(), r"(pas|non) activé", url)
            self.assertNotContains(page, 'name="montant"')

    def test_recherche_et_filtre_des_produits_a_promouvoir(self):
        page = self.nav.get("/affilies/liens/", {"q": self.variante.produit.nom[:5]})
        self.assertContains(page, self.variante.produit.nom)
        vide = self.nav.get("/affilies/liens/", {"q": "zzzz-introuvable"})
        self.assertEqual(vide.status_code, 200)
        self.assertContains(vide, "Aucun produit")
        for p in ("0", "-1", "99999", "abc", "<script>"):
            r = self.nav.get("/affilies/liens/", {"p": p, "categorie": p, "q": "<script>x</script>"})
            self.assertEqual(r.status_code, 200, p)
            self.assertNotContains(r, "<script>x</script>")

    def test_coordonnees_masquees_et_aucune_donnee_client(self):
        self.ajouter_ventes(5)
        for url in PAGES:
            page = self.nav.get(url).content.decode()
            self.assertNotIn(self.a1.email, page, url)
            self.assertNotIn("+237655000000", page, url)


class EspaceNonActif(TestCase):
    def test_candidat_voit_les_six_entrees_dont_trois_fermees(self):
        ouvrir()
        nav = connecte(candidat())
        page = nav.get("/affilies/espace/").content.decode()
        self.assertEqual([n for n, _c in menu(page)], ENTREES)
        self.assertEqual(page.count("na-menu__ferme"), 3)
        for url in ("/affilies/liens/", "/affilies/statistiques/", "/affilies/retraits/", "/affilies/commissions/"):
            self.assertEqual(nav.get(url).status_code, 302, url)


class PagePublique(TestCase):
    URLS = (
        "/affilies/",
        "/affilies/candidater/",
        "/affilies/connexion/",
        "/affilies/charte/",
        "/affilies/mot-de-passe-oublie/",
    )

    def test_aucune_promesse_de_gain_ni_chiffre_de_la_maquette(self):
        ouvrir()
        page = client_beauty().get("/affilies/").content.decode()
        texte = re.sub(r"<[^>]+>", " ", page)
        for promesse in (r"\d+\s*%", r"48\s*h", "12 000", "2,4 M", "€", "revenus? d", "palier"):
            self.assertNotRegex(texte, promesse)
        self.assertIn("Non activées pendant le pilote", texte)

    def test_la_carte_ouvre_la_session_par_la_vue_de_connexion(self):
        ouvrir()
        a = candidat()
        nav = client_beauty()
        page = nav.get("/affilies/").content.decode()
        self.assertIn('action="/affilies/connexion/"', page)
        self.assertIn("csrfmiddlewaretoken", page)
        self.assertRedirects(
            nav.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP}),
            "/affilies/espace/",
            fetch_redirect_response=False,
        )
        self.assertContains(nav.get("/affilies/"), "Ouvrir mon espace")

    def test_candidatures_fermees_annoncees(self):
        ouvrir(candidatures=False)
        self.assertContains(client_beauty().get("/affilies/"), "Les candidatures ne sont pas ouvertes")
        self.assertNotContains(client_beauty().get("/affilies/candidater/"), 'name="mot_de_passe"')

    def test_pages_sans_lien_vide_et_retour_a_la_boutique(self):
        ouvrir()
        nav = client_beauty()
        for url in self.URLS:
            r = nav.get(url)
            self.assertEqual(r.status_code, 200, url)
            releve = Liens()
            releve.feed(r.content.decode())
            self.assertEqual(releve.inertes, [], url)
            self.assertContains(r, 'href="/boutique/"')
            self.assertContains(r, "noindex")

    def test_liens_actifs_au_plus_vient_des_parametres(self):
        ouvrir(liens_max=7)
        self.assertEqual(ParametresAffiliation.courants().liens_max, 7)
        self.assertContains(client_beauty().get("/affilies/"), "<b>7</b>")


class Graphes(SimpleTestCase):
    def test_echelle_ronde_au_dessus_du_maximum(self):
        for maximum in (0, 1, 7, 99, 101, 94600, 1_000_001):
            traits = graphes.echelle(maximum)
            self.assertGreaterEqual(traits[-1], maximum)
            self.assertEqual(traits[0], 0)
            self.assertEqual(len({b - a for a, b in zip(traits, traits[1:], strict=False)}), 0 if not maximum else 1)

    def test_courbe_vide_plate_ou_a_un_seul_point(self):
        self.assertEqual(len(graphes.courbe([("a", 0), ("b", 0)])["points"]), 2)
        self.assertEqual(len(graphes.courbe([("a", 3)])["points"]), 1)

    def test_anneau_parts_exactes_et_jamais_de_division_par_zero(self):
        a = graphes.anneau([("x", 1), ("y", 3), ("z", 0)])
        self.assertEqual(a["total"], 4)
        self.assertEqual([p["pourcent"] for p in a["parts"]], [25, 75, 0])
        vide = graphes.anneau([("x", 0)])
        self.assertEqual(vide["total"], 0)


class FeuillesBornees(SimpleTestCase):
    """Même contrat que core.tests.test_r2 pour les feuilles créées en E02-H."""

    FEUILLES = ("nv-espaces.css", "na.css", "na-pub.css")
    PREFIXES = (".nv-", "body.nv-espace", ".na-", ".na ", ".na>", ".na.", "body.na-pub", "from", "to")

    def test_selecteurs_bornes_a_l_espace(self):
        for nom in self.FEUILLES:
            hors = []
            for s in selecteurs((CSS / nom).read_text("utf-8")):
                tete = re.match(r":is\(([^()]*)\)", s)
                if not all(x.startswith(self.PREFIXES) for x in (alternatives(tete[1]) if tete else [s])):
                    hors.append(s)
            self.assertEqual(hors, [], nom)

    def test_ressources_locales_jetons_seulement(self):
        for nom in self.FEUILLES:
            css = re.sub(r"/\*.*?\*/", "", (CSS / nom).read_text("utf-8"), flags=re.S)
            sans_masque = re.sub(r'url\("data:image/svg\+xml,[^"]*"\)', "", css)
            self.assertNotRegex(sans_masque, r"@import|https?://", nom)
            self.assertNotRegex(
                sans_masque, r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", f"{nom} : aucune couleur littérale"
            )
            self.assertNotIn("!important", css, nom)
            for url in re.findall(r"url\(([^)#]+)\)", sans_masque):
                cible = url.strip("\"'")
                self.assertRegex(cible, r"^\.\./(fonts|img|v3)/", nom)
                self.assertTrue((CSS / cible).resolve().exists(), cible)

    def test_budget_par_page(self):
        commun = ("nv-jetons.css", "nevarys.css", "nv-composants.css", "nv-espaces.css")
        for propre in ("na.css", "na-pub.css"):
            poids = sum(len(gzip.compress((CSS / n).read_bytes(), 9)) for n in (*commun, propre))
            self.assertLessEqual(poids, 35 * 1024, f"{propre} : {poids} o")
