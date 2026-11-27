"""Recette du lot 4 : campagne d'accueil programmée puis retirée, heures de
changement de date (UTC / Africa/Douala), chevauchements, repli fiable."""

import re
import threading
import zoneinfo
from datetime import datetime, timedelta
from unittest import mock

from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from campaigns import services
from campaigns.models import Campagne, Etat, StatutCampagne
from catalog import publication
from catalog.models import Collection, CollectionProduit, Statut
from catalog.tests.fabriques import image_jpeg, marche_cm, produit_complet, zone
from media.models import StatutMedia
from media.templatetags.medias import url_derive
from media.traitement import importer
from operations.models import AuditEvent

DOUALA = zoneinfo.ZoneInfo("Africa/Douala")


def douala(*args):
    return datetime(*args, tzinfo=DOUALA)


def visuel_campagne(nom="ouverture.jpg"):
    return importer(
        image_jpeg(900, 1100, (60, 10, 70)),
        nom,
        alt="Sérum et crème sur pierre",
        source="Studio test",
        droits="Cession NÉVARYS, tous canaux",
        usage_campagnes=True,
    )


def collection_publiee(slug="rituel-eclat"):
    marche_cm()
    produit = produit_complet(slug=f"serum-{slug}", sku=f"SKU-{slug[:6].upper()}")
    publication.publier(produit, None)
    collection = Collection.objects.create(nom=slug.replace("-", " ").title(), slug=slug, statut=Statut.PUBLIE)
    CollectionProduit.objects.create(collection=collection, produit=produit)
    return collection


def campagne(collection, debut, fin, **kwargs):
    valeurs = {
        "nom": "Rituel Éclat — ouverture accueil",
        "titre": "La beauté, en signature.",
        "visuel": kwargs.pop("visuel", None) or visuel_campagne(),
        "collection": collection,
        "canal": "instagram",
        "debut": debut,
        "fin": fin,
    }
    return Campagne.objects.create(**{**valeurs, **kwargs})


def a(instant):
    """Fige l'horloge des services et des vues."""
    return mock.patch("django.utils.timezone.now", return_value=instant)


class ProgrammationEtRetraitTests(TestCase):
    def setUp(self):
        zone(marche_cm())
        self.collection = collection_publiee()
        self.debut = douala(2026, 12, 1, 8, 0)
        self.fin = douala(2026, 12, 31, 23, 59)
        self.campagne = campagne(self.collection, self.debut, self.fin)
        self.directrice = creer_compte(role=DIRECTION)

    def _accueil(self):
        return client_beauty().get("/").content.decode()

    def test_brouillon_jamais_visible_sur_beauty(self):
        with a(self.debut + timedelta(hours=1)):
            self.assertNotIn("data-campagne", self._accueil())
            self.assertIsNone(services.campagne_affichee())
            visuel = self.campagne.visuel
            self.assertEqual(visuel.statut, StatutMedia.PRIVE)
            url = url_derive(visuel, 640, "nevarys.urls_beauty")
            self.assertEqual(client_beauty().get(url).status_code, 404)  # visuel privé
            self.assertEqual(client_beauty().get(f"/campagnes/{self.campagne.pk}/apercu/").status_code, 404)

    def test_programmee_affichee_a_l_heure_puis_retiree(self):
        with a(douala(2026, 11, 22, 10, 0)):
            services.programmer(self.campagne, self.directrice)
        self.campagne.refresh_from_db()
        self.assertEqual(self.campagne.statut, StatutCampagne.PROGRAMMEE)
        self.assertEqual(self.campagne.visuel.statut, StatutMedia.PUBLIE)  # dérivés publiés à la programmation
        url = url_derive(self.campagne.visuel, 640, "nevarys.urls_beauty")
        with a(self.debut - timedelta(minutes=1)):
            self.assertEqual(self.campagne.etat(), Etat.A_VENIR)
            self.assertNotIn(f'data-campagne="{self.campagne.pk}"', self._accueil())
            self.assertEqual(client_beauty().get(url).status_code, 404)  # programmée, pas encore en ligne
        with a(self.debut):
            page = self._accueil()
            self.assertIn(f'data-campagne="{self.campagne.pk}"', page)
            self.assertIn("La beauté, en signature.", page)
            self.assertIn("/collection/rituel-eclat/", page)
            # Même motif que scripts/verifier_http.py (recette HTTP de la CI) : le visuel suit le texte.
            trouve = re.search(r'data-campagne="\d+".*?<img src="(/medias/[^"]+)"', page, re.DOTALL)
            self.assertIsNotNone(trouve)
            self.assertEqual(trouve.group(1), url)
            reponse = client_beauty().get(url)
            self.assertEqual(reponse.status_code, 200)
            self.assertIn("immutable", reponse["Cache-Control"])
        with a(self.debut + timedelta(days=2)):
            services.retirer(self.campagne, self.directrice, "Rupture fournisseur")
            self.assertNotIn("data-campagne", self._accueil())
            self.assertEqual(client_beauty().get(url).status_code, 404)  # plus rattaché à un contenu en ligne
        self.campagne.refresh_from_db()
        self.assertEqual(self.campagne.statut, StatutCampagne.RETIREE)
        self.assertEqual(self.campagne.fin, self.debut + timedelta(days=2))  # créneau libéré, historique gardé
        actions = list(AuditEvent.objects.filter(cible_type="campaigns.Campagne").values_list("action", flat=True))
        self.assertIn(AuditEvent.Action.CAMPAGNE_PROGRAMMEE, actions)
        self.assertIn(AuditEvent.Action.CAMPAGNE_RETIREE, actions)
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.MEDIA_PUBLIE).exists())

    def test_fin_prevue_retour_au_contenu_permanent(self):
        with a(douala(2026, 11, 22, 10, 0)):
            services.programmer(self.campagne, None)
        with a(self.fin - timedelta(seconds=1)):
            self.assertIn("data-campagne", self._accueil())
        self.campagne.refresh_from_db()
        with a(self.fin):
            page = self._accueil()
            self.assertNotIn("data-campagne", page)
            self.assertIn("titre-ouverture", page)  # contenu permanent
            self.assertEqual(self.campagne.etat(), Etat.TERMINEE)

    def test_publier_maintenant_et_motif_de_retrait_obligatoire(self):
        maintenant = douala(2026, 11, 25, 9, 30)
        with a(maintenant):
            services.publier_maintenant(self.campagne, self.directrice)
            self.campagne.refresh_from_db()
            self.assertEqual(self.campagne.debut, maintenant)
            self.assertEqual(services.campagne_affichee(), self.campagne)
            with self.assertRaises(services.CampagneRefusee):
                services.retirer(self.campagne, self.directrice, "  ")
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.CAMPAGNE_PUBLIEE).exists())

    def test_visuel_non_conforme_ou_destination_ineligible_refuses(self):
        sans_droits = importer(image_jpeg(), "x.jpg", alt="Texte", source="Source", droits="")
        non_campagne = importer(image_jpeg(), "y.jpg", alt="Texte", source="Source", droits="Droits")
        brouillon = Collection.objects.create(nom="Fêtes", slug="fetes", statut=Statut.BROUILLON)
        vide = Collection.objects.create(nom="Vide", slug="vide", statut=Statut.PUBLIE)
        cas = {
            "visuel sans droits": {"visuel": sans_droits},
            "visuel non autorisé en campagne": {"visuel": non_campagne},
            "collection en brouillon": {"collection": brouillon},
            "collection sans produit en vente": {"collection": vide},
        }
        for nom, surcharge in cas.items():
            with self.subTest(nom), a(douala(2026, 11, 22, 10, 0)):
                valeurs = {"collection": self.collection, **surcharge}
                c = campagne(valeurs.pop("collection"), douala(2027, 2, 1), douala(2027, 2, 2), nom=nom, **valeurs)
                with self.assertRaises(services.CampagneRefusee):
                    services.programmer(c, None)
                c.refresh_from_db()
                self.assertEqual(c.statut, StatutCampagne.BROUILLON)


class HeuresDeChangementDeDateTests(TestCase):
    """UTC+1 sans heure d'été : 00:00 à Douala = 23:00 UTC la veille."""

    def setUp(self):
        zone(marche_cm())
        self.collection = collection_publiee()

    def test_bascule_a_minuit_heure_de_douala(self):
        c = campagne(self.collection, douala(2026, 12, 1, 0, 0), douala(2027, 1, 1, 0, 0))
        self.assertEqual(
            c.debut.astimezone(zoneinfo.ZoneInfo("UTC")), datetime(2026, 11, 30, 23, 0, tzinfo=zoneinfo.ZoneInfo("UTC"))
        )
        with a(douala(2026, 11, 22)):
            services.programmer(c, None)
        reperes = [
            (douala(2026, 11, 30, 23, 59, 59), False),  # 22:59:59 UTC le 30/11
            (douala(2026, 12, 1, 0, 0), True),  # 23:00 UTC le 30/11 : déjà le 1er à Douala
            (douala(2026, 12, 31, 23, 59, 59), True),  # réveillon, 22:59:59 UTC
            (douala(2027, 1, 1, 0, 0), False),  # 23:00 UTC le 31/12 : fin
        ]
        for instant, attendu in reperes:
            with self.subTest(instant=instant.isoformat()):
                self.assertEqual(services.campagne_affichee(instant) is not None, attendu)

    def test_saisie_workshop_interpretee_a_douala_et_stockee_en_utc(self):
        compte = creer_compte(email="cat@nevarys.test", role=CATALOGUE)
        client = client_workshop()
        connecter(client, compte)
        visuel = visuel_campagne()
        reponse = client.post(
            "/campagnes/nouvelle/",
            {
                "nom": "Fêtes de fin d’année",
                "titre": "Offrir, simplement.",
                "collection": self.collection.pk,
                "visuel": visuel.pk,
                "debut": "2026-12-01T00:00",
                "fin": "2026-12-31T23:59",
                "canal": "whatsapp",
            },
        )
        c = Campagne.objects.get()
        self.assertRedirects(reponse, f"/campagnes/{c.pk}/", fetch_redirect_response=False)
        self.assertEqual(c.debut, datetime(2026, 11, 30, 23, 0, tzinfo=zoneinfo.ZoneInfo("UTC")))
        self.assertEqual(c.fin, datetime(2026, 12, 31, 22, 59, tzinfo=zoneinfo.ZoneInfo("UTC")))
        page = client.get(f"/campagnes/{c.pk}/").content.decode()
        self.assertIn("1 Déc 2026, 00:00", page)  # réaffiché en heure de Douala
        self.assertIn("utm_source=whatsapp&amp;utm_medium=messaging&amp;utm_campaign=fetes-de-fin-dannee", page)


class ChevauchementsTests(TestCase):
    def setUp(self):
        zone(marche_cm())
        self.collection = collection_publiee()
        self.visuel = visuel_campagne()
        self.premiere = campagne(self.collection, douala(2026, 12, 1, 8), douala(2026, 12, 10), visuel=self.visuel)
        with a(douala(2026, 11, 22)):
            services.programmer(self.premiere, None)

    def _programmer(self, debut, fin):
        c = campagne(self.collection, debut, fin, visuel=self.visuel, nom=f"Essai {debut:%d/%m %H:%M}")
        with a(douala(2026, 11, 22)):
            return services.programmer(c, None)

    def test_chevauchement_refuse_contigu_accepte(self):
        for debut, fin in (
            (douala(2026, 11, 28), douala(2026, 12, 1, 8, 1)),  # empiète d'une minute
            (douala(2026, 12, 5), douala(2026, 12, 6)),  # incluse
            (douala(2026, 11, 20), douala(2027, 1, 1)),  # englobante
        ):
            with self.subTest(debut=debut), self.assertRaisesMessage(services.CampagneRefusee, "Chevauchement"):
                self._programmer(debut, fin)
        self.assertEqual(self._programmer(douala(2026, 12, 10), douala(2026, 12, 20)).statut, "programmee")
        self.assertEqual(self._programmer(douala(2026, 11, 25), douala(2026, 12, 1, 8)).statut, "programmee")

    def test_campagne_retiree_libere_le_creneau(self):
        with a(douala(2026, 11, 23)):
            services.retirer(self.premiere, None, "Report")
        self.assertEqual(self._programmer(douala(2026, 12, 2), douala(2026, 12, 4)).statut, "programmee")

    def test_contrainte_d_exclusion_en_base(self):
        intrus = campagne(self.collection, douala(2026, 12, 3), douala(2026, 12, 4), visuel=self.visuel)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Campagne.objects.filter(pk=intrus.pk).update(statut=StatutCampagne.PROGRAMMEE)


class ProgrammationsSimultaneesTests(TransactionTestCase):
    """Deux programmations concurrentes sur le même créneau : une seule passe."""

    def test_une_seule_programmation_gagne(self):
        zone(marche_cm())
        collection = collection_publiee()
        visuel = visuel_campagne()
        a1 = campagne(collection, douala(2027, 3, 1), douala(2027, 3, 8), visuel=visuel, nom="A")
        b1 = campagne(collection, douala(2027, 3, 5), douala(2027, 3, 12), visuel=visuel, nom="B")
        resultats, barriere = [], threading.Barrier(2)

        def programmer(c):
            try:
                barriere.wait()
                services.programmer(c, None)
                resultats.append("ok")
            except services.CampagneRefusee:
                resultats.append("refus")
            finally:
                connection.close()

        fils = [threading.Thread(target=programmer, args=(c,)) for c in (a1, b1)]
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        self.assertEqual(sorted(resultats), ["ok", "refus"])
        self.assertEqual(Campagne.objects.filter(statut=StatutCampagne.PROGRAMMEE).count(), 1)


class RepliTests(TestCase):
    def setUp(self):
        zone(marche_cm())
        self.collection = collection_publiee()
        self.campagne = campagne(self.collection, douala(2026, 12, 1), douala(2026, 12, 31))
        with a(douala(2026, 11, 22)):
            services.programmer(self.campagne, None)
        self.pendant = douala(2026, 12, 15, 12)

    def test_collection_retiree_affiche_le_contenu_permanent(self):
        with a(self.pendant):
            self.assertIn("data-campagne", client_beauty().get("/").content.decode())
            self.collection.statut = Statut.BROUILLON
            self.collection.save()
            reponse = client_beauty().get("/")
            self.assertEqual(reponse.status_code, 200)
            page = reponse.content.decode()
            self.assertNotIn("data-campagne", page)
            self.assertNotIn("/collection/rituel-eclat/", page)
            self.assertIn("titre-ouverture", page)
            url = url_derive(self.campagne.visuel, 640, "nevarys.urls_beauty")
            self.assertEqual(client_beauty().get(url).status_code, 404)
            # Campagne toujours en période côté WORKSHOP, signalée comme non affichée.
            self.assertIsNotNone(services.campagne_en_periode())
            self.assertIsNone(services.campagne_affichee())

    def test_produits_de_la_collection_retires_ou_visuel_expire(self):
        with a(self.pendant):
            for produit in self.collection.produits.all():
                publication.archiver(produit, None)
            self.assertIsNone(services.campagne_affichee())
        Collection.objects.filter(pk=self.collection.pk).update(statut=Statut.PUBLIE)
        for produit in self.collection.produits.all():
            publication.publier(produit, None)
        visuel = self.campagne.visuel
        visuel.droits_fin = timezone.localdate() - timedelta(days=1)
        visuel.save()
        with a(self.pendant):
            self.assertIsNone(services.campagne_affichee())  # droits expirés : repli

    def test_campagne_produit_repli_si_produit_archive(self):
        produit = produit_complet(slug="ambre", sku="AMBRE-30")
        publication.publier(produit, None)
        c = campagne(None, douala(2027, 1, 5), douala(2027, 1, 10), produit=produit, nom="Ambre")
        with a(douala(2026, 11, 22)):
            services.programmer(c, None)
        with a(douala(2027, 1, 6)):
            self.assertIn("/produit/ambre/", client_beauty().get("/").content.decode())
            publication.archiver(produit, None)
            self.assertNotIn("/produit/ambre/", client_beauty().get("/").content.decode())


class DroitsCampagnesTests(TestCase):
    def setUp(self):
        zone(marche_cm())
        self.collection = collection_publiee()
        self.campagne = campagne(self.collection, douala(2027, 2, 1), douala(2027, 2, 8))

    def test_logistique_sans_acces_et_apercu_prive(self):
        logistique = client_workshop()
        connecter(logistique, creer_compte(email="l@nevarys.test", role=LOGISTIQUE))
        for url in ("/campagnes/", f"/campagnes/{self.campagne.pk}/", f"/campagnes/{self.campagne.pk}/apercu/"):
            self.assertEqual(logistique.get(url).status_code, 403)
        self.assertEqual(
            logistique.post(f"/campagnes/{self.campagne.pk}/action/", {"action": "publier"}).status_code, 403
        )
        catalogue = client_workshop()
        connecter(catalogue, creer_compte(email="c@nevarys.test", role=CATALOGUE))
        apercu = catalogue.get(f"/campagnes/{self.campagne.pk}/apercu/")
        self.assertContains(apercu, "La beauté, en signature.")  # brouillon visible en aperçu privé
        self.assertContains(apercu, "APERÇU")
        self.assertNotIn("data-campagne", client_beauty().get("/").content.decode())

    def test_actions_workshop_tracees(self):
        catalogue = client_workshop()
        compte = creer_compte(email="c@nevarys.test", role=CATALOGUE)
        connecter(catalogue, compte)
        url = f"/campagnes/{self.campagne.pk}/action/"
        catalogue.post(url, {"action": "programmer"})
        self.campagne.refresh_from_db()
        self.assertEqual(self.campagne.statut, StatutCampagne.PROGRAMMEE)
        catalogue.post(url, {"action": "deprogrammer"})
        self.campagne.refresh_from_db()
        self.assertEqual(self.campagne.statut, StatutCampagne.BROUILLON)
        catalogue.post(url, {"action": "publier"})
        catalogue.post(url, {"action": "retirer", "motif": "Erreur de visuel"})
        self.campagne.refresh_from_db()
        self.assertEqual(self.campagne.statut, StatutCampagne.RETIREE)
        evenements = AuditEvent.objects.filter(cible_type="campaigns.Campagne", acteur=compte)
        self.assertEqual(
            sorted(evenements.values_list("action", flat=True)),
            sorted(["campagne_programmee", "campagne_modifiee", "campagne_publiee", "campagne_retiree"]),
        )


class MiseEnAvantMobileTests(TestCase):
    """L'application reçoit la même ouverture que l'accueil web (GET /catalog → featured)."""

    def test_campagne_puis_repli_dans_le_catalogue_mobile(self):
        zone(marche_cm())
        collection = collection_publiee()
        c = campagne(collection, douala(2026, 12, 1), douala(2026, 12, 31))
        with a(douala(2026, 11, 22)):
            services.programmer(c, None)
            self.assertNotIn("featured", client_beauty().get("/api/catalog").json())  # rien de mis en avant
        with a(douala(2026, 12, 2)):
            ouverture = client_beauty().get("/api/catalog").json()["featured"]
            self.assertEqual(
                (ouverture["title"], ouverture["collectionId"]), ("La beauté, en signature.", "rituel-eclat")
            )
            self.assertIn(f"/medias/{c.visuel.cle}/", ouverture["imageUrl"])
            collection.statut = Statut.BROUILLON
            collection.save()
            self.assertNotIn("featured", client_beauty().get("/api/catalog").json())  # repli
