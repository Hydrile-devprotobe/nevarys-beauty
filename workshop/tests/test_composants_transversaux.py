"""Composants transversaux : recherche globale WORKSHOP (T006), périodes prédéfinies (T029/T020), infobulles (T019),
panneau latéral / feuille du bas (T008/T009), toasts et squelettes (T010/T013) branchés sur les gabarits."""

from datetime import date

from django.test import TestCase

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from payments.tests.outils import catalogue, passer_commande
from workshop.analytics import periodes_predefinies


class RechercheGlobaleTests(TestCase):
    def setUp(self):
        self.marche, _z, self.variante = catalogue(stock=3)
        self.commande, _t = passer_commande(self.marche)

    def _nav(self, role, email):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav

    def test_rubriques_selon_les_droits(self):
        ref = self.commande.reference
        direction = self._nav(DIRECTION, "d@nevarys.test")
        page = direction.get(f"/recherche/?q={ref}")
        self.assertContains(page, ref)
        self.assertContains(direction.get("/recherche/?q=SERUM"), "Produits")
        catalogue_nav = self._nav(CATALOGUE, "c@nevarys.test")
        self.assertNotContains(catalogue_nav.get(f"/recherche/?q={ref}"), f">{ref}<")  # pas de droit commandes
        logistique = self._nav(LOGISTIQUE, "l@nevarys.test")
        self.assertNotContains(logistique.get("/recherche/?q=client"), "Clients (CRM)")

    def test_requete_trop_courte_et_recherche_dans_l_entete(self):
        nav = self._nav(DIRECTION, "d2@nevarys.test")
        self.assertContains(nav.get("/recherche/?q=a"), "au moins 2 caractères")
        tableau = nav.get("/")
        # E02-I : la recherche est un vrai formulaire toujours visible, sans panneau ni JavaScript nécessaires
        self.assertContains(tableau, '<form class="nw-recherche" method="get" action="/recherche/" role="search">')
        self.assertContains(tableau, 'id="q-global" name="q" type="search"')
        self.assertEqual(client_workshop().get("/recherche/?q=NV").status_code, 302)  # connexion exigée


class PeriodeEtInfobulleTests(TestCase):
    def test_periodes_predefinies(self):
        presets = dict((libelle, (a, b)) for libelle, a, b in periodes_predefinies(date(2026, 3, 15)))
        self.assertEqual(presets["7 jours"], (date(2026, 3, 9), date(2026, 3, 15)))
        self.assertEqual(presets["Mois en cours"][0], date(2026, 3, 1))
        self.assertEqual(presets["Année en cours"][0], date(2026, 1, 1))

    def test_selecteur_et_infobulles_rendus(self):
        nav = client_workshop()
        connecter(nav, creer_compte(email="d3@nevarys.test", role=DIRECTION))
        page = nav.get("/analytics/")
        self.assertContains(page, "Périodes prédéfinies")
        self.assertContains(page, 'type="date"')
        finance = nav.get("/finance/")
        self.assertContains(finance, 'role="tooltip"')
        self.assertContains(finance, 'aria-describedby="def-ca_net"')


class FeuilleDuBasBeautyTests(TestCase):
    def test_filtres_du_catalogue_en_feuille_du_bas_et_composants_charges(self):
        catalogue(stock=2)
        page = client_beauty().get("/boutique/")
        self.assertContains(page, 'data-nb="filtres"')  # E02-G : déclencheur de Crystal Filters
        self.assertContains(page, 'id="nb-filtres"')
        self.assertContains(page, "js/composants.js")
