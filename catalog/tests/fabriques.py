"""Fabriques de données de test pour le catalogue."""

import io

from PIL import Image

from catalog.models import Categorie, Famille, ImageProduit, Marche, Prix, Produit, Variante, ZoneLivraison
from inventory.models import TypeMouvement
from inventory.services import ajuster
from media.traitement import importer


def image_jpeg(largeur=500, hauteur=650, couleur=(92, 29, 100), exif=None):
    tampon = io.BytesIO()
    image = Image.new("RGB", (largeur, hauteur), couleur)
    if exif is not None:
        image.save(tampon, "JPEG", exif=exif)
    else:
        image.save(tampon, "JPEG")
    return tampon.getvalue()


def marche_cm():
    marche, _ = Marche.objects.get_or_create(
        code="CM",
        defaults={
            "nom": "Cameroun",
            "devise": "XAF",
            "libelle_devise": "FCFA",
            "actif": True,
            "operateurs": ["mtn", "orange"],
        },
    )
    return marche


def zone(marche, slug="douala-test", frais=1500, validee=True):
    return ZoneLivraison.objects.get_or_create(
        marche=marche,
        slug=slug,
        defaults={"libelle": slug.split("-")[0].capitalize(), "frais": frais, "delai": "24 h", "validee": validee},
    )[0]


def categorie(famille=Famille.COSMETIQUE):
    slug = {"cosmetique": "soins", "parfum": "parfums", "textile": "vestiaire"}[famille]
    return Categorie.objects.get_or_create(slug=slug, defaults={"nom": slug.capitalize(), "famille": famille})[0]


def visuel(alt="Flacon prune sur pierre", droits="Photographe test, cession NÉVARYS"):
    return importer(image_jpeg(), "test.jpg", alt=alt, source=droits, droits=droits)


def produit_complet(
    slug="serum-test", famille=Famille.COSMETIQUE, sku="SERUM-30", montant=14500, stock=5, marche=None, avec_image=True
):
    marche = marche or marche_cm()
    champs = {
        "nom": slug.replace("-", " ").title(),
        "categorie": categorie(famille),
        "accroche": "Description courte de test.",
    }
    if famille in (Famille.COSMETIQUE, Famille.PARFUM):
        champs.update(
            fonction="Hydratant", inci="Aqua, Glycerin", precautions="Usage externe.", dossier_fournisseur="DOSSIER-T-1"
        )
    if famille == Famille.PARFUM:
        champs.update(concentration="Eau de parfum", notes="Ambre, vanille")
    if famille == Famille.TEXTILE:
        champs.update(composition="100 % coton", guide_mesures="Longueur 90 cm")
    produit = Produit.objects.create(slug=slug, **champs)
    variante = Variante.objects.create(
        produit=produit,
        sku=sku,
        contenance="30 ml" if famille != "textile" else "",
        taille="M" if famille == "textile" else "",
    )
    Prix.objects.create(variante=variante, marche=marche, montant=montant)
    if famille == Famille.PARFUM:
        produit.zones_autorisees.add(zone(marche))
    if stock:
        ajuster(variante.pk, stock, TypeMouvement.CORRECTION, "Stock de test")
    if avec_image:
        ImageProduit.objects.create(produit=produit, media=visuel())
    return produit
