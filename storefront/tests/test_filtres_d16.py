"""D16 — marques, familles olfactives, filtres avancés, meilleures ventes (B016, B019, B022)."""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.roles import CATALOGUE, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from catalog import publication
from catalog.models import Famille, FamilleOlfactive, Marque, Produit
from catalog.tests.fabriques import marche_cm, produit_complet, zone
from operations.models import AuditEvent
from orders.models import Commande
from payments.tests.outils import passer_commande


def _lien(html, slug):
    return f'href="/produit/{slug}/"' in html


class FiltresBoutiqueTests(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        zone(self.marche)
        self.m1, self.m2 = (
            Marque.objects.create(nom="Maison A", slug="maison-a"),
            Marque.objects.create(nom="Maison B", slug="maison-b"),
        )
        self.f1, self.f2 = (
            FamilleOlfactive.objects.create(nom="Boisée", slug="boisee"),
            FamilleOlfactive.objects.create(nom="Florale", slug="florale"),
        )
        specs = [
            ("parfum-a", "PA-1", 10000, self.m1, self.f1),
            ("parfum-b", "PB-1", 30000, self.m2, self.f2),
            ("parfum-c", "PC-1", 20000, self.m1, self.f2),
            ("sans-marque", "SM-1", 5000, None, None),
        ]
        for slug, sku, prix, marque, famille in specs:
            produit = produit_complet(slug=slug, sku=sku, montant=prix, famille=Famille.PARFUM)
            Produit.objects.filter(pk=produit.pk).update(marque=marque, famille_olfactive=famille)
            publication.publier(produit, None)
        self.nav = client_beauty()

    def liste(self, requete=""):
        return self.nav.get("/boutique/" + requete).content.decode()

    def test_filtre_par_marque(self):
        html = self.liste("?marque=maison-a")
        self.assertTrue(_lien(html, "parfum-a") and _lien(html, "parfum-c"))
        self.assertFalse(_lien(html, "parfum-b") or _lien(html, "sans-marque"))

    def test_filtre_par_famille_olfactive(self):
        html = self.liste("?famille=florale")
        self.assertTrue(_lien(html, "parfum-b") and _lien(html, "parfum-c"))
        self.assertFalse(_lien(html, "parfum-a"))

    def test_filtres_combines_et_prix(self):
        html = self.liste("?marque=maison-a&famille=florale")
        self.assertTrue(_lien(html, "parfum-c"))
        self.assertFalse(_lien(html, "parfum-a") or _lien(html, "parfum-b"))
        html = self.liste("?prix_min=15000&prix_max=25000")
        self.assertTrue(_lien(html, "parfum-c"))
        self.assertFalse(_lien(html, "parfum-a") or _lien(html, "parfum-b"))

    def test_bornes_inversees_corrigees_et_valeurs_absurdes_ignorees(self):
        self.assertTrue(_lien(self.liste("?prix_min=25000&prix_max=15000"), "parfum-c"))
        html = self.liste("?prix_min=abc&prix_max=-4&marque=inconnue&famille=../x")
        self.assertTrue(_lien(html, "parfum-a") and _lien(html, "sans-marque"))

    def test_selecteurs_listent_seulement_marques_et_familles_utiles_et_actives(self):
        Marque.objects.create(nom="Sans produit", slug="sans-produit")
        self.m2.actif = False
        self.m2.save()
        html = self.liste()
        self.assertIn("Maison A", html)
        self.assertNotIn("Maison B", html)  # masquée
        self.assertNotIn("Sans produit", html)  # aucun produit vendu
        self.assertIn('id="f-famille"', html)

    def test_aucun_selecteur_sans_referentiel(self):
        Produit.objects.update(marque=None, famille_olfactive=None)
        html = self.liste()
        self.assertNotIn('id="f-marque"', html)
        self.assertNotIn('id="f-famille"', html)

    def test_page_filtree_non_indexee(self):
        self.assertIn('content="noindex, follow"', self.liste("?marque=maison-a"))

    def test_fiche_affiche_marque_et_famille(self):
        html = self.nav.get("/produit/parfum-a/").content.decode()
        self.assertIn("Maison A", html)
        self.assertIn("Boisée", html)
        self.assertIn("/boutique/?famille=boisee", html)

    def test_produit_brouillon_jamais_expose_par_un_filtre(self):
        produit_complet(slug="brouillon", sku="BR-1", famille=Famille.PARFUM)
        Produit.objects.filter(slug="brouillon").update(marque=self.m1)
        self.assertFalse(_lien(self.liste("?marque=maison-a"), "brouillon"))


class MeilleuresVentesTests(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        z = zone(self.marche, slug="douala-pilote")
        z.quartiers = ["Akwa", "Bonapriso"]
        z.save()
        for slug, sku in (("alpha", "AL-1"), ("beta", "BE-1"), ("gamma", "GA-1")):
            publication.publier(produit_complet(slug=slug, sku=sku, stock=50), None)

    def vendre(self, sku, quantite, statut="paye", il_y_a=1):
        commande, _t = passer_commande(self.marche, sku=sku, quantite=quantite, initier=False)
        Commande.objects.filter(pk=commande.pk).update(
            statut_paiement=statut, paye_le=timezone.now() - timedelta(days=il_y_a)
        )

    def ordre(self, requete="?tri=meilleures-ventes"):
        html = client_beauty().get("/boutique/" + requete).content.decode()
        return sorted(("alpha", "beta", "gamma"), key=lambda s: html.index(f'href="/produit/{s}/"'))

    def test_classement_par_quantites_payees(self):
        self.vendre("BE-1", 3)
        self.vendre("GA-1", 1)
        self.vendre("GA-1", 1)
        self.assertEqual(self.ordre(), ["beta", "gamma", "alpha"])

    def test_commandes_non_payees_ignorees(self):
        self.vendre("AL-1", 5, statut="en_attente")
        self.vendre("BE-1", 1)
        self.assertEqual(self.ordre()[0], "beta")

    def test_periode_de_30_jours_par_defaut_et_configurable(self):
        self.vendre("AL-1", 5, il_y_a=40)
        self.vendre("BE-1", 1, il_y_a=2)
        self.assertEqual(self.ordre()[0], "beta")  # la vente de 40 jours est hors période
        self.marche.meilleures_ventes_jours = 60
        self.marche.save()
        self.assertEqual(self.ordre()[0], "alpha")

    def test_regle_de_calcul_affichee(self):
        html = client_beauty().get("/boutique/?tri=meilleures-ventes").content.decode()
        self.assertIn("30 derniers jours", html)
        self.assertIn("commandes payées uniquement", html)

    def test_aucune_vente_ordre_stable_sans_erreur(self):
        self.assertEqual(client_beauty().get("/boutique/?tri=meilleures-ventes").status_code, 200)


class ReferentielsWorkshopTests(TestCase):
    def setUp(self):
        zone(marche_cm())

    def connecte(self, role, email):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav

    def test_catalogue_cree_modifie_masque_et_audit(self):
        nav = self.connecte(CATALOGUE, "c@nevarys.test")
        self.assertContains(nav.get("/referentiels/"), "Marques et familles olfactives")
        nav.post("/referentiels/marque/nouveau/", {"nom": "  Maison   Test ", "ordre": 2, "actif": "on"})
        marque = Marque.objects.get()
        self.assertEqual((marque.nom, marque.slug, marque.ordre), ("Maison Test", "maison-test", 2))
        nav.post(f"/referentiels/marque/{marque.pk}/", {"nom": "Maison Test", "ordre": 1})
        marque.refresh_from_db()
        self.assertFalse(marque.actif)
        self.assertEqual(marque.slug, "maison-test")  # identifiant figé
        self.assertEqual(AuditEvent.objects.filter(action=AuditEvent.Action.REFERENTIEL_MODIFIE).count(), 2)

    def test_doublon_refuse_sans_tenir_compte_de_la_casse(self):
        nav = self.connecte(CATALOGUE, "c@nevarys.test")
        FamilleOlfactive.objects.create(nom="Boisée", slug="boisee")
        reponse = nav.post("/referentiels/famille/nouveau/", {"nom": "boisée", "ordre": 0, "actif": "on"})
        self.assertContains(reponse, "Ce nom existe déjà")
        self.assertEqual(FamilleOlfactive.objects.count(), 1)

    def test_logistique_refuse(self):
        nav = self.connecte(LOGISTIQUE, "l@nevarys.test")
        self.assertEqual(nav.get("/referentiels/").status_code, 403)
        self.assertEqual(nav.post("/referentiels/marque/nouveau/", {"nom": "X", "ordre": 0}).status_code, 403)

    def test_genre_inconnu_et_identifiant_inconnu(self):
        nav = self.connecte(CATALOGUE, "c@nevarys.test")
        self.assertEqual(nav.get("/referentiels/couleur/nouveau/").status_code, 404)
        self.assertEqual(nav.get("/referentiels/marque/9999/").status_code, 404)

    def test_aucune_marque_ni_famille_creee_par_le_systeme(self):
        self.assertEqual((Marque.objects.count(), FamilleOlfactive.objects.count()), (0, 0))

    def test_fiche_produit_propose_marque_et_famille_pour_un_parfum_seulement(self):
        Marque.objects.create(nom="Maison A", slug="maison-a")
        parfum = produit_complet(slug="p1", sku="P1", famille=Famille.PARFUM)
        soin = produit_complet(slug="s1", sku="S1")
        nav = self.connecte(CATALOGUE, "c@nevarys.test")
        page_parfum = nav.get(f"/catalogue/{parfum.pk}/").content.decode()
        page_soin = nav.get(f"/catalogue/{soin.pk}/").content.decode()
        self.assertIn('name="fiche-famille_olfactive"', page_parfum)
        self.assertIn('name="fiche-marque"', page_parfum)
        self.assertNotIn('name="fiche-famille_olfactive"', page_soin)
        self.assertIn('name="fiche-marque"', page_soin)
        self.assertIn("Maison A", page_parfum)

    def test_entree_masquee_conservee_sur_la_fiche_qui_l_utilise(self):
        marque = Marque.objects.create(nom="Ancienne", slug="ancienne", actif=False)
        produit = produit_complet(slug="p2", sku="P2")
        Produit.objects.filter(pk=produit.pk).update(marque=marque)
        nav = self.connecte(CATALOGUE, "c@nevarys.test")
        self.assertIn("Ancienne", nav.get(f"/catalogue/{produit.pk}/").content.decode())
