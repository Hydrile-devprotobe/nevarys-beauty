"""Contrôle et transformation des images téléversées.

Seuls JPEG, PNG et WebP sont acceptés. L'image est décodée puis réencodée :
métadonnées (EXIF, GPS, profils) retirées, orientation appliquée. Les dérivés
sont recadrés au ratio 4:5 des fiches produit, en WebP.
"""

import hashlib
import io

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext as _
from PIL import Image, ImageOps, UnidentifiedImageError

from .models import Media
from .stockage import stockage

FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
RATIO = (4, 5)
LARGEURS = (320, 640, 1200)
QUALITE = 80
Image.MAX_IMAGE_PIXELS = 40_000_000  # protection contre les bombes de décompression


def _ouvrir(contenu):
    if len(contenu) > settings.NEVARYS_MEDIA_POIDS_MAX:
        raise ValidationError(_("Image trop lourde (10 Mo maximum)."))
    try:
        with Image.open(io.BytesIO(contenu)) as sonde:
            fmt = sonde.format
            sonde.verify()
        image = Image.open(io.BytesIO(contenu))
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError) as exc:
        raise ValidationError(_("Fichier illisible : utilisez une image JPEG, PNG ou WebP.")) from exc
    if fmt not in FORMATS:
        raise ValidationError(_("Format refusé : JPEG, PNG ou WebP uniquement."))
    if max(image.size) > settings.NEVARYS_MEDIA_COTE_MAX:
        raise ValidationError(_("Image trop grande (6000 px de côté maximum)."))
    if min(image.size) < 320:
        raise ValidationError(_("Image trop petite (320 px de côté minimum)."))
    image = ImageOps.exif_transpose(image)
    image = image.convert("RGBA" if image.mode in ("RGBA", "LA", "P") and fmt == "PNG" else "RGB")
    return image, fmt


def _recadrer(image):
    largeur, hauteur = image.size
    cible = RATIO[0] / RATIO[1]
    if largeur / hauteur > cible:
        nouvelle = round(hauteur * cible)
        gauche = (largeur - nouvelle) // 2
        return image.crop((gauche, 0, gauche + nouvelle, hauteur))
    nouvelle = round(largeur / cible)
    haut = (hauteur - nouvelle) // 2
    return image.crop((0, haut, largeur, haut + nouvelle))


def _webp(image):
    tampon = io.BytesIO()
    image.save(tampon, "WEBP", quality=QUALITE, method=6)  # aucune métadonnée transmise
    return tampon.getvalue()


@transaction.atomic
def importer(contenu, nom_origine, *, alt="", droits="", est_demo=False, auteur=None):
    image, fmt = _ouvrir(contenu)
    media = Media(
        nom_origine=nom_origine[:200],
        type_origine=fmt,
        largeur=image.width,
        hauteur=image.height,
        alt=alt,
        droits=droits,
        est_demo=est_demo,
        cree_par=auteur,
        empreinte=hashlib.sha256(contenu).hexdigest()[:12],
    )
    s = stockage()
    # Original réencodé (sans métadonnées), jamais servi tel quel.
    original = io.BytesIO()
    image.save(original, "PNG" if image.mode == "RGBA" else "JPEG", quality=92)
    s.enregistrer(f"originaux/{media.cle}.{'png' if image.mode == 'RGBA' else 'jpg'}", original.getvalue())
    recadree = _recadrer(image.convert("RGB"))
    derives = {}
    retenues = [lg for lg in LARGEURS if lg <= recadree.width]
    suivante = next((lg for lg in LARGEURS if lg > recadree.width), None)
    if suivante and (not retenues or recadree.width > retenues[-1]):
        retenues.append(suivante)  # plus grand dérivé, à la largeur réelle de l'image
    for largeur in retenues:
        cible = min(largeur, recadree.width)
        hauteur = round(cible * RATIO[1] / RATIO[0])
        derive = recadree.resize((cible, hauteur), Image.Resampling.LANCZOS)
        donnees = _webp(derive)
        s.enregistrer(f"derives/{media.cle}/{largeur}.webp", donnees)
        derives[str(largeur)] = {"l": cible, "h": hauteur, "octets": len(donnees)}
    media.derives = derives
    media.save()
    return media


def lire_derive(media, largeur):
    if str(largeur) not in media.derives:
        return None
    return stockage().lire(f"derives/{media.cle}/{largeur}.webp")
