"""Menu WORKSHOP (LOT 03) : 7 rubriques métier, onglets, « À traiter », accueil opérationnel, droits inchangés."""

import re

from django.test import TestCase

from accounts.roles import AFFILIE, CATALOGUE, DIRECTION, FINANCE, LECTURE, LOGISTIQUE, VENTES
from accounts.tests.outils import client_workshop, connecter, creer_compte
from orders.models import DemandeSAV
from payments.tests.outils import catalogue, passer_commande, prestataire_repond
from workshop.menu import ENTREE_DE, HORS_MENU, MENU
from workshop.sections import SECTIONS


def liens_menu(html):
    menu = html[html.index('id="w-menu"') : html.index("</nav>", html.index('id="w-menu"'))]
    return re.findall(r'<a href="([^"]+)"', menu)


class Structure(TestCase):
    def test_sept_rubriques_et_chaque_section_rangee_une_seule_fois(self):
        self.assertEqual(
            [g.cle for g in MENU],
            ["accueil", "produits_stocks", "commandes_clients", "finance", "affilies", "equipe", "parametres"],
        )
        cles = [c for g in MENU for e in g.entrees for c, _t in e.onglets]
        self.assertEqual(len(cles), len(set(cles)), "une section dans deux entrées")
        manquantes = {s.cle for s in SECTIONS} - set(cles) - HORS_MENU
        self.assertEqual(manquantes, set(), "section existante absente du menu")
        # LOT 05 : + « Commissions (simulation) » ; LOT 06 : + « Retraits (simulation) », dans la rubrique Finance
        # existante (toujours 7 rubriques).
        self.assertEqual(sum(len(g.entrees) for g in MENU), 29)
        self.assertEqual(ENTREE_DE["finance_versements"].cle, "finance")


class Menu(TestCase):
    def _nav(self, role, email):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav

    def test_direction_un_menu_court_et_regroupe(self):
        page = self._nav(DIRECTION, "md@nevarys.test").get("/").content.decode()
        self.assertEqual(page.count('class="nw-groupe"'), 7)  # V03 : classe renommée, mêmes sept rubriques
        liens = liens_menu(page)
        self.assertLessEqual(len(liens), 31)  # accueil + 29 entrées (LOT 06) + administration avancée (78 avant LOT 02)
        self.assertIn("Vos espaces", page)
        self.assertIn('href="/profil/"', page)  # profil dans l'en-tête
        self.assertNotIn(">Mon profil</a>", page)

    def test_chaque_role_ne_voit_que_ses_groupes_et_l_adresse_directe_reste_protegee(self):
        logistique = self._nav(LOGISTIQUE, "ml@nevarys.test")
        page = logistique.get("/").content.decode()
        self.assertNotIn('data-groupe="finance"', page)
        self.assertNotIn('data-groupe="equipe"', page)
        self.assertNotIn('href="/clients/"', page)
        self.assertIn('data-groupe="commandes_clients"', page)
        self.assertIn('data-groupe="produits_stocks"', page)
        self.assertIn('href="/livraisons/"', page)
        self.assertEqual(logistique.get("/finance/").status_code, 403)
        self.assertEqual(logistique.get("/finance/encaissements/").status_code, 403)
        catalogue_nav = self._nav(CATALOGUE, "mc@nevarys.test")
        page = catalogue_nav.get("/").content.decode()
        self.assertIn('data-groupe="produits_stocks"', page)
        self.assertNotIn('data-groupe="parametres"', page)
        self.assertEqual(catalogue_nav.get("/livraisons/").status_code, 403)
        self.assertEqual(catalogue_nav.get("/centre-appels/").status_code, 403)

    def test_rubriques_des_nouveaux_roles_et_adresses_directes(self):
        ventes = self._nav(VENTES, "mv@nevarys.test")
        page = ventes.get("/").content.decode()
        self.assertIn('href="/centre-appels/"', page)
        self.assertNotIn('data-groupe="finance"', page)
        for url in ("/finance/", "/finance/encaissements/", "/securite/", "/reglages/", "/livraisons/"):
            self.assertEqual(ventes.get(url).status_code, 403, url)
        finance = self._nav(FINANCE, "mf@nevarys.test")
        page = finance.get("/").content.decode()
        self.assertIn('data-groupe="finance"', page)
        self.assertNotIn('href="/centre-appels/"', page)
        self.assertEqual(finance.get("/finance/encaissements/").status_code, 200)
        for url in ("/centre-appels/", "/livraisons/", "/securite/", "/catalogue/"):
            self.assertEqual(finance.get(url).status_code, 403, url)
        lecture = self._nav(LECTURE, "mlec@nevarys.test")
        self.assertEqual(lecture.get("/").status_code, 200)
        for url in ("/centre-appels/", "/securite/", "/reglages/"):
            self.assertEqual(lecture.get(url).status_code, 403, url)

    def test_affilies_reserve_sans_acces_workshop_pour_un_affilie(self):
        page = self._nav(DIRECTION, "maf@nevarys.test").get("/").content.decode()
        self.assertIn('data-groupe="affilies"', page)
        from django.contrib.auth.models import Group

        Group.objects.get_or_create(name=AFFILIE)
        affilie = creer_compte(email="aff@nevarys.test", role=AFFILIE)
        nav = client_workshop()
        nav.force_login(affilie)
        self.assertNotEqual(nav.get("/").status_code, 200)

    def test_onglets_de_l_entree_courante_et_entree_active(self):
        nav = self._nav(DIRECTION, "mo@nevarys.test")
        page = nav.get("/finance/versements/").content.decode()
        self.assertIn('class="onglets w-sections"', page)
        bloc = page[page.index("w-sections") : page.index("</nav>", page.index("w-sections"))]
        self.assertIn("Rapprochement", bloc)
        self.assertRegex(bloc, r'href="/finance/versements/" aria-current="page"')
        # E02-I : comme sur la maquette, la rubrique courante est signalée (doré, aria-current) sans être dépliée
        self.assertRegex(
            page, r'data-groupe="finance"[^>]* data-courant>\s*<summary class="nw-item" aria-current="true">'
        )
        self.assertEqual(page.count(" data-courant>"), 1)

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


class Accueil(TestCase):
    def test_actions_rapides_et_panneau_du_jour_selon_le_role(self):
        nav = client_workshop()
        connecter(nav, creer_compte(email="acv@nevarys.test", role=VENTES))
        page = nav.get("/").content.decode()
        self.assertIn('aria-label="Actions rapides"', page)
        self.assertIn("Appeler le prochain client", page)
        self.assertIn("Réservations à rappeler", page)
        self.assertNotIn("Anomalies de paiement", page)
        nav = client_workshop()
        connecter(nav, creer_compte(email="acf@nevarys.test", role=FINANCE))
        page = nav.get("/").content.decode()
        self.assertIn("Anomalies de paiement", page)
        self.assertNotIn("Appeler le prochain client", page)
