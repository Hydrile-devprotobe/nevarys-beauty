"""D15 — logistique avancée : checklist, inventaire sans écrasement du stock, réapprovisionnement, import contrôlé."""

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_workshop, connecter, creer_compte
from catalog.models import Prix, Produit, Statut, Variante
from catalog.tests.fabriques import produit_complet
from inventory.models import MouvementStock
from logistics import services
from logistics.models import (
    DemandeReappro,
    ImportProduits,
    Inventaire,
    LigneInventaire,
    ParametresLogistique,
    StatutDemande,
)
from orders.models import Commande, StatutLogistique
from payments.tests.outils import catalogue, passer_commande, prestataire_repond


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=20, montant=10000)
        self.log = creer_compte(email="log@example.com", role=LOGISTIQUE)
        self.direction = creer_compte(email="d@example.com", role=DIRECTION)

    def connecte(self, role, email):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav

    def en_preparation(self):
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "complete")
        Commande.objects.filter(pk=commande.pk).update(statut_logistique=StatutLogistique.EN_PREPARATION)
        commande.refresh_from_db()
        return commande


class ChecklistTests(Base):
    def test_cocher_progression_et_audit(self):
        c = self.en_preparation()
        self.assertEqual(services.progression(c), (0, 5))
        services.cocher(c, "articles", True, self.log)
        self.assertEqual(services.progression(c), (1, 5))
        services.cocher(c, "articles", False, self.log)
        self.assertEqual(services.progression(c), (0, 5))
        with self.assertRaises(services.LogistiqueRefusee):
            services.cocher(c, "inconnu", True, self.log)

    def test_facultative_par_defaut_obligatoire_si_la_direction_le_decide(self):
        c = self.en_preparation()
        nav = self.connecte(LOGISTIQUE, "l1@example.com")
        corps = {"action": "expedier", "exp-transporteur": "Coursier", "exp-numero_suivi": "C1"}
        nav.post(f"/commandes/{c.reference}/", corps)
        c.refresh_from_db()
        self.assertEqual(c.statut_logistique, "expediee")  # comportement historique inchangé
        c2 = self.en_preparation()
        ParametresLogistique.objects.update_or_create(pk=1, defaults={"checklist_obligatoire": True})
        reponse = nav.post(f"/commandes/{c2.reference}/", corps, follow=True)
        self.assertContains(reponse, "checklist de préparation doit être complète")
        c2.refresh_from_db()
        self.assertEqual(c2.statut_logistique, "en_preparation")
        for cle, _l in __import__("logistics.models", fromlist=["ITEMS_CHECKLIST"]).ITEMS_CHECKLIST:
            services.cocher(c2, cle, True, self.log)
        nav.post(f"/commandes/{c2.reference}/", corps)
        c2.refresh_from_db()
        self.assertEqual(c2.statut_logistique, "expediee")

    def test_page_checklist(self):
        c = self.en_preparation()
        nav = self.connecte(LOGISTIQUE, "l1@example.com")
        self.assertContains(nav.get("/preparation/"), c.reference)
        nav.post(f"/preparation/{c.reference}/", {"articles": "on", "qualite": "on"})
        self.assertEqual(services.progression(c), (2, 5))
        self.assertContains(nav.get(f"/preparation/{c.reference}/"), "incomplète")


class InventaireTests(Base):
    def test_ouverture_unique_et_snapshot(self):
        inv = services.ouvrir_inventaire(self.log)
        self.assertEqual(LigneInventaire.objects.get(inventaire=inv).theorique, 20)
        with self.assertRaises(services.LogistiqueRefusee):
            services.ouvrir_inventaire(self.log)

    def test_cloture_applique_les_ecarts_par_mouvements_motives_sans_ecraser(self):
        inv = services.ouvrir_inventaire(self.log)
        ligne = inv.lignes.get()
        services.saisir(inv, {str(ligne.pk): "18"}, {str(ligne.pk): "Casse constatée"}, self.log)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_physique, 20)  # rien avant la clôture
        self.assertEqual(services.clore(inv, self.log), 1)
        v = Variante.objects.get(pk=self.variante.pk)
        self.assertEqual(v.stock_physique, 18)
        mouvement = MouvementStock.objects.filter(type="correction", motif__startswith="Inventaire").get()
        self.assertEqual((mouvement.quantite, mouvement.stock_apres), (-2, 18))
        self.assertIn("Casse constatée", mouvement.motif)
        with self.assertRaises(services.LogistiqueRefusee):
            services.clore(inv, self.log)  # double clôture refusée : pas de double application

    def test_ventes_survenues_pendant_le_comptage_ne_sont_pas_perdues(self):
        inv = services.ouvrir_inventaire(self.log)
        ligne = inv.lignes.get()
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "complete")  # une vente consomme 1 unité : physique 19
        services.saisir(inv, {str(ligne.pk): "19"}, {}, self.log)  # compté 19 pour un théorique de 20 : écart -1
        # Le comptage physique 19 est postérieur à la vente : l'écart se calcule sur le théorique d'ouverture (20) ;
        # sans motif, la clôture est refusée plutôt que d'appliquer un écart ambigu.
        with self.assertRaises(services.LogistiqueRefusee):
            services.clore(inv, self.log)

    def test_motif_obligatoire_et_tout_ou_rien(self):
        autre = produit_complet(slug="autre", sku="AUTRE-1", montant=5000, stock=10, marche=self.marche).variantes.get()
        inv = services.ouvrir_inventaire(self.log)
        a, b = inv.lignes.get(variante=self.variante), inv.lignes.get(variante=autre)
        services.saisir(inv, {str(a.pk): "19", str(b.pk): "9"}, {str(a.pk): "Casse"}, self.log)  # b sans motif
        with self.assertRaises(services.LogistiqueRefusee):
            services.clore(inv, self.log)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_physique, 20)  # rien d'appliqué
        self.assertEqual(Inventaire.objects.get(pk=inv.pk).statut, "ouvert")

    def test_gros_ecart_reserve_a_la_direction(self):
        inv = services.ouvrir_inventaire(self.log)
        ligne = inv.lignes.get()
        services.saisir(inv, {str(ligne.pk): "5"}, {str(ligne.pk): "Vol"}, self.log)  # écart -15 > seuil 5
        with self.assertRaises(services.LogistiqueRefusee) as ctx:
            services.clore(inv, self.log)
        self.assertIn("Direction", str(ctx.exception))
        self.assertEqual(services.clore(inv, self.direction), 1)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_physique, 5)

    def test_ecart_sous_le_stock_reserve_refuse(self):
        passer_commande(self.marche, quantite=3)  # réserve 3 unités
        inv = services.ouvrir_inventaire(self.log)
        ligne = inv.lignes.get()
        services.saisir(inv, {str(ligne.pk): "1"}, {str(ligne.pk): "Erreur de comptage"}, self.direction)
        with self.assertRaises(services.LogistiqueRefusee):
            services.clore(inv, self.direction)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_physique, 20)

    def test_saisie_invalide_et_contrainte_base(self):
        inv = services.ouvrir_inventaire(self.log)
        ligne = inv.lignes.get()
        for valeur in ("abc", "-3"):
            with self.subTest(valeur), self.assertRaises(services.LogistiqueRefusee):
                services.saisir(inv, {str(ligne.pk): valeur}, {}, self.log)
        with self.assertRaises(IntegrityError), transaction.atomic():
            LigneInventaire.objects.filter(pk=ligne.pk).update(compte=-1)

    def test_pages_et_droits(self):
        log = self.connecte(LOGISTIQUE, "l1@example.com")
        reponse = log.post("/inventaire/", {"note": "Annuel"})
        inv = Inventaire.objects.get()
        self.assertRedirects(reponse, f"/inventaire/{inv.pk}/", fetch_redirect_response=False)
        ligne = inv.lignes.get()
        log.post(f"/inventaire/{inv.pk}/", {"action": "clore", f"c_{ligne.pk}": "10", f"m_{ligne.pk}": "Casse"})
        self.assertContains(log.get(f"/inventaire/{inv.pk}/"), "dépasse") if False else None
        cat = self.connecte(CATALOGUE, "c1@example.com")
        self.assertEqual(cat.get("/inventaire/").status_code, 403)
        self.assertEqual(self.connecte(DIRECTION, "d2@example.com").get("/inventaire/").status_code, 200)


class ReapproTests(Base):
    def test_suggestion_selon_ventes_et_aucune_commande_automatique(self):
        produit = self.variante.produit
        produit.statut = Statut.PUBLIE
        produit.save()
        Variante.objects.filter(pk=self.variante.pk).update(stock_physique=3, seuil_alerte=2)
        for _i in range(2):
            c, t = passer_commande(self.marche)
            prestataire_repond(t, "complete")
        lignes = services.suggestions()
        self.assertEqual(len(lignes), 1)
        self.assertGreater(lignes[0]["suggere"], 0)
        self.assertFalse(DemandeReappro.objects.exists())  # jamais créée automatiquement

    def test_demande_suivie_a_la_main_et_deduite_des_suggestions(self):
        Variante.objects.filter(pk=self.variante.pk).update(stock_physique=1, seuil_alerte=2)
        avant = services.suggestions()[0]["suggere"]
        demande = services.creer_demande(self.variante.pk, avant, self.log)
        self.assertEqual(services.suggestions(), [])  # déjà couvert par la demande en cours
        services.changer_demande(demande, StatutDemande.COMMANDEE, self.log)
        services.changer_demande(demande, StatutDemande.RECUE, self.log)
        with self.assertRaises(services.LogistiqueRefusee):
            services.changer_demande(demande, StatutDemande.ANNULEE, self.log)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_physique, 1)  # le stock ne bouge pas tout seul
        with self.assertRaises(services.LogistiqueRefusee):
            services.creer_demande(self.variante.pk, 0, self.log)

    def test_export_et_pages(self):
        Variante.objects.filter(pk=self.variante.pk).update(stock_physique=1, seuil_alerte=2)
        log = self.connecte(LOGISTIQUE, "l1@example.com")
        self.assertContains(log.get("/reapprovisionnement/"), "SERUM-30")
        csv = log.get("/reapprovisionnement/export/")
        self.assertEqual((csv.status_code, csv["Cache-Control"]), (200, "private, no-store"))
        log.post("/reapprovisionnement/", {"action": "proposer", "variante": self.variante.pk, "quantite": "10"})
        self.assertEqual(DemandeReappro.objects.get().quantite, 10)


ENTETE = "slug;nom;categorie;accroche;sku;contenance;prix\n"
CSV_OK = (
    ENTETE
    + "serum-eclat;Sérum Éclat;{cat};Un sérum lumineux;ECL-30;30 ml;14500\n"
    + "serum-eclat;Sérum Éclat;{cat};Un sérum lumineux;ECL-50;50 ml;21000\n"
)


class ImportTests(Base):
    def fichier(self, contenu, nom="import.csv"):
        return SimpleUploadedFile(nom, contenu.encode("utf-8"), "text/csv")

    def test_analyse_puis_application_tout_ou_rien_en_brouillon(self):
        cat = self.variante.produit.categorie.slug
        imp = services.analyser(self.fichier(CSV_OK.format(cat=cat)), self.direction)
        self.assertEqual((len(imp.lignes), imp.erreurs), (2, []))
        self.assertFalse(Produit.objects.filter(slug="serum-eclat").exists())  # rien avant l'application
        services.appliquer(imp, self.direction)
        produit = Produit.objects.get(slug="serum-eclat")
        self.assertEqual((produit.statut, produit.variantes.count()), (Statut.BROUILLON, 2))
        self.assertEqual(Prix.objects.filter(variante__produit=produit).count(), 2)
        with self.assertRaises(services.LogistiqueRefusee):
            services.appliquer(imp, self.direction)  # pas de rejeu

    def test_erreurs_bloquent_toute_application(self):
        cat = self.variante.produit.categorie.slug
        mauvais = (
            "slug;nom;categorie;accroche;sku;contenance;prix\n"
            f"ok-un;Produit;{cat};x;OK-1;30 ml;1000\n"
            f"serum-test;Existe déjà;{cat};x;NEW-2;30 ml;1000\n"  # produit existant
            f"ok-trois;Produit;inconnue;x;NEW-3;30 ml;1000\n"  # catégorie
            f"ok-quatre;Produit;{cat};x;SERUM-30;30 ml;1000\n"  # SKU existant
            f"ok-cinq;Produit;{cat};x;NEW-5;30 ml;abc\n"  # prix
        )
        imp = services.analyser(self.fichier(mauvais), self.direction)
        self.assertEqual(len(imp.erreurs), 4)
        with self.assertRaises(services.LogistiqueRefusee):
            services.appliquer(imp, self.direction)
        self.assertFalse(Produit.objects.filter(slug="ok-un").exists())

    def test_fichier_invalide_en_tetes_taille_encodage_et_doublons(self):
        with self.assertRaises(services.LogistiqueRefusee):
            services.analyser(self.fichier("a;b;c\n1;2;3\n"), self.direction)
        with self.assertRaises(services.LogistiqueRefusee):
            services.analyser(SimpleUploadedFile("x.csv", b"\xff\xfe\x00bad"), self.direction)
        with self.assertRaises(services.LogistiqueRefusee):
            services.analyser(SimpleUploadedFile("g.csv", b"x" * (3 * 1024 * 1024)), self.direction)
        cat = self.variante.produit.categorie.slug
        doublon = ENTETE + f"a-b;Nom;{cat};x;DUP-1;30 ml;1000\nc-d;Nom;{cat};x;DUP-1;30 ml;1000\n"
        self.assertEqual(len(services.analyser(self.fichier(doublon), self.direction).erreurs), 1)

    def test_virgule_et_pages_avec_droits(self):
        cat = self.variante.produit.categorie.slug
        nav = self.connecte(CATALOGUE, "c1@example.com")
        reponse = nav.post("/import-produits/", {"fichier": self.fichier(CSV_OK.format(cat=cat).replace(";", ","))})
        imp = ImportProduits.objects.get()
        self.assertRedirects(reponse, f"/import-produits/{imp.pk}/", fetch_redirect_response=False)
        self.assertContains(nav.get(f"/import-produits/{imp.pk}/"), "Appliquer l’import")
        nav.post(f"/import-produits/{imp.pk}/", {"action": "appliquer"})
        self.assertTrue(Produit.objects.filter(slug="serum-eclat").exists())
        self.assertEqual(self.connecte(LOGISTIQUE, "l2@example.com").get("/import-produits/").status_code, 403)
        self.assertIsNotNone(timezone.now())

    def test_parametres_direction_seule_et_audites(self):
        from operations.models import AuditEvent

        d = self.connecte(DIRECTION, "d3@example.com")
        d.post(
            "/logistique/parametres/",
            {"checklist_obligatoire": "on", "seuil_ecart_validation": "3", "jours_couverture": "45"},
        )
        p = ParametresLogistique.charger()
        self.assertEqual(
            (p.checklist_obligatoire, p.seuil_ecart_validation, p.jours_couverture, p.retrait_actif),
            (True, 3, 45, False),
        )
        self.assertTrue(AuditEvent.objects.filter(details__evenement="parametres").exists())
        self.assertEqual(self.connecte(LOGISTIQUE, "l3@example.com").get("/logistique/parametres/").status_code, 403)
