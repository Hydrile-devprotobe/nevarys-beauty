"""Refonte du menu WORKSHOP : 8 groupes métier, onglets, « À traiter », droits inchangés."""

import re

from django.test import TestCase

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_workshop, connecter, creer_compte
from orders.models import DemandeSAV
from payments.tests.outils import catalogue, passer_commande, prestataire_repond
from workshop.menu import ENTREE_DE, HORS_MENU, MENU
from workshop.sections import SECTIONS


def liens_menu(html):
    menu = html[html.index('id="w-menu"') : html.index("</nav>", html.index('id="w-menu"'))]
    return re.findall(r'<a href="([^"]+)"', menu)


class Structure(TestCase):
    def test_huit_groupes_et_chaque_section_rangee_une_seule_fois(self):
        self.assertEqual(
            [g.cle for g in MENU],
            ["ventes", "service", "catalogue", "stock", "marketing", "fidelite", "pilotage", "administration"],
        )
        cles = [c for g in MENU for e in g.entrees for c, _t in e.onglets]
        self.assertEqual(len(cles), len(set(cles)), "une section dans deux entrées")
        manquantes = {s.cle for s in SECTIONS} - set(cles) - HORS_MENU
        self.assertEqual(manquantes, set(), "section existante absente du menu")
        self.assertEqual(sum(len(g.entrees) for g in MENU), 23)
        self.assertEqual(ENTREE_DE["finance_versements"].cle, "finance")


class Menu(TestCase):
    def _nav(self, role, email):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav

    def test_direction_un_menu_court_et_regroupe(self):
        page = self._nav(DIRECTION, "md@nevarys.test").get("/").content.decode()
        self.assertEqual(page.count('class="w-groupe"'), 8)
        liens = liens_menu(page)
        self.assertLessEqual(len(liens), 25)  # accueil + 23 entrées + administration avancée (contre 78 avant)
        self.assertIn("Vos espaces", page)
        self.assertIn('href="/profil/"', page)  # profil dans l'en-tête
        self.assertNotIn(">Mon profil</a>", page)

    def test_chaque_role_ne_voit_que_ses_groupes_et_l_adresse_directe_reste_protegee(self):
        logistique = self._nav(LOGISTIQUE, "ml@nevarys.test")
        page = logistique.get("/").content.decode()
        self.assertNotIn('data-groupe="pilotage"', page)
        self.assertNotIn('data-groupe="fidelite"', page)
        self.assertNotIn('href="/clients/"', page)
        self.assertIn('data-groupe="ventes"', page)
        self.assertIn('data-groupe="stock"', page)
        self.assertEqual(logistique.get("/finance/").status_code, 403)
        catalogue_nav = self._nav(CATALOGUE, "mc@nevarys.test")
        page = catalogue_nav.get("/").content.decode()
        self.assertIn('data-groupe="catalogue"', page)
        self.assertIn('data-groupe="marketing"', page)
        self.assertNotIn('data-groupe="administration"', page)

    def test_onglets_de_l_entree_courante_et_entree_active(self):
        nav = self._nav(DIRECTION, "mo@nevarys.test")
        page = nav.get("/finance/versements/").content.decode()
        self.assertIn('class="onglets w-sections"', page)
        bloc = page[page.index("w-sections") : page.index("</nav>", page.index("w-sections"))]
        self.assertIn("Rapprochement", bloc)
        self.assertRegex(bloc, r'href="/finance/versements/" aria-current="page"')
        self.assertIn('data-groupe="pilotage" open', page)
        self.assertNotIn('data-groupe="marketing" open', page)  # Direction : seul le groupe courant ouvert

    def test_a_traiter_avec_compteurs_selon_les_droits(self):
        marche, _z, _v = catalogue(stock=5)
        commande, tentative = passer_commande(marche)
        prestataire_repond(tentative, "complete")
        DemandeSAV.objects.create(numero="SAV-M1", commande=commande, type="autre", message="x")
        page = self._nav(DIRECTION, "mt@nevarys.test").get("/").content.decode()
        self.assertIn("data-a-traiter", page)
        self.assertIn("1 demande SAV ouverte", page)
        self.assertIn("1 commande à préparer", page)
        self.assertRegex(page, r'SAV et retours<span class="compteur">')
        page = self._nav(CATALOGUE, "mt2@nevarys.test").get("/").content.decode()
        self.assertNotIn("demande SAV ouverte", page)
        self.assertIn("Rien en attente", page)
