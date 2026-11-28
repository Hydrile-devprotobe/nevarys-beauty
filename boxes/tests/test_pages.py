"""D05 — pages BEAUTY : coffrets, Box, configurateur, cadeau, souscription, espace abonnements."""

from datetime import timedelta

from django.core import mail
from django.test import Client as Navigateur
from django.test import TestCase
from django.utils import timezone

from accounts.tests.outils import client_beauty
from boxes import services as bs
from boxes.models import Abonnement, FormuleAbonnement, Periodicite, StatutAbonnement
from catalog.models import Nature, Produit, Variante
from catalog.tests.fabriques import marche_cm, produit_complet, zone
from customers.tests.test_comptes import MDP, inscrit
from operations.outbox import traiter_file
from orders.models import Commande
from orders.tests.test_composition_d05 import creer_compose
from payments import services as paiements
from payments.tests.outils import prestataire_repond

ADRESSE = {
    "nom": "Aïcha Ngono",
    "telephone": "6 99 00 00 00",
    "quartier": "Akwa",
    "repere": "Face pharmacie",
    "operateur": "mtn",
}


class BasePages(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        self.zone = zone(self.marche, slug="douala-pilote")
        self.zone.quartiers = ["Akwa", "Bonapriso"]
        self.zone.save()
        self.a = produit_complet(slug="soin-a", sku="A-1", stock=20, montant=5000).variantes.get()
        self.b = produit_complet(slug="soin-b", sku="B-1", stock=20, montant=4000).variantes.get()
        self.c = produit_complet(slug="soin-c", sku="C-1", stock=20, montant=3000).variantes.get()
        Produit.objects.filter(slug__in=["soin-a", "soin-b", "soin-c"]).update(statut="publie")
        self.coffret = creer_compose("coffret-fete", "CF-1", [(self.a, 1, False), (self.b, 2, False)], montant=15000)
        self.box = creer_compose(
            "box-mois",
            "BX-1",
            [(self.a, 1, False), (self.b, 1, True), (self.c, 1, True)],
            montant=25000,
            nature=Nature.BOX,
            nb_choix=1,
        )
        self.mensuelle = FormuleAbonnement.objects.create(
            box=self.box.produit, libelle="Mensuelle", periodicite=Periodicite.MENSUELLE
        )
        self.bimestrielle = FormuleAbonnement.objects.create(
            box=self.box.produit, libelle="Bimestrielle", periodicite=Periodicite.BIMESTRIELLE
        )
        self.nav, self.client_obj = inscrit()


class CatalogueTests(BasePages):
    def test_liste_et_detail_coffret(self):
        page = client_beauty().get("/coffrets/").content.decode()
        self.assertIn("Coffret Fete", page)
        detail = client_beauty().get("/coffrets/coffret-fete/").content.decode()
        self.assertIn("Composition", detail)
        self.assertIn("2 × Soin B", detail)
        self.assertIn("15 000", detail)
        self.assertIn("Personnaliser comme cadeau", detail)

    def test_coffret_indisponible_affiche_et_bloque(self):
        Variante.objects.filter(pk=self.b.pk).update(stock_physique=1)  # 1 // 2 = 0
        detail = client_beauty().get("/coffrets/coffret-fete/").content.decode()
        self.assertIn("momentanément indisponible", detail)
        self.assertNotIn(
            "Ajouter au panier", detail.split("momentanément")[0].split("<form")[-1] if "<form" in detail else ""
        )
        self.assertIn("Rupture", client_beauty().get("/coffrets/").content.decode())

    def test_404_cross_nature_brouillon_et_slug_inconnu(self):
        self.assertEqual(client_beauty().get("/box/coffret-fete/").status_code, 404)
        self.assertEqual(client_beauty().get("/coffrets/box-mois/").status_code, 404)
        self.assertEqual(client_beauty().get("/coffrets/inconnu/").status_code, 404)
        Produit.objects.filter(slug="coffret-fete").update(statut="brouillon")
        self.assertEqual(client_beauty().get("/coffrets/coffret-fete/").status_code, 404)

    def test_liste_et_detail_box_avec_formules(self):
        page = client_beauty().get("/box/").content.decode()
        self.assertIn("Box Mois", page)
        self.assertIn("mensuelle", page)
        detail = client_beauty().get("/box/box-mois/").content.decode()
        self.assertIn("Composer ma Box", detail)
        self.assertIn("Renouvellement manuel", detail)
        self.assertIn("aucun prélèvement automatique", detail)

    def test_formule_inactive_non_proposee(self):
        FormuleAbonnement.objects.filter(pk=self.bimestrielle.pk).update(actif=False)
        detail = client_beauty().get("/box/box-mois/").content.decode()
        self.assertIn("mensuelle", detail)
        self.assertNotIn("bimestrielle", detail)

    def test_navigation_publique(self):
        page = client_beauty().get("/").content.decode()
        self.assertIn('href="/coffrets/"', page)
        self.assertIn('href="/box/"', page)


class PanierEtCadeauTests(BasePages):
    def test_coffret_au_panier_avec_message_cadeau_puis_commande(self):
        nav = client_beauty()
        nav.post("/panier/ajouter/", {"sku": "CF-1", "destinataire": "Awa", "message_cadeau": "Joyeuse fête !"})
        panier = nav.get("/panier/").content.decode()
        self.assertIn("Joyeuse fête !", panier)
        self.assertIn('href="/coffrets/coffret-fete/"', panier)
        nav.post(
            "/commande/",
            {
                "zone": "douala-pilote",
                "quartier": "Akwa",
                "repere": "",
                "nom": "Client",
                "telephone": "6 99 00 00 00",
                "email": "c@example.com",
                "operateur": "mtn",
                "cgv": "on",
                "total_attendu": "16500",
            },
        )
        commande = Commande.objects.get()
        self.assertEqual(commande.lignes.get().personnalisation, {"message": "Joyeuse fête !", "destinataire": "Awa"})
        self.assertEqual({r.variante.sku: r.quantite for r in commande.reservations.all()}, {"A-1": 1, "B-1": 2})

    def test_message_cadeau_echappe_a_l_affichage(self):
        nav = client_beauty()
        nav.post("/panier/ajouter/", {"sku": "CF-1", "message_cadeau": "<script>alert(1)</script>"})
        page = nav.get("/panier/").content.decode()
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)

    def test_box_configurable_sans_selection_refusee_au_panier(self):
        nav = client_beauty()
        reponse = nav.post("/panier/ajouter/", {"sku": "BX-1"}, follow=True)
        self.assertContains(reponse, "Choisissez exactement 1 articles")
        self.assertFalse(nav.get("/panier/").content.decode().count("Box Mois"))

    def test_quantite_d_une_box_personnalisee_limitee_a_un(self):
        nav = client_beauty()
        nav.post("/panier/ajouter/", {"sku": "BX-1", "selection": "B-1"})
        nav.post("/panier/ajouter/", {"sku": "BX-1", "selection": "C-1"})
        from orders.models import LignePanier

        ligne = LignePanier.objects.get()
        self.assertEqual((ligne.quantite, ligne.selection), (1, ["C-1"]))


class ConfigurateurTests(BasePages):
    def test_page_et_validation_serveur(self):
        nav = client_beauty()
        page = nav.get("/box/box-mois/configurer/").content.decode()
        self.assertIn("Choisissez exactement 1 article", page)
        self.assertIn('name="selection"', page)
        refus = nav.post("/box/box-mois/configurer/", {"selection": ["B-1", "C-1"], "action": "panier"})
        self.assertContains(refus, "Choisissez exactement 1")
        faux = nav.post("/box/box-mois/configurer/", {"selection": ["A-1"], "action": "panier"})
        self.assertContains(faux, "Choisissez exactement 1")

    def test_ajout_au_panier_avec_selection_et_cadeau(self):
        nav = client_beauty()
        reponse = nav.post(
            "/box/box-mois/configurer/", {"selection": ["C-1"], "action": "panier", "message_cadeau": "Bravo"}
        )
        self.assertRedirects(reponse, "/panier/", fetch_redirect_response=False)
        from orders.models import LignePanier

        ligne = LignePanier.objects.get()
        self.assertEqual((ligne.selection, ligne.personnalisation), (["C-1"], {"message": "Bravo"}))

    def test_article_epuise_non_selectionnable(self):
        Variante.objects.filter(pk=self.c.pk).update(stock_physique=0)
        page = client_beauty().get("/box/box-mois/configurer/").content.decode()
        self.assertIn("épuisé", page)
        self.assertRegex(page, r'value="C-1"[^>]*disabled')

    def test_box_sans_choix_redirige_vers_le_detail(self):
        Produit.objects.filter(pk=self.box.produit_id).update(nb_choix=0)
        ComposantFixe = self.box.composants.filter(optionnel=True)
        ComposantFixe.delete()
        self.assertRedirects(
            client_beauty().get("/box/box-mois/configurer/"), "/box/box-mois/", fetch_redirect_response=False
        )


class ParcoursAbonnementTests(BasePages):
    def parcours(self, formule=None):
        formule = formule or self.mensuelle
        self.nav.post(
            "/box/box-mois/configurer/", {"selection": ["B-1"], "action": "abonner", "message_cadeau": "Pour toi"}
        )
        reponse = self.nav.post("/box/box-mois/abonner/", {"formule": formule.pk, "zone": self.zone.pk, **ADRESSE})
        self.assertRedirects(reponse, "/abonnement/recapitulatif/", fetch_redirect_response=False)
        return self.nav.post("/abonnement/recapitulatif/")

    def test_parcours_complet_jusqu_a_l_activation(self):
        reponse = self.parcours()
        abonnement = Abonnement.objects.get()
        self.assertRedirects(
            reponse, f"/compte/abonnements/{abonnement.pk}/confirmation/", fetch_redirect_response=False
        )
        page = self.nav.get(f"/compte/abonnements/{abonnement.pk}/confirmation/").content.decode()
        self.assertIn("Dernière étape", page)
        self.assertIn("Payer la première échéance", page)
        pay = self.nav.post(f"/compte/abonnements/{abonnement.pk}/payer/")
        commande = Commande.objects.get()
        tentative = commande.tentatives.get()
        self.assertEqual(pay.status_code, 302)
        self.assertEqual(pay["Location"], tentative.url_paiement)
        prestataire_repond(tentative, "complete")
        self.assertIn(
            "abonnement est actif", self.nav.get(f"/compte/abonnements/{abonnement.pk}/confirmation/").content.decode()
        )
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.statut, StatutAbonnement.ACTIF)
        self.assertIn("Mensuelle", self.nav.get("/compte/abonnements/").content.decode())

    def test_recapitulatif_affiche_les_conditions(self):
        self.nav.post("/box/box-mois/configurer/", {"selection": ["B-1"], "action": "abonner"})
        self.nav.post("/box/box-mois/abonner/", {"formule": self.mensuelle.pk, "zone": self.zone.pk, **ADRESSE})
        page = self.nav.get("/abonnement/recapitulatif/").content.decode()
        self.assertIn("Aucun prélèvement automatique", page)
        self.assertIn("26 500", page)  # 25 000 + livraison 1 500
        self.assertIn("MTN MoMo", page)

    def test_connexion_exigee_et_retour_a_la_page(self):
        reponse = client_beauty().get("/box/box-mois/abonner/")
        self.assertTrue(reponse["Location"].startswith("/compte/connexion/"))
        self.assertTrue(client_beauty().get("/abonnement/recapitulatif/")["Location"].startswith("/compte/connexion/"))
        self.assertTrue(client_beauty().get("/compte/abonnements/")["Location"].startswith("/compte/connexion/"))

    def test_selection_obligatoire_avant_la_formule(self):
        reponse = self.nav.get("/box/box-mois/abonner/")
        self.assertRedirects(reponse, "/box/box-mois/configurer/", fetch_redirect_response=False)

    def test_recapitulatif_sans_brouillon_redirige(self):
        self.assertRedirects(self.nav.get("/abonnement/recapitulatif/"), "/box/", fetch_redirect_response=False)

    def test_adresse_et_operateur_valides(self):
        self.nav.post("/box/box-mois/configurer/", {"selection": ["B-1"], "action": "abonner"})
        for champs in ({"quartier": "Inconnuville"}, {"telephone": "abc"}, {"operateur": "paypal"}, {"formule": 99999}):
            donnees = {"formule": self.mensuelle.pk, "zone": self.zone.pk, **ADRESSE, **champs}
            self.assertEqual(self.nav.post("/box/box-mois/abonner/", donnees).status_code, 200, champs)
        self.assertEqual(Abonnement.objects.count(), 0)

    def test_second_abonnement_a_la_meme_box_refuse(self):
        self.parcours()
        self.nav.post("/box/box-mois/configurer/", {"selection": ["C-1"], "action": "abonner"})
        self.nav.post("/box/box-mois/abonner/", {"formule": self.bimestrielle.pk, "zone": self.zone.pk, **ADRESSE})
        reponse = self.nav.post("/abonnement/recapitulatif/", follow=True)
        self.assertContains(reponse, "déjà un abonnement")
        self.assertEqual(Abonnement.objects.count(), 1)


class EspaceAbonnementTests(BasePages):
    def setUp(self):
        super().setUp()
        self.abonnement, echeance = bs.souscrire(
            self.client_obj,
            self.mensuelle,
            ["B-1"],
            {},
            {"nom": "Aïcha", "telephone": "+237699000000", "zone": self.zone, "quartier": "Akwa", "repere": ""},
            "mtn",
        )
        t = echeance.commande.tentatives.get()
        paiements.initier(t)
        prestataire_repond(t, "complete")
        self.abonnement = bs.synchroniser(self.abonnement)
        self.url = f"/compte/abonnements/{self.abonnement.pk}/"

    def test_detail_echeances_et_actions(self):
        page = self.nav.get(self.url).content.decode()
        self.assertIn("Renouvellement manuel", page)
        self.assertIn("Payée", page)
        self.assertIn("À venir", page)
        for attendu in ("Suspendre", "Résilier", "Modifier"):
            self.assertIn(attendu, page)

    def test_suspension_reprise_et_resiliation_par_post_seulement(self):
        self.assertEqual(self.nav.get(self.url + "suspendre/").status_code, 405)
        self.nav.post(self.url + "suspendre/")
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.statut, StatutAbonnement.SUSPENDU)
        self.assertIn("Reprendre", self.nav.get(self.url).content.decode())
        self.nav.post(self.url + "reprendre/")
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.statut, StatutAbonnement.ACTIF)
        self.assertContains(self.nav.get(self.url + "resilier/"), "Résilier l’abonnement ?")
        self.nav.post(self.url + "resilier/")
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.statut, StatutAbonnement.RESILIE)
        traiter_file()
        self.assertTrue(any("résilié" in m.subject for m in mail.outbox))

    def test_actions_utilisent_le_composant_de_confirmation(self):
        page = self.nav.get(self.url).content.decode()
        self.assertIn("data-confirmer=", page)
        self.assertIn("data-confirmer-danger", self.nav.get(self.url + "resilier/").content.decode())

    def test_modification(self):
        reponse = self.nav.post(
            self.url + "modifier/",
            {
                "formule": self.bimestrielle.pk,
                "operateur": "orange",
                "quartier": "Bonapriso",
                "repere": "Rond-point",
                "selection": ["C-1"],
            },
        )
        self.assertRedirects(reponse, self.url, fetch_redirect_response=False)
        self.abonnement.refresh_from_db()
        self.assertEqual(
            (self.abonnement.formule, self.abonnement.operateur, self.abonnement.quartier, self.abonnement.selection),
            (self.bimestrielle, "orange", "Bonapriso", ["C-1"]),
        )
        invalide = self.nav.post(
            self.url + "modifier/",
            {"formule": self.mensuelle.pk, "operateur": "mtn", "quartier": "Ailleurs", "selection": ["C-1"]},
        )
        self.assertContains(invalide, "ne livrons pas encore ce quartier")
        sans = self.nav.post(
            self.url + "modifier/", {"formule": self.mensuelle.pk, "operateur": "mtn", "quartier": "Akwa"}
        )
        self.assertContains(sans, "Choisissez exactement 1")

    def test_abonnement_d_un_autre_client_introuvable(self):
        autre, _c = inscrit(email="autre@example.com")
        for suffixe in ("", "confirmation/", "modifier/", "resilier/"):
            self.assertEqual(autre.get(self.url + suffixe).status_code, 404, suffixe)
        for suffixe in ("suspendre/", "reprendre/", "payer/", "resilier/"):
            self.assertEqual(autre.post(self.url + suffixe).status_code, 404, suffixe)
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.statut, StatutAbonnement.ACTIF)

    def test_csrf_actif(self):
        brut = Navigateur(enforce_csrf_checks=True, HTTP_HOST="beauty.localhost")
        brut.post("/compte/connexion/", {"email": "aicha@example.com", "mot_de_passe": MDP})
        self.assertEqual(brut.post(self.url + "suspendre/").status_code, 403)

    def test_bouton_de_reglement_seulement_dans_la_fenetre(self):
        page = self.nav.get(self.url).content.decode()
        self.assertNotIn("Régler l’échéance", page)
        self.assertIn("Vous pourrez régler cette échéance à partir du", page)
        from boxes.models import Echeance

        Echeance.objects.filter(abonnement=self.abonnement, numero=2).update(
            date_echeance=timezone.localdate() + timedelta(days=2)
        )
        self.assertIn("Régler l’échéance", self.nav.get(self.url).content.decode())

    def test_paiement_de_l_echeance_pas_encore_ouverte_refuse(self):
        reponse = self.nav.post(self.url + "payer/", follow=True)
        self.assertContains(reponse, "prochaine échéance est le")

    def test_pages_non_indexees_et_sans_cache(self):
        reponse = self.nav.get(self.url)
        self.assertIn("no-store", reponse["Cache-Control"])
        self.assertContains(reponse, 'name="robots" content="noindex"')

    def test_menu_compte_et_pied_de_page(self):
        self.assertIn("/compte/abonnements/", self.nav.get("/compte/").content.decode())
