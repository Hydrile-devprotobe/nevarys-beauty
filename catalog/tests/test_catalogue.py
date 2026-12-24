"""Modèle, publication et données de démonstration."""

import io

from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from catalog import publication
from catalog.models import Famille, Prix, Produit, Statut, Variante, ZoneLivraison
from inventory.models import MouvementStock
from operations.models import AuditEvent

from .fabriques import marche_cm, produit_complet


class ModeleTests(TestCase):
    def test_sku_unique_sans_tenir_compte_de_la_casse(self):
        produit = produit_complet(sku="ECLAT-30")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Variante.objects.create(produit=produit, sku="eclat-30", contenance="30 ml")
        doublon = Variante(produit=produit, sku="Eclat-30", contenance="50 ml")
        with self.assertRaisesMessage(ValidationError, "Ce SKU existe déjà"):
            doublon.validate_constraints()

    def test_sku_au_format_attendu(self):
        produit = produit_complet()
        with self.assertRaises(ValidationError):
            Variante(produit=produit, sku="sku avec espaces").full_clean()

    def test_prix_entier_strictement_positif(self):
        produit = produit_complet()
        variante = produit.variantes.get()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Prix.objects.filter(variante=variante).update(montant=0)

    def test_stock_jamais_negatif(self):
        variante = produit_complet().variantes.get()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Variante.objects.filter(pk=variante.pk).update(stock_physique=-1)

    def test_slug_stable_quand_le_nom_change(self):
        produit = produit_complet(slug="serum-eclat")
        produit.nom = "Sérum Éclat Intense"
        produit.save()
        produit.refresh_from_db()
        self.assertEqual(produit.slug, "serum-eclat")

    def test_reference_utilisee_jamais_supprimee(self):
        variante = produit_complet().variantes.get()
        self.assertTrue(MouvementStock.objects.filter(variante=variante).exists())
        from django.db.models import ProtectedError

        with self.assertRaises(ProtectedError):
            variante.delete()
        with self.assertRaises(ProtectedError):
            variante.produit.delete()


class PublicationTests(TestCase):
    def test_produit_incomplet_refuse(self):
        produit = produit_complet(avec_image=False)
        Produit.objects.filter(pk=produit.pk).update(inci="", precautions="")
        produit.refresh_from_db()
        with self.assertRaises(publication.PublicationRefusee) as refus:
            publication.publier(produit, None)
        self.assertIn("Liste INCI", refus.exception.manques)
        self.assertIn("Précautions", refus.exception.manques)
        self.assertTrue(any("visuel" in m for m in refus.exception.manques))
        produit.refresh_from_db()
        self.assertEqual(produit.statut, Statut.BROUILLON)
        self.assertTrue(AuditEvent.objects.filter(action="produit_refuse").exists())

    def test_cosmetique_exige_fonction_inci_quantite_precautions_dossier(self):
        produit = produit_complet()
        self.assertEqual(publication.manques(produit), [])
        for champ, libelle in (
            ("fonction", "Fonction"),
            ("inci", "Liste INCI"),
            ("precautions", "Précautions"),
            ("dossier_fournisseur", "Référence du dossier fournisseur"),
        ):
            with self.subTest(champ=champ):
                setattr(produit, champ, "")
                self.assertIn(libelle, publication.manques(produit))
                produit.refresh_from_db()
        produit.variantes.update(contenance="")
        self.assertIn("Quantité nette sur chaque variante", publication.manques(produit))

    def test_parfum_exige_format_notes_et_zone_autorisee(self):
        produit = produit_complet(slug="ambre", famille=Famille.PARFUM, sku="AMBRE-30")
        self.assertEqual(publication.manques(produit), [])
        produit.zones_autorisees.clear()
        self.assertIn("Autorisation de transport sur au moins une zone livrable", publication.manques(produit))
        produit.zones_autorisees.add(
            ZoneLivraison.objects.create(
                marche=marche_cm(), slug="non-validee", libelle="X", frais=1, delai="1 j", validee=False
            )
        )
        self.assertIn("Autorisation de transport sur au moins une zone livrable", publication.manques(produit))
        produit.concentration, produit.notes = "", ""
        manques = publication.manques(produit)
        self.assertIn("Format (concentration)", manques)
        self.assertIn("Notes approuvées", manques)

    def test_textile_exige_composition_tailles_et_guide(self):
        produit = produit_complet(slug="foulard", famille=Famille.TEXTILE, sku="FOULARD-M")
        self.assertEqual(publication.manques(produit), [])
        produit.composition, produit.guide_mesures = "", ""
        produit.variantes.update(taille="")
        self.assertEqual(
            set(publication.manques(produit)), {"Composition", "Taille sur chaque variante", "Guide des mesures"}
        )

    def test_prix_du_marche_actif_obligatoire(self):
        produit = produit_complet()
        Prix.objects.filter(variante__produit=produit).delete()
        self.assertTrue(any("Prix en XAF" in m for m in publication.manques(produit)))

    def test_publication_journalisee(self):
        produit = produit_complet()
        publication.publier(produit, None)
        produit.refresh_from_db()
        self.assertEqual(produit.statut, Statut.PUBLIE)
        self.assertIsNotNone(produit.publie_le)
        evenement = AuditEvent.objects.get(action="produit_publie")
        self.assertEqual(evenement.details["variantes"], ["SERUM-30"])

    @override_settings(NEVARYS_ENV="production")
    def test_fiche_de_demo_non_publiable_en_production(self):
        produit = produit_complet()
        produit.est_demo = True
        produit.save()
        self.assertTrue(any("démonstration" in m for m in publication.manques(produit)))


class DonneesDemoTests(TestCase):
    def test_seed_idempotent(self):
        call_command("nevarys_seed_demo", stdout=io.StringIO())
        compte = (Produit.objects.count(), Variante.objects.count(), MouvementStock.objects.count())
        call_command("nevarys_seed_demo", stdout=io.StringIO())
        self.assertEqual(compte, (Produit.objects.count(), Variante.objects.count(), MouvementStock.objects.count()))
        self.assertEqual(Produit.objects.filter(statut=Statut.PUBLIE).count(), 6)
        self.assertFalse(Produit.objects.filter(est_demo=False).exists())
        self.assertEqual(Produit.objects.get(slug="foulard-signature").statut, Statut.BROUILLON)
        for variante in Variante.objects.all():
            total = sum(variante.mouvements.values_list("quantite", flat=True))
            self.assertEqual(total, variante.stock_physique, variante.sku)

    def test_controles_groupes_identiques_et_a_requetes_constantes(self):
        """La page Catalogue contrôle toutes les fiches d'un coup : mêmes réponses, sans requête par fiche."""
        call_command("nevarys_seed_demo", stdout=io.StringIO())
        marche = marche_cm()
        Prix.objects.filter(variante__produit__slug="foulard-signature").delete()
        fiches = list(Produit.objects.select_related("categorie").prefetch_related("variantes"))
        self.assertGreater(len(fiches), 5)
        attendu = {p.pk: publication.controles(p, marche) for p in fiches}
        with self.assertNumQueries(4):
            donnees = publication.donnees_controles(fiches, marche)
            groupe = {p.pk: publication.controles(p, marche, donnees) for p in fiches}
        self.assertEqual(groupe, attendu)
        self.assertTrue(any(not c.ok for liste in groupe.values() for c in liste))

    @override_settings(NEVARYS_ENV="production")
    def test_seed_refuse_en_production(self):
        with self.assertRaisesMessage(CommandError, "refusées en production"):
            call_command("nevarys_seed_demo", stdout=io.StringIO())
        self.assertFalse(Produit.objects.exists())


class CatalogueInitialTests(TestCase):
    def test_import_recette_idempotent_et_sans_ecrasement(self):
        call_command("nevarys_seed_demo", stdout=io.StringIO())
        call_command("nevarys_catalogue_initial", "--publier", "--remplacer-demo", stdout=io.StringIO())
        reels = Produit.objects.filter(est_demo=False)
        self.assertGreater(reels.filter(statut=Statut.PUBLIE).count(), 30)
        self.assertFalse(Produit.objects.filter(est_demo=True).exclude(statut=Statut.ARCHIVE).exists())
        # Produits de grandes marques ou emballages à marque tierce : jamais publiés.
        for slug in ("smart-collection", "dior-poison", "valentino-born-in-roma"):
            self.assertEqual(Produit.objects.get(slug=slug).statut, Statut.BROUILLON)
        prix = Prix.objects.get(variante__sku="LAT-HAYAATI-100")
        prix.montant = 23500
        prix.save()
        compte = (Produit.objects.count(), MouvementStock.objects.count())
        call_command("nevarys_catalogue_initial", "--publier", "--remplacer-demo", stdout=io.StringIO())
        self.assertEqual(compte, (Produit.objects.count(), MouvementStock.objects.count()))
        self.assertEqual(Prix.objects.get(variante__sku="LAT-HAYAATI-100").montant, 23500)

    @override_settings(NEVARYS_ENV="production")
    def test_publication_refusee_en_production(self):
        with self.assertRaisesMessage(CommandError, "réservé à la recette"):
            call_command("nevarys_catalogue_initial", "--publier", stdout=io.StringIO())

    def test_photos_retouchees_remplacent_les_brutes_sauf_visuels_modifies(self):
        from media.models import Media
        from storefront.management.commands.nevarys_catalogue_initial import SOURCE, SOURCES_ANCIENNES

        call_command("nevarys_seed_demo", stdout=io.StringIO())
        call_command("nevarys_catalogue_initial", "--publier", stdout=io.StringIO())
        # Simule la première version : photos brutes ; une fiche dont l'équipe a changé un visuel.
        Media.objects.filter(source=SOURCE).update(source=SOURCES_ANCIENNES[0])
        modifiee = Produit.objects.get(slug="lattafa-mayar").images.first().media
        modifiee.source = "Photo studio NÉVARYS"
        modifiee.save()
        call_command("nevarys_catalogue_initial", "--publier", stdout=io.StringIO())
        hayaati = Produit.objects.get(slug="lattafa-hayaati")
        self.assertTrue(all(i.media.source == SOURCE for i in hayaati.images.select_related("media")))
        self.assertTrue(all(i.media.est_publie for i in hayaati.images.select_related("media")))
        self.assertEqual(Produit.objects.get(slug="lattafa-mayar").images.first().media.source, "Photo studio NÉVARYS")


class ListeSansVisuelTests(TestCase):
    def test_liste_catalogue_avec_fiche_sans_visuel(self):
        from accounts.roles import DIRECTION
        from accounts.tests.outils import client_workshop, connecter, creer_compte

        call_command("nevarys_seed_demo", stdout=io.StringIO())
        Produit.objects.get(slug="huile-satin")
        Produit.objects.create(
            nom="Fiche sans visuel",
            slug="fiche-sans-visuel",
            categorie=Produit.objects.get(slug="huile-satin").categorie,
            accroche="Test",
        )
        client = client_workshop()
        connecter(client, creer_compte(role=DIRECTION))
        reponse = client.get("/catalogue/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Fiche sans visuel")
