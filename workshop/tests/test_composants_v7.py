"""V7 L1 — composants transverses : confirmation des actions sensibles (T007, T011, T012)."""

from django.test import TestCase

from accounts.roles import CATALOGUE, DIRECTION
from accounts.tests.outils import client_workshop, connecter, creer_compte
from catalog import publication
from catalog.models import Collection, Produit, Statut
from catalog.tests.fabriques import marche_cm, produit_complet, visuel, zone
from media import services as medias


def connecte(role, email):
    client = client_workshop()
    connecter(client, creer_compte(email=email, role=role))
    return client


class ConfirmationActionsSensiblesTests(TestCase):
    """Le serveur reste la garantie ; la confirmation est une aide d'interface qui doit rester branchée."""

    def setUp(self):
        zone(marche_cm())
        self.catalogue = connecte(CATALOGUE, "c@nevarys.test")

    def test_fiche_produit_publiee_confirme_brouillon_et_archivage(self):
        produit = produit_complet(slug="serum-eclat")
        publication.publier(produit, None)
        html = self.catalogue.get(f"/catalogue/{produit.pk}/").content.decode()
        for valeur in ("brouillon", "archive"):
            bouton = html[html.index(f'name="statut" value="{valeur}"') :].split(">", 1)[0]
            self.assertIn("data-confirmer=", bouton, valeur)
        self.assertIn("data-confirmer-danger", html[html.index('value="archive"') :].split(">", 1)[0])

    def test_collection_publiee_confirme_le_retour_en_brouillon(self):
        collection = Collection.objects.create(nom="Éclat", slug="eclat", statut=Statut.PUBLIE)
        html = self.catalogue.get(f"/collections/{collection.pk}/").content.decode()
        bouton = html[html.index('name="statut" value="brouillon"') :].split(">", 1)[0]
        self.assertIn("data-confirmer=", bouton)

    def test_retrait_d_un_media_publie_est_confirme_et_reste_protege_cote_serveur(self):
        media = visuel()
        medias.publier(media)
        html = self.catalogue.get(f"/medias/{media.cle}/").content.decode()
        debut = html.index('class="btn btn--discret" type="submit" data-confirmer=')
        self.assertIn("data-confirmer-danger", html[debut : debut + 600])
        # Sans JavaScript, l'envoi direct est quand même soumis au motif obligatoire (serveur).
        reponse = self.catalogue.post(f"/medias/{media.cle}/retirer/", {"motif": ""})
        media.refresh_from_db()
        self.assertTrue(media.est_publie)
        self.assertIn(reponse.status_code, (200, 302))

    def test_script_de_confirmation_servi_avec_la_garde_d_envoi_unique(self):
        with open("static/js/menu.js", encoding="utf-8") as fichier:
            js = fichier.read()
        self.assertIn("data-confirmer", js)
        self.assertIn("showModal", js)
        self.assertLess(js.index("ouvrirConfirmation"), js.index("envoiEnCours"))  # confirmation avant garde
        self.assertIn("defaultPrevented", js)


class RemboursementConfirmeTests(TestCase):
    def test_remboursement_et_cloture_confirmes_sur_le_detail_commande(self):
        from payments.tests.outils import catalogue, passer_commande, prestataire_repond

        marche, _zone, _v = catalogue(stock=5)
        commande, tentative = passer_commande(marche)
        prestataire_repond(tentative, "complete")
        direction = connecte(DIRECTION, "d@nevarys.test")
        html = direction.get(f"/commandes/{commande.reference}/").content.decode()
        bouton = html[html.index('name="action" value="rembourser"') :].split(">", 1)[0]
        self.assertIn("data-confirmer=", bouton)


class ExportCatalogueTests(TestCase):
    """W026 : export CSV en lecture seule, sans donnée client, protégé par permission."""

    def setUp(self):
        zone(marche_cm())
        self.produit = produit_complet(slug="serum-eclat")
        publication.publier(self.produit, None)

    def test_export_une_ligne_par_variante_avec_prix_et_stock(self):
        reponse = connecte(CATALOGUE, "c@nevarys.test").get("/catalogue/export/")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("text/csv", reponse["Content-Type"])
        self.assertIn("catalogue-nevarys.csv", reponse["Content-Disposition"])
        lignes = reponse.content.decode("utf-8-sig").strip().splitlines()
        self.assertEqual(lignes[0].split(";")[:5], ["slug", "produit", "categorie", "statut", "sku"])
        self.assertEqual(len(lignes), 2)
        champs = lignes[1].split(";")
        self.assertEqual((champs[0], champs[4], champs[6], champs[7]), ("serum-eclat", "SERUM-30", "14500", "XAF"))

    def test_formules_neutralisees(self):
        Produit.objects.filter(pk=self.produit.pk).update(nom='=HYPERLINK("http://x","clic")')
        contenu = connecte(CATALOGUE, "c@nevarys.test").get("/catalogue/export/").content.decode("utf-8-sig")
        self.assertIn("'=HYPERLINK", contenu)
        self.assertNotIn(";=HYPERLINK", contenu)

    def test_logistique_refusee_et_bouton_present_pour_catalogue(self):
        from accounts.roles import LOGISTIQUE

        self.assertEqual(connecte(LOGISTIQUE, "l@nevarys.test").get("/catalogue/export/").status_code, 403)
        self.assertContains(connecte(CATALOGUE, "c@nevarys.test").get("/catalogue/"), 'href="/catalogue/export/"')
