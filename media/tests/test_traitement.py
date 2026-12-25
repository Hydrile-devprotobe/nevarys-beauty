"""Import des images : formats, limites, métadonnées et dérivés 4:5."""

import io
from unittest import mock

from django.core.exceptions import ValidationError
from django.test import TestCase
from PIL import Image

from catalog.tests.fabriques import image_jpeg
from media.stockage import stockage
from media.traitement import importer, lire_derive


class TraitementTests(TestCase):
    def test_derives_webp_au_ratio_4_5(self):
        media = importer(image_jpeg(900, 700), "paysage.jpg", alt="Test", source="Test", droits="Test")
        self.assertEqual(media.tailles(), [320, 640])
        for largeur in media.tailles():
            image = Image.open(io.BytesIO(lire_derive(media, largeur)))
            self.assertEqual(image.format, "WEBP")
            self.assertEqual(image.width * 5, image.height * 4)
        self.assertTrue(media.publiable)

    def test_metadonnees_retirees(self):
        exif = Image.Exif()
        exif[0x010F] = "Appareil secret"  # fabricant
        exif[0x8825] = {2: (4.0, 3.0, 0.0)}  # GPS
        media = importer(image_jpeg(exif=exif.tobytes()), "gps.jpg")
        derive = Image.open(io.BytesIO(lire_derive(media, 320)))
        self.assertFalse(derive.getexif())
        original = stockage().lire(f"originaux/{media.cle}.jpg")
        self.assertNotIn(b"Appareil secret", original)

    def test_formats_et_limites(self):
        gif = io.BytesIO()
        Image.new("RGB", (400, 500)).save(gif, "GIF")
        for contenu, message in (
            (gif.getvalue(), "Format refusé"),
            (b"pas une image", "Fichier illisible"),
            (image_jpeg(200, 200), "trop petite"),
            (b"0" * (11 * 1024 * 1024), "trop lourde"),
        ):
            with self.subTest(message=message), self.assertRaisesMessage(ValidationError, message):
                importer(contenu, "x")

    def test_les_autres_decodeurs_ne_sont_jamais_sollicites(self):
        """E02-M : un format refusé n'atteint aucun décodeur (surface des bibliothèques embarquées de Pillow)."""
        tiff = io.BytesIO()
        Image.new("RGB", (400, 500)).save(tiff, "TIFF")
        interdit = AssertionError("décodeur TIFF sollicité")
        with mock.patch("PIL.TiffImagePlugin.TiffImageFile._open", side_effect=interdit):
            with self.assertRaisesMessage(ValidationError, "Format refusé"):
                importer(tiff.getvalue(), "x.tif")

    def test_visuel_sans_alt_ou_droits_non_publiable(self):
        self.assertFalse(importer(image_jpeg(), "a.jpg", droits="X").publiable)
        self.assertFalse(importer(image_jpeg(), "b.jpg", alt="X").publiable)
