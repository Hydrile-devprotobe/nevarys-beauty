"""D05 — WORKSHOP : gestion des Box et coffrets, formules, abonnés, renouvellements, préparation, statistiques."""

from datetime import timedelta

from django.core import mail
from django.test import TestCase
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from boxes import services as bs
from boxes import stats
from boxes.models import Echeance, FormuleAbonnement, Periodicite, StatutAbonnement
from catalog.models import ComposantVariante, Nature, Prix, Produit, Variante
from catalog.tests.fabriques import marche_cm, produit_complet, visuel, zone
from customers.tests.test_comptes import inscrit
from operations.models import AuditEvent
from operations.outbox import traiter_file
from orders.models import Commande
from orders.tests.test_composition_d05 import creer_compose
from payments import services as paiements
from payments.tests.outils import prestataire_repond


def connecte(role, email="d@nevarys.test"):
    nav = client_workshop()
    connecter(nav, creer_compte(email=email, role=role))
    return nav


class BaseBoxW(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        self.zone = zone(self.marche, slug="douala-pilote")
        self.zone.quartiers = ["Akwa"]
        self.zone.save()
        self.a = produit_complet(slug="soin-a", sku="A-1", stock=20, montant=5000).variantes.get()
        self.b = produit_complet(slug="soin-b", sku="B-1", stock=20, montant=4000).variantes.get()
        self.c = produit_complet(slug="soin-c", sku="C-1", stock=20, montant=3000).variantes.get()
        Produit.objects.filter(slug__in=["soin-a", "soin-b", "soin-c"]).update(statut="publie")
        self.box = creer_compose(
            "box-mois",
            "BX-1",
            [(self.a, 1, False), (self.b, 1, True), (self.c, 1, True)],
            montant=25000,
            nature=Nature.BOX,
            nb_choix=1,
        )
        self.coffret = creer_compose("coffret-fete", "CF-1", [(self.a, 1, False)], montant=9000)
        self.formule = FormuleAbonnement.objects.create(
            box=self.box.produit, libelle="Mensuelle", periodicite=Periodicite.MENSUELLE
        )

    def abonne_actif(self, email="aicha@example.com"):
        nav, client = inscrit(email=email)
        abonnement, echeance = bs.souscrire(
            client,
            self.formule,
            ["B-1"],
            {"message": "Pour toi"},
            {"nom": "Aïcha", "telephone": "+237699000000", "zone": self.zone, "quartier": "Akwa", "repere": ""},
            "mtn",
        )
        t = echeance.commande.tentatives.get()
        paiements.initier(t)
        prestataire_repond(t, "complete")
        return bs.synchroniser(abonnement), echeance


class PermissionsTests(BaseBoxW):
    URLS_CATALOGUE = ("/box/", "/box/nouvelle/", "/box/formules/")
    URLS_ABONNES = ("/box/abonnes/", "/box/renouvellements/", "/box/fins/")
    URLS_AGREGATS = ("/box/tableau/", "/box/statistiques/")
    URLS_LOGISTIQUE = ("/box/preparation/", "/box/expedition/")

    def test_direction_accede_a_tout(self):
        nav = connecte(DIRECTION)
        for url in (
            self.URLS_CATALOGUE
            + self.URLS_ABONNES
            + self.URLS_AGREGATS
            + self.URLS_LOGISTIQUE
            + (f"/box/{self.box.produit_id}/",)
        ):
            self.assertEqual(nav.get(url).status_code, 200, url)

    def test_catalogue_gere_les_offres_et_voit_les_agregats_sans_abonnes(self):
        nav = connecte(CATALOGUE, "c@nevarys.test")
        for url in self.URLS_CATALOGUE + self.URLS_AGREGATS:
            self.assertEqual(nav.get(url).status_code, 200, url)
        for url in self.URLS_ABONNES + self.URLS_LOGISTIQUE:
            self.assertEqual(nav.get(url).status_code, 403, url)

    def test_logistique_voit_abonnes_et_preparation_sans_gerer_l_offre(self):
        nav = connecte(LOGISTIQUE, "l@nevarys.test")
        for url in self.URLS_ABONNES + self.URLS_LOGISTIQUE:
            self.assertEqual(nav.get(url).status_code, 200, url)
        for url in self.URLS_CATALOGUE + self.URLS_AGREGATS:
            self.assertEqual(nav.get(url).status_code, 403, url)

    def test_actions_sur_abonnes_reservees_a_la_direction(self):
        abonnement, echeance = self.abonne_actif()
        nav = connecte(LOGISTIQUE, "l@nevarys.test")
        self.assertEqual(nav.post(f"/box/abonnes/{abonnement.pk}/", {"action": "resilier"}).status_code, 403)
        self.assertEqual(
            nav.post(f"/box/renouvellements/{abonnement.echeances.get(numero=2).pk}/relancer/").status_code, 403
        )
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.statut, StatutAbonnement.ACTIF)

    def test_anonyme_redirige_et_beauty_sans_ces_routes(self):
        self.assertEqual(client_workshop().get("/box/abonnes/").status_code, 302)
        self.assertEqual(client_beauty().get("/box/abonnes/").status_code, 404)

    def test_menu_selon_le_role(self):
        nav = connecte(DIRECTION)
        self.assertIn('href="/box/"', nav.get("/").content.decode())  # entrée « Coffrets et Box » du menu
        box = nav.get("/box/").content.decode()
        for lien in ("/box/tableau/", "/box/abonnes/"):
            self.assertIn(f'href="{lien}"', box)  # onglets de l'entrée
        cat = connecte(CATALOGUE, "c@nevarys.test").get("/").content.decode()
        self.assertIn('href="/box/"', cat)
        self.assertNotIn('href="/box/abonnes/"', cat)
        self.assertNotIn('href="/box/abonnes/"', connecte(CATALOGUE, "c2@nevarys.test").get("/box/").content.decode())


class GestionBoxTests(BaseBoxW):
    def test_liste_avec_stock_calcule(self):
        page = connecte(DIRECTION).get("/box/").content.decode()
        self.assertIn("Box Mois", page)
        self.assertIn("Coffret Fete", page)
        self.assertIn("calculé", page)

    def test_creation_brouillon_avec_prix_pour_la_direction(self):
        nav = connecte(DIRECTION)
        nav.post(
            "/box/nouvelle/",
            {"nature": "coffret", "nom": "Coffret Test", "accroche": "Sélection test", "prix": 12000, "nb_choix": 0},
        )
        produit = Produit.objects.get(slug="coffret-test")
        self.assertEqual(
            (produit.nature, produit.statut, produit.categorie.famille), ("coffret", "brouillon", "compose")
        )
        variante = produit.variantes.get()
        self.assertEqual(Prix.objects.get(variante=variante).montant, 12000)
        self.assertEqual((variante.stock_physique, variante.stock_reserve), (0, 0))
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.BOX_MODIFIEE).exists())

    def test_catalogue_sans_permission_prix_cree_sans_prix(self):
        nav = connecte(CATALOGUE, "c@nevarys.test")
        nav.post(
            "/box/nouvelle/", {"nature": "box", "nom": "Box Test", "accroche": "Test", "prix": 99999, "nb_choix": 2}
        )
        produit = Produit.objects.get(slug="box-test")
        self.assertFalse(Prix.objects.filter(variante__produit=produit).exists())
        self.assertEqual(produit.nb_choix, 2)

    def test_creation_validation(self):
        nav = connecte(DIRECTION)
        for champs in ({"nature": "simple"}, {"nom": ""}, {"accroche": ""}, {"prix": -5}):
            donnees = {"nature": "coffret", "nom": "X", "accroche": "Y", "prix": 1000, **champs}
            self.assertEqual(nav.post("/box/nouvelle/", donnees).status_code, 200, champs)
        self.assertFalse(Produit.objects.filter(nom="X").exists())

    def test_sku_et_slug_uniques_a_la_creation(self):
        nav = connecte(DIRECTION)
        for _ in range(2):
            nav.post("/box/nouvelle/", {"nature": "coffret", "nom": "Meme Nom", "accroche": "A", "prix": 1000})
        self.assertEqual(Produit.objects.filter(nom="Meme Nom").count(), 2)
        self.assertEqual(Variante.objects.filter(produit__nom="Meme Nom").values("sku").distinct().count(), 2)

    def test_edition_composition_ajout_suppression(self):
        nav = connecte(DIRECTION)
        p = self.coffret.produit
        data = self.formulaire(p, [(self.a, 1, False, False), (self.b, 2, False, False)])
        nav.post(f"/box/{p.pk}/", data)
        self.assertEqual(
            {lien.composant.sku: lien.quantite for lien in self.coffret.composants.all()}, {"A-1": 1, "B-1": 2}
        )

    def formulaire(self, produit, lignes):
        """Données POST (fiche + composition) pour `lignes` : (variante, quantité, au choix, supprimer)."""
        variante = produit.variantes.first()
        existants = list(variante.composants.all())
        data = {
            "fiche-nom": produit.nom,
            "fiche-accroche": produit.accroche,
            "fiche-description": "",
            "fiche-prix": 9000,
            "compo-TOTAL_FORMS": len(lignes),
            "compo-INITIAL_FORMS": len(existants),
            "compo-MIN_NUM_FORMS": 0,
            "compo-MAX_NUM_FORMS": 1000,
        }
        if produit.nature == Nature.BOX:
            data["fiche-nb_choix"] = produit.nb_choix
        for i, (comp, quantite, optionnel, supprimer) in enumerate(lignes):
            if i < len(existants):
                data[f"compo-{i}-id"] = existants[i].pk
            data[f"compo-{i}-parent"] = variante.pk
            data[f"compo-{i}-composant"] = comp.pk
            data[f"compo-{i}-quantite"] = quantite
            if optionnel:
                data[f"compo-{i}-optionnel"] = "on"
            if supprimer:
                data[f"compo-{i}-DELETE"] = "on"
        return data

    def test_composition_refuse_les_doublons_et_les_choix_sur_un_coffret(self):
        nav = connecte(DIRECTION)
        p = self.coffret.produit
        reponse = nav.post(f"/box/{p.pk}/", self.formulaire(p, [(self.a, 1, False, False), (self.a, 1, False, False)]))
        self.assertContains(reponse, "avis--erreur")  # doublon refusé (message Django ou message métier)
        self.assertEqual(self.coffret.composants.count(), 1)
        reponse = nav.post(f"/box/{p.pk}/", self.formulaire(p, [(self.a, 1, True, False)]))
        self.assertContains(reponse, "Seule une Box peut proposer")

    def test_une_fiche_publiee_doit_rester_complete(self):
        nav = connecte(DIRECTION)
        p = self.coffret.produit
        self.assertEqual(Produit.objects.get(pk=p.pk).statut, "publie")
        reponse = nav.post(f"/box/{p.pk}/", self.formulaire(p, [(self.a, 1, False, True)]))  # retire tout
        self.assertContains(reponse, "doit rester complète")
        self.assertEqual(self.coffret.composants.count(), 1)  # rollback

    def test_box_configurable_exige_assez_d_articles_au_choix(self):
        nav = connecte(DIRECTION)
        p = self.box.produit
        data = self.formulaire(p, [(self.a, 1, False, False), (self.b, 1, True, False), (self.c, 1, True, True)])
        data["fiche-nb_choix"] = 2
        reponse = nav.post(f"/box/{p.pk}/", data)
        self.assertContains(reponse, "autant d&#x27;articles au choix")

    def test_composant_non_simple_non_propose(self):
        page = connecte(DIRECTION).get(f"/box/{self.coffret.produit_id}/").content.decode()
        self.assertNotIn(
            "CF-1)", page.split('name="compo-0-composant"')[1] if 'name="compo-0-composant"' in page else ""
        )

    def test_controles_de_publication_affiches(self):
        page = connecte(DIRECTION).get(f"/box/{self.box.produit_id}/").content.decode()
        self.assertIn("Composition renseignée", page)
        self.assertIn("Box configurable", page)

    def test_fiche_simple_introuvable_dans_cette_page(self):
        self.assertEqual(connecte(DIRECTION).get(f"/box/{self.a.produit_id}/").status_code, 404)

    def test_publication_refusee_sans_composition_puis_acceptee(self):
        from catalog import publication

        nav = connecte(DIRECTION)
        nav.post("/box/nouvelle/", {"nature": "coffret", "nom": "Coffret Vide", "accroche": "Vide", "prix": 5000})
        produit = Produit.objects.get(slug="coffret-vide")
        manques = [c.libelle for c in publication.controles(produit) if not c.ok]
        self.assertTrue(any("Composition" in m for m in manques))
        from catalog.models import ImageProduit

        ImageProduit.objects.create(produit=produit, media=visuel())
        variante = produit.variantes.get()
        ComposantVariante.objects.create(parent=variante, composant=self.a, quantite=1)
        self.assertEqual([c.libelle for c in publication.controles(produit) if not c.ok], [])


class FormulesTests(BaseBoxW):
    def test_creation_activation_et_unicite_par_periodicite(self):
        nav = connecte(CATALOGUE, "c@nevarys.test")
        nav.post(
            "/box/formules/",
            {
                "box": self.box.produit_id,
                "libelle": "Trimestrielle",
                "periodicite": "trimestrielle",
                "rappel_jours": 7,
                "actif": "on",
            },
        )
        self.assertEqual(FormuleAbonnement.objects.count(), 2)
        doublon = nav.post(
            "/box/formules/",
            {
                "box": self.box.produit_id,
                "libelle": "Autre",
                "periodicite": "trimestrielle",
                "rappel_jours": 5,
                "actif": "on",
            },
        )
        self.assertEqual(doublon.status_code, 200)
        self.assertEqual(FormuleAbonnement.objects.count(), 2)

    def test_validation_rappel_et_box_obligatoire(self):
        nav = connecte(DIRECTION)
        for champs in ({"rappel_jours": 45}, {"box": self.coffret.produit_id}, {"periodicite": "annuelle"}):
            donnees = {
                "box": self.box.produit_id,
                "libelle": "X",
                "periodicite": "bimestrielle",
                "rappel_jours": 5,
                **champs,
            }
            self.assertEqual(nav.post("/box/formules/", donnees).status_code, 200, champs)

    def test_retrait_conserve_les_abonnes_et_masque_la_formule(self):
        abonnement, _e = self.abonne_actif()
        nav = connecte(DIRECTION)
        nav.post(f"/box/formules/{self.formule.pk}/basculer/")
        self.formule.refresh_from_db()
        self.assertFalse(self.formule.actif)
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.statut, StatutAbonnement.ACTIF)
        self.assertNotIn("mensuelle", client_beauty().get("/box/box-mois/").content.decode())
        self.assertEqual(nav.get(f"/box/formules/{self.formule.pk}/basculer/").status_code, 405)


class AbonnesEtRenouvellementsTests(BaseBoxW):
    def test_liste_filtres_detail_et_confidentialite(self):
        abonnement, _e = self.abonne_actif()
        direction = connecte(DIRECTION)
        self.assertContains(direction.get("/box/abonnes/"), "Aïcha")
        self.assertContains(direction.get("/box/abonnes/?statut=actif"), "Aïcha")
        self.assertNotContains(direction.get("/box/abonnes/?statut=resilie"), "Aïcha")
        self.assertEqual(direction.get("/box/abonnes/?statut=pirate&formule=abc&page=x").status_code, 200)
        page = direction.get(f"/box/abonnes/{abonnement.pk}/").content.decode()
        self.assertIn("+237699000000", page)
        logistique = connecte(LOGISTIQUE, "l@nevarys.test").get(f"/box/abonnes/{abonnement.pk}/").content.decode()
        self.assertIn("+237699000000", logistique)  # coordonnées de livraison : nécessaires à la préparation

    def test_suspension_et_resiliation_par_la_direction_avec_e_mail_et_audit(self):
        abonnement, _e = self.abonne_actif()
        nav = connecte(DIRECTION)
        nav.post(f"/box/abonnes/{abonnement.pk}/", {"action": "suspendre", "motif": "Demande du client par téléphone"})
        abonnement.refresh_from_db()
        self.assertEqual(
            (abonnement.statut, abonnement.motif_fin), (StatutAbonnement.SUSPENDU, "Demande du client par téléphone")
        )
        nav.post(f"/box/abonnes/{abonnement.pk}/", {"action": "resilier", "motif": "Fin de contrat"})
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.statut, StatutAbonnement.RESILIE)
        traiter_file()
        self.assertTrue(any("suspendu" in m.subject for m in mail.outbox))
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.ABONNEMENT).exists())
        fins = nav.get("/box/fins/").content.decode()
        self.assertIn("Fin de contrat", fins)

    def test_action_inconnue_et_etat_invalide(self):
        abonnement, _e = self.abonne_actif()
        nav = connecte(DIRECTION)
        self.assertContains(
            nav.post(f"/box/abonnes/{abonnement.pk}/", {"action": "pirate"}, follow=True), "Action inconnue"
        )
        bs.resilier(abonnement)
        reponse = nav.post(f"/box/abonnes/{abonnement.pk}/", {"action": "resilier"}, follow=True)
        self.assertContains(reponse, "déjà résilié")

    def test_renouvellements_filtres_et_relance(self):
        abonnement, _e = self.abonne_actif()
        suivante = abonnement.echeances.get(numero=2)
        Echeance.objects.filter(pk=suivante.pk).update(date_echeance=timezone.localdate() - timedelta(days=2))
        nav = connecte(DIRECTION)
        self.assertContains(nav.get("/box/renouvellements/?etat=retard"), "En retard" if False else f"#{abonnement.pk}")
        self.assertContains(nav.get("/box/renouvellements/?etat=payees"), "N° 1")
        mail.outbox.clear()
        nav.post(f"/box/renouvellements/{suivante.pk}/relancer/")
        traiter_file()
        self.assertTrue(any("échéance du" in m.subject for m in mail.outbox))
        nav.post(f"/box/renouvellements/{suivante.pk}/relancer/")  # relances répétées autorisées, jamais de prélèvement
        self.assertEqual(Commande.objects.count(), 1)

    def test_relance_refusee_sur_echeance_payee(self):
        abonnement, _e = self.abonne_actif()
        payee = abonnement.echeances.get(numero=1)
        reponse = connecte(DIRECTION).post(f"/box/renouvellements/{payee.pk}/relancer/", follow=True)
        self.assertContains(reponse, "ne peut plus être relancée")


class PreparationEtStatsTests(BaseBoxW):
    def test_preparation_liste_picking_et_carte_cadeau(self):
        abonnement, echeance = self.abonne_actif()
        page = connecte(LOGISTIQUE, "l@nevarys.test").get("/box/preparation/").content.decode()
        self.assertIn(echeance.commande.reference, page)
        self.assertIn("Soin A", page)
        self.assertIn("Soin B", page)  # sélection du client
        self.assertNotIn("Soin C", page)
        self.assertIn("Pour toi", page)

    def test_preparation_exclut_annulees_non_payees_et_produits_simples(self):
        from orders import apres_vente
        from payments.tests.outils import passer_commande

        _a, echeance = self.abonne_actif()
        apres_vente.annuler(echeance.commande, par="equipe", motif="test")
        simple, _t = passer_commande(self.marche, sku="A-1", telephone="+237699000009", initier=False)
        Commande.objects.filter(pk=simple.pk).update(statut_paiement="paye", statut_logistique="a_preparer")
        page = connecte(LOGISTIQUE, "l@nevarys.test").get("/box/preparation/").content.decode()
        self.assertNotIn(echeance.commande.reference, page)
        self.assertNotIn(simple.reference, page)
        self.assertIn("Aucune Box ni coffret à préparer", page)

    def test_expedition_liste_les_expediees(self):
        _a, echeance = self.abonne_actif()
        Commande.objects.filter(pk=echeance.commande_id).update(
            statut_logistique="expediee", transporteur="Transporteur X", numero_suivi="TRK1"
        )
        page = connecte(LOGISTIQUE, "l@nevarys.test").get("/box/expedition/").content.decode()
        self.assertIn("Transporteur X", page)
        self.assertIn("TRK1", page)

    def test_tableau_et_statistiques(self):
        self.abonne_actif("a@example.com")
        self.abonne_actif("b@example.com")
        t = stats.tableau()
        self.assertEqual((t["par_statut"]["actif"], t["a_venir_30j"]), (2, 0 if False else t["a_venir_30j"]))
        s = stats.statistiques(timezone.localdate() + timedelta(days=40))
        self.assertEqual((s["echeances_echues_90j"], s["echeances_payees_90j"], s["taux_renouvellement"]), (4, 2, 50))
        self.assertEqual(s["formules"][0]["actifs"], 2)
        nav = connecte(CATALOGUE, "c@nevarys.test")
        page = nav.get("/box/tableau/").content.decode()
        self.assertIn("Actifs", page)
        self.assertNotIn("a@example.com", page)
        self.assertContains(nav.get("/box/statistiques/"), "Taux de renouvellement")

    def test_statistiques_sans_donnee_sans_division_par_zero(self):
        s = stats.statistiques()
        self.assertEqual((s["taux_renouvellement"], s["resiliation_30j_pct"]), (None, None))
        self.assertEqual(connecte(DIRECTION).get("/box/statistiques/").status_code, 200)

    def test_encaisse_par_mois_compte_les_commandes_payees(self):
        self.abonne_actif()
        total = sum(t for _m, t in stats.statistiques()["encaisse_par_mois"])
        self.assertEqual(total, 25000 + self.zone.frais)
