"""Recette du lot 4 : images corrompues ou actives refusées, droits média,
publication versionnée, retrait effectif, adaptateur GCS, orphelins."""

import io
import json
import shutil
import tempfile
import threading
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from PIL import Image

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from catalog import publication
from catalog.tests.fabriques import image_jpeg, marche_cm, produit_complet, zone
from media import services
from media.models import Media, StatutMedia
from media.stockage import ObjetIntrouvable, StockageGCS, stockage, stockage_public
from media.templatetags.medias import url_derive
from media.traitement import VERROU_CONVERSION, ConversionOccupee, importer
from operations.models import AuditEvent


class StockageIsole:
    """Espaces privé et public vides, propres à chaque test."""

    def setUp(self):
        super().setUp()
        racines = {nom: tempfile.mkdtemp(prefix="nevarys-test-") for nom in ("prive", "public")}
        reglages = override_settings(
            NEVARYS_MEDIA_ROOT=Path(racines["prive"]), NEVARYS_MEDIA_PUBLIC_ROOT=Path(racines["public"])
        )
        reglages.enable()
        self.addCleanup(reglages.disable)
        for racine in racines.values():
            self.addCleanup(shutil.rmtree, racine, True)


def documente(**kwargs):
    valeurs = {"alt": "Flacon prune", "source": "Studio test", "droits": "Cession NÉVARYS"}
    return importer(image_jpeg(), "visuel.jpg", **{**valeurs, **kwargs})


class FichiersRefusesTests(StockageIsole, TestCase):
    def test_images_corrompues_actives_ou_animees_refusees(self):
        jpeg = image_jpeg()
        webp_anime = io.BytesIO()
        images = [Image.new("RGB", (400, 500), c) for c in ("red", "blue")]
        images[0].save(webp_anime, "WEBP", save_all=True, append_images=images[1:])
        png_anime = io.BytesIO()
        images[0].save(png_anime, "PNG", save_all=True, append_images=images[1:])
        cas = {
            "JPEG tronqué": (jpeg[: len(jpeg) // 2], "illisible"),
            "en-tête PNG suivi de déchets": (b"\x89PNG\r\n\x1a\n" + b"\x00" * 400, "illisible"),
            "SVG avec script": (
                b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
                "illisible",
            ),
            "HTML déguisé en JPEG": (b"<html><body onload=alert(1)></body></html>", "illisible"),
            "WebP animé": (webp_anime.getvalue(), "animées"),
            "PNG animé": (png_anime.getvalue(), "animées"),
        }
        for nom, (contenu, message) in cas.items():
            with self.subTest(nom), self.assertRaisesMessage(ValidationError, message):
                importer(contenu, "image.jpg")
        self.assertFalse(Media.objects.exists())
        self.assertEqual(stockage().lister(), [])  # rien n'a été écrit

    def test_televersement_workshop_affiche_l_erreur(self):
        client = client_workshop()
        connecter(client, creer_compte(email="c@nevarys.test", role=CATALOGUE))
        corrompu = SimpleUploadedFile("photo.jpg", image_jpeg()[:300], content_type="image/jpeg")
        reponse = client.post("/medias/", {"fichier": corrompu, "usage_site": "on"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'role="alert"')
        self.assertFalse(Media.objects.exists())


class PublicationTests(StockageIsole, TestCase):
    def setUp(self):
        super().setUp()
        zone(marche_cm())

    def test_publication_exige_la_documentation(self):
        for manque, kwargs in (
            ("texte alternatif", {"alt": ""}),
            ("auteur ou source", {"source": ""}),
            ("droits", {"droits": ""}),
            ("usage site", {"usage_site": False}),
        ):
            with self.subTest(manque), self.assertRaisesMessage(ValidationError, manque):
                services.publier(documente(**kwargs))
        media = documente()
        media.droits_fin = timezone.localdate() - timedelta(days=1)
        media.save()
        with self.assertRaisesMessage(ValidationError, "droits expirés"):
            services.publier(media)

    def test_espace_public_ne_recoit_que_des_derives_versionnes(self):
        media = services.publier(documente(), None)
        publics = stockage_public().lister()
        self.assertEqual(publics, sorted(f"derives/{media.cle}/{media.empreinte}/{lg}.webp" for lg in media.tailles()))
        self.assertFalse(any(nom.startswith("originaux/") for nom in publics))
        self.assertTrue(any(nom.startswith("originaux/") for nom in stockage().lister()))
        self.assertEqual(AuditEvent.objects.filter(action=AuditEvent.Action.MEDIA_PUBLIE).count(), 1)
        services.publier(media, None)  # idempotent, pas de second événement
        self.assertEqual(AuditEvent.objects.filter(action=AuditEvent.Action.MEDIA_PUBLIE).count(), 1)

    def test_publie_mais_non_utilise_reste_inaccessible(self):
        media = services.publier(documente(), None)
        self.assertEqual(client_beauty().get(url_derive(media, 320, "nevarys.urls_beauty")).status_code, 404)

    def test_retrait_supprime_les_objets_et_invalide_l_adresse(self):
        produit = produit_complet()
        publication.publier(produit, None)
        media = produit.images.get().media
        media.refresh_from_db()
        url = url_derive(media, 640, "nevarys.urls_beauty")
        self.assertEqual(client_beauty().get(url).status_code, 200)
        with self.assertRaisesMessage(services.RetraitRefuse, "encore utilisé en ligne"):
            services.retirer(media, None, motif="Test")
        with self.assertRaisesMessage(services.RetraitRefuse, "motif"):
            services.retirer(media, None, motif="", force=True)
        services.retirer(media, None, motif="Demande du photographe", force=True)
        media.refresh_from_db()
        self.assertEqual(media.statut, StatutMedia.PRIVE)
        self.assertEqual(stockage_public().lister(), [])
        self.assertEqual(client_beauty().get(url).status_code, 404)
        self.assertNotContains(client_beauty().get(f"/produit/{produit.slug}/"), "/medias/")  # repli sans image
        evenement = AuditEvent.objects.get(action=AuditEvent.Action.MEDIA_RETIRE)
        self.assertTrue(evenement.details["exceptionnel"])
        services.publier(media, None)  # republié : nouvelle version
        media.refresh_from_db()
        self.assertEqual(client_beauty().get(url).status_code, 404)  # l'ancienne URL ne revit pas
        self.assertEqual(client_beauty().get(url_derive(media, 640, "nevarys.urls_beauty")).status_code, 200)

    def test_droits_expires_retirent_l_image_de_beauty(self):
        produit = produit_complet()
        publication.publier(produit, None)
        media = produit.images.get().media
        media.refresh_from_db()
        url = url_derive(media, 640, "nevarys.urls_beauty")
        Media.objects.filter(pk=media.pk).update(droits_fin=timezone.localdate() - timedelta(days=1))
        self.assertEqual(client_beauty().get(url).status_code, 404)
        self.assertIsNone(client_beauty().get("/api/catalog").json()["products"][0]["imageUrl"])


class DroitsMediasTests(TestCase):
    def setUp(self):
        self.media = documente()
        self.url_detail = f"/medias/{self.media.cle}/"

    def _client(self, role, email):
        client = client_workshop()
        connecter(client, creer_compte(email=email, role=role))
        return client

    def test_originaux_et_apercus_reserves_a_l_equipe_autorisee(self):
        apercu = url_derive(self.media, 320, "nevarys.urls_workshop")
        self.assertEqual(client_workshop().get(apercu).status_code, 302)  # anonyme
        logistique = self._client(LOGISTIQUE, "l@nevarys.test")
        self.assertEqual(logistique.get(apercu).status_code, 404)
        for url in ("/medias/", self.url_detail):
            self.assertEqual(logistique.get(url).status_code, 403)
        self.assertEqual(logistique.post(f"{self.url_detail}publier/").status_code, 403)
        catalogue = self._client(CATALOGUE, "c@nevarys.test")
        reponse = catalogue.get(apercu)
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("no-store", reponse["Cache-Control"])
        self.assertEqual(client_beauty().get(apercu).status_code, 404)  # privé sur BEAUTY
        self.assertEqual(client_beauty().get(f"/medias/{self.media.cle}/").status_code, 404)

    def test_parcours_documenter_publier_retirer(self):
        catalogue = self._client(CATALOGUE, "c@nevarys.test")
        media = importer(image_jpeg(), "brut.jpg")
        url = f"/medias/{media.cle}/"
        self.assertContains(catalogue.get(url), "Avant publication")
        catalogue.post(f"{url}publier/")
        media.refresh_from_db()
        self.assertEqual(media.statut, StatutMedia.PRIVE)  # refus : non documenté
        catalogue.post(
            url,
            {
                "action": "documenter",
                "alt": "Pot de crème ouvert",
                "source": "Studio test",
                "droits": "Cession",
                "usage_site": "on",
            },
        )
        catalogue.post(f"{url}publier/")
        media.refresh_from_db()
        self.assertEqual(media.statut, StatutMedia.PUBLIE)
        reponse = catalogue.post(url, {"action": "documenter", "alt": "", "source": "x", "droits": "y"})
        self.assertContains(reponse, "reste documenté")  # un visuel publié ne perd pas sa documentation
        self.assertEqual(catalogue.post(f"{url}retirer/", {"motif": "x", "exceptionnel": "1"}).status_code, 403)
        catalogue.post(f"{url}retirer/", {"motif": "Remplacé par une nouvelle photo"})
        media.refresh_from_db()
        self.assertEqual(media.statut, StatutMedia.PRIVE)

    def test_retrait_exceptionnel_reserve_a_la_direction(self):
        zone(marche_cm())
        produit = produit_complet()
        publication.publier(produit, None)
        media = produit.images.get().media
        catalogue = self._client(CATALOGUE, "c@nevarys.test")
        catalogue.post(f"/medias/{media.cle}/retirer/", {"motif": "Droits contestés"})
        media.refresh_from_db()
        self.assertEqual(media.statut, StatutMedia.PUBLIE)  # refus : encore en ligne
        direction = self._client(DIRECTION, "d@nevarys.test")
        direction.post(f"/medias/{media.cle}/retirer/", {"motif": "Droits contestés", "exceptionnel": "1"})
        media.refresh_from_db()
        self.assertEqual(media.statut, StatutMedia.PRIVE)

    def test_liste_paginee(self):
        for i in range(25):
            Media.objects.create(nom_origine=f"m{i}.jpg", type_origine="JPEG", largeur=800, hauteur=1000, empreinte="x")
        catalogue = self._client(CATALOGUE, "c@nevarys.test")
        self.assertContains(catalogue.get("/medias/"), "Page 1 sur 2")
        self.assertContains(catalogue.get("/medias/?page=2"), "Page 2 sur 2")
        self.assertContains(catalogue.get("/medias/?filtre=incomplet"), "m3.jpg")


class OrphelinsTests(StockageIsole, TestCase):
    def test_rapport_puis_suppression_ciblee(self):
        media = services.publier(documente(), None)
        stockage().enregistrer("originaux/00000000-0000-4000-8000-000000000000.jpg", b"x")
        perime = f"derives/{media.cle}/ancienne/640.webp"
        stockage_public().enregistrer(perime, b"x")
        stockage().supprimer(f"derives/{media.cle}/320.webp")
        sortie = io.StringIO()
        call_command("nevarys_medias_orphelins", "--json", stdout=sortie)
        rapport = json.loads(sortie.getvalue())
        self.assertEqual(rapport["prives_orphelins"], ["originaux/00000000-0000-4000-8000-000000000000.jpg"])
        self.assertEqual(rapport["publics_orphelins"], [perime])
        self.assertEqual(rapport["fichiers_manquants"][0]["objets"], [f"derives/{media.cle}/320.webp"])
        self.assertEqual(rapport["inutilises"][0]["media"], str(media.cle))
        call_command("nevarys_medias_orphelins", stdout=io.StringIO())  # rapport seul
        self.assertIn(perime, stockage_public().lister())
        with self.assertRaisesMessage(CommandError, "--espace"):
            call_command("nevarys_medias_orphelins", "--supprimer", perime, stdout=io.StringIO())
        valide = f"derives/{media.cle}/{media.empreinte}/640.webp"
        with self.assertRaisesMessage(CommandError, "refusée"):
            call_command("nevarys_medias_orphelins", "--espace", "public", "--supprimer", valide, stdout=io.StringIO())
        self.assertIn(valide, stockage_public().lister())
        call_command("nevarys_medias_orphelins", "--espace", "public", "--supprimer", perime, stdout=io.StringIO())
        self.assertNotIn(perime, stockage_public().lister())
        self.assertIn(valide, stockage_public().lister())
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.MEDIA_NETTOYE).exists())


class Reponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


@override_settings(NEVARYS_GCS_BUCKET_PRIVE="prive-fictif", NEVARYS_GCS_BUCKET_PUBLIC="public-fictif")
class StockageGCSTests(TestCase):
    def _reponses(self, *corps):
        jeton = Reponse(json.dumps({"access_token": "jeton-vm", "expires_in": 3600}).encode())
        return [jeton, *(Reponse(c) for c in corps)]

    def test_identifiants_de_la_vm_et_buckets_distincts(self):
        with mock.patch("urllib.request.urlopen", side_effect=self._reponses(b"{}", b"donnees")) as appel:
            gcs = StockageGCS("public")
            gcs.enregistrer("derives/a/v1/640.webp", b"webp", "image/webp")
            self.assertEqual(gcs.lire("derives/a/v1/640.webp"), b"donnees")
        metadonnees, envoi, lecture = (c.args[0] for c in appel.call_args_list)
        self.assertEqual(metadonnees.get_header("Metadata-flavor"), "Google")
        self.assertIn("metadata.google.internal", metadonnees.full_url)
        self.assertIn("/b/public-fictif/o?uploadType=media&name=derives%2Fa%2Fv1%2F640.webp", envoi.full_url)
        self.assertEqual(envoi.get_header("Authorization"), "Bearer jeton-vm")
        self.assertEqual(envoi.get_header("Content-type"), "image/webp")
        self.assertTrue(lecture.full_url.endswith("/b/public-fictif/o/derives%2Fa%2Fv1%2F640.webp?alt=media"))
        self.assertEqual(StockageGCS("prive").bucket, "prive-fictif")

    def test_objet_absent_et_liste_paginee(self):
        import urllib.error

        absent = urllib.error.HTTPError("https://storage.googleapis.com", 404, "x", {}, io.BytesIO(b"{}"))
        pages = [
            json.dumps({"items": [{"name": "b"}], "nextPageToken": "p2"}).encode(),
            json.dumps({"items": [{"name": "a"}]}).encode(),
        ]
        with mock.patch("urllib.request.urlopen", side_effect=[*self._reponses(), absent, *map(Reponse, pages)]):
            gcs = StockageGCS("prive")
            with self.assertRaises(ObjetIntrouvable):
                gcs.lire("originaux/x.jpg")
            self.assertEqual(gcs.lister("derives/"), ["a", "b"])

    @override_settings(NEVARYS_GCS_BUCKET_PUBLIC="")
    def test_bucket_manquant_refuse(self):
        with self.assertRaises(ValueError):
            StockageGCS("public")


class VerrouConversionTests(TransactionTestCase):
    """Une seule conversion lourde à la fois, même entre processus."""

    @override_settings(NEVARYS_MEDIA_VERROU_SECONDES=1)
    def test_conversion_refusee_si_une_autre_est_en_cours(self):
        tenu, liberer = threading.Event(), threading.Event()

        def autre_conversion():
            from django.db import connection as autre
            from django.db import transaction

            with transaction.atomic(), autre.cursor() as curseur:
                curseur.execute("SELECT pg_advisory_xact_lock(%s)", [VERROU_CONVERSION])
                tenu.set()
                liberer.wait(10)
            autre.close()

        fil = threading.Thread(target=autre_conversion)
        fil.start()
        tenu.wait(10)
        try:
            with self.assertRaisesMessage(ConversionOccupee, "en cours de conversion"):
                importer(image_jpeg(), "attente.jpg")
        finally:
            liberer.set()
            fil.join()
        self.assertIsNotNone(importer(image_jpeg(), "ensuite.jpg").pk)
        connection.close()


class RattrapageTests(StockageIsole, TestCase):
    def test_publie_seulement_les_visuels_documentes_en_ligne(self):
        zone(marche_cm())
        produit = produit_complet()
        publication.publier(produit, None)
        media = produit.images.get().media
        Media.objects.filter(pk=media.pk).update(statut=StatutMedia.PRIVE)  # base antérieure au lot 4
        inutilise = documente()
        sortie = io.StringIO()
        call_command("nevarys_medias_rattraper", stdout=sortie)
        self.assertIn("À publier", sortie.getvalue())
        media.refresh_from_db()
        self.assertEqual(media.statut, StatutMedia.PRIVE)  # simulation par défaut
        call_command("nevarys_medias_rattraper", "--executer", stdout=io.StringIO())
        media.refresh_from_db()
        inutilise.refresh_from_db()
        self.assertEqual((media.statut, inutilise.statut), (StatutMedia.PUBLIE, StatutMedia.PRIVE))
