"""Données de démonstration (recette et local uniquement).

Explicite, idempotente et verrouillée hors production : refusée si
NEVARYS_ENV vaut « production ». Toutes les fiches, zones et visuels créés
portent le drapeau « démonstration » et sont étiquetés sur BEAUTY.
"""

import io
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from PIL import Image, ImageDraw, ImageFont

from catalog.models import (
    Categorie,
    ClasseFiscale,
    Collection,
    CollectionProduit,
    Famille,
    ImageProduit,
    Marche,
    Prix,
    Produit,
    Statut,
    Variante,
    ZoneLivraison,
)
from catalog.publication import publier
from inventory.models import LotFournisseur, TypeMouvement
from inventory.services import ajuster, recevoir_lot
from media.traitement import importer
from operations.models import AuditEvent, journaliser

DOSSIER = Path(__file__).resolve().parents[3] / "catalog" / "demo"
SOURCE = "Visuel généré pour la démonstration NÉVARYS"
DROITS = "Visuel généré — démonstration uniquement, à remplacer par les photos réelles"

CATEGORIES = [
    ("soins", "Soins", Famille.COSMETIQUE, 1, "Soins visage et corps NÉVARYS, livrés à Douala et Yaoundé."),
    ("parfums", "Parfums", Famille.PARFUM, 2, "Parfums et brumes NÉVARYS, paiement Mobile Money."),
    ("vestiaire", "Vestiaire", Famille.TEXTILE, 3, "Accessoires et vestiaire NÉVARYS."),
]
ZONES = [
    ("douala-pilote", "Douala", 1500, "24 à 48 h", ["Akwa", "Bonanjo", "Bonapriso", "Bali", "Deïdo", "Makepe"], 1),
    ("yaounde-pilote", "Yaoundé", 2000, "48 à 72 h", ["Bastos", "Centre-ville", "Essos", "Mvog-Mbi", "Ngousso"], 2),
]
COSMETIQUE = {
    "inci": "Liste INCI de démonstration — à remplacer par la liste du dossier fournisseur validé.",
    "dossier_fournisseur": "DEMO-DOSSIER-0000",
}
PRODUITS = [
    {
        "slug": "serum-eclat",
        "nom": "Sérum Éclat",
        "categorie": "soins",
        "photo": "serum.jpg",
        "alt": "Flacon compte-gouttes en verre prune posé sur une pierre claire",
        "accroche": "Un sérum visage léger, présenté dans un flacon compte-gouttes en verre prune.",
        "fonction": "Sérum hydratant pour le visage",
        "usage": "Appliquer trois à quatre gouttes matin et soir sur peau propre, avant la crème.",
        "precautions": "Usage externe. Éviter le contour des yeux. Tenir hors de portée des enfants.",
        "variantes": [("ECLAT-30", "30 ml", 14500, 14, 80)],
    },
    {
        "slug": "ambre-de-nuit",
        "nom": "Ambre de Nuit",
        "categorie": "parfums",
        "photo": "parfum.jpg",
        "alt": "Flacon de parfum ambré au bouchon doré sur un socle en pierre",
        "accroche": "Une eau de parfum aux notes ambrées, dans un flacon en verre fumé.",
        "usage": "Vaporiser sur les points de pulsation, à distance des vêtements clairs.",
        "precautions": "Inflammable. Ne pas vaporiser près d’une flamme. Usage externe.",
        "concentration": "Eau de parfum",
        "notes": "Ambre, vanille, bois de santal (notes de démonstration).",
        "zones": ["douala-pilote", "yaounde-pilote"],
        "dangereux": True,
        "variantes": [("AMBRE-30", "30 ml", 22000, 5, 180), ("AMBRE-50", "50 ml", 32000, 1, 260)],
    },
    {
        "slug": "creme-velours",
        "nom": "Crème Velours",
        "categorie": "soins",
        "photo": "creme.jpg",
        "alt": "Pot de crème ouvert à la texture épaisse, couvercle doré",
        "accroche": "Une crème visage à la texture enveloppante, présentée en pot.",
        "fonction": "Crème nourrissante pour le visage",
        "usage": "Appliquer une noisette sur le visage et le cou en mouvements circulaires.",
        "precautions": "Usage externe. En cas d’irritation, cesser l’utilisation.",
        "variantes": [("VELOURS-50", "50 ml", 12500, None, 120)],
        "lot": ("DEMO-2611-01", 9),
    },
    {
        "slug": "huile-satin",
        "nom": "Huile Satin",
        "categorie": "soins",
        "photo": None,
        "accroche": "Une huile sèche pour le corps et les cheveux.",
        "fonction": "Huile sèche corps et cheveux",
        "usage": "Réchauffer quelques gouttes entre les paumes et appliquer.",
        "precautions": "Usage externe. Éviter le contact avec les yeux.",
        "variantes": [("SATIN-50", "50 ml", 9500, 0, 90)],
    },
    {
        "slug": "brume-iris",
        "nom": "Brume Iris",
        "categorie": "parfums",
        "photo": None,
        "accroche": "Une brume parfumée poudrée pour le corps.",
        "usage": "Vaporiser sur le corps après la douche.",
        "precautions": "Inflammable. Usage externe.",
        "concentration": "Brume parfumée",
        "notes": "Iris, musc blanc (notes de démonstration).",
        "zones": ["douala-pilote"],
        "dangereux": True,
        "variantes": [("IRIS-15", "15 ml", 11000, 0, 60), ("IRIS-50", "50 ml", 26000, 6, 150)],
    },
    {
        "slug": "baume-levres-prune",
        "nom": "Baume Lèvres Prune",
        "categorie": "soins",
        "photo": None,
        "accroche": "Un baume teinté pour les lèvres.",
        "fonction": "Baume nourrissant teinté",
        "usage": "Appliquer directement sur les lèvres.",
        "precautions": "Usage externe.",
        "variantes": [("BAUME-4", "4 g", 4500, 20, 30)],
    },
    {
        # Brouillon volontairement incomplet : composition et guide des mesures absents.
        "slug": "foulard-signature",
        "nom": "Foulard Signature",
        "categorie": "vestiaire",
        "photo": None,
        "accroche": "Un carré en twill imprimé du losange NÉVARYS.",
        "statut": Statut.BROUILLON,
        "variantes": [("FOULARD-90", None, 18000, 0, 70)],
        "taille": "90 × 90 cm",
    },
]
COLLECTION = {
    "slug": "rituel-eclat",
    "nom": "Rituel Éclat",
    "surtitre": "Collection",
    "accroche": "Quatre soins pour une routine simple, matin et soir.",
    "produits": ["serum-eclat", "creme-velours", "baume-levres-prune", "huile-satin"],
}


def _police(taille):
    """Inter (locale, accents français) ; police par défaut de Pillow en repli."""
    try:
        return ImageFont.truetype(str(settings.BASE_DIR / "static" / "fonts" / "inter-latin-wght.woff2"), taille)
    except OSError:
        return ImageFont.load_default(size=taille)


def visuel_provisoire(titre):
    """Image identifiée « Visuel provisoire », générée aux couleurs Prune & Or."""
    image = Image.new("RGB", (800, 1000), "#24072E")
    dessin = ImageDraw.Draw(image)
    for rayon in range(520, 0, -8):
        teinte = int(46 + (520 - rayon) / 520 * 28)
        dessin.ellipse((240 - rayon, 200 - rayon, 240 + rayon, 200 + rayon), fill=(teinte, 12, teinte + 12))
    dessin.polygon([(400, 290), (530, 420), (400, 550), (270, 420)], outline="#E8B74E", width=8)
    police, petite = _police(38), _police(30)
    dessin.text((400, 660), "VISUEL PROVISOIRE", fill="#E8B74E", font=police, anchor="mm")
    dessin.text((400, 715), titre, fill="#FFF8EC", font=petite, anchor="mm")
    dessin.text((400, 760), "démonstration", fill="#D8C6D4", font=petite, anchor="mm")
    tampon = io.BytesIO()
    image.save(tampon, "PNG")
    return tampon.getvalue()


class Command(BaseCommand):
    help = "Charge la collection de démonstration (refusé en production). Idempotent."

    def handle(self, *args, **options):
        if settings.NEVARYS_ENV == "production":
            raise CommandError("Données de démonstration refusées en production.")
        with transaction.atomic():
            marche = self._marche()
            zones = self._zones(marche)
            categories = self._categories()
            produits = {d["slug"]: self._produit(d, marche, categories, zones) for d in PRODUITS}
            collection = self._collection(produits)
            self._publier_visuels(produits, collection)
            self._politiques(marche)
            self._campagne(collection)
            journaliser(
                AuditEvent.Action.DONNEES_DEMO, acteur_libelle="ligne de commande (seed)", produits=len(produits)
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"Démonstration prête : {len(produits)} fiches, collection « {COLLECTION['nom']} », "
                f"zones {', '.join(zones)}. Marché {marche.code} actif."
            )
        )

    def _marche(self):
        marche, _ = Marche.objects.update_or_create(
            code="CM",
            defaults={
                "nom": "Cameroun",
                "devise": "XAF",
                "libelle_devise": "FCFA",
                "langue": "fr",
                "fuseau": "Africa/Douala",
                "operateurs": ["mtn", "orange"],
                "actif": True,
            },
        )
        ClasseFiscale.objects.update_or_create(
            marche=marche, code="standard", defaults={"libelle": "Taux normal (à valider)", "taux_pb": 1925}
        )
        ClasseFiscale.objects.update_or_create(
            marche=marche, code="exonere", defaults={"libelle": "Exonéré", "taux_pb": 0}
        )
        return marche

    def _zones(self, marche):
        zones = {}
        for slug, libelle, frais, delai, quartiers, ordre in ZONES:
            zones[slug], _ = ZoneLivraison.objects.update_or_create(
                marche=marche,
                slug=slug,
                defaults={
                    "libelle": libelle,
                    "frais": frais,
                    "delai": delai,
                    "quartiers": quartiers,
                    "ordre": ordre,
                    "validee": True,
                    "active": True,
                    "est_demo": True,
                },
            )
        return zones

    def _categories(self):
        return {
            slug: Categorie.objects.update_or_create(
                slug=slug, defaults={"nom": nom, "famille": famille, "ordre": ordre, "meta_description": meta}
            )[0]
            for slug, nom, famille, ordre, meta in CATEGORIES
        }

    def _produit(self, d, marche, categories, zones):
        champs = {
            "nom": d["nom"],
            "categorie": categories[d["categorie"]],
            "accroche": d["accroche"],
            "usage": d.get("usage", ""),
            "fonction": d.get("fonction", ""),
            "precautions": d.get("precautions", ""),
            "concentration": d.get("concentration", ""),
            "notes": d.get("notes", ""),
            "matiere_dangereuse": d.get("dangereux", False),
            "est_demo": True,
            "description": d["accroche"],
        }
        if categories[d["categorie"]].famille != Famille.TEXTILE:
            champs.update(COSMETIQUE)
        produit, cree = Produit.objects.update_or_create(slug=d["slug"], defaults=champs)
        if d.get("zones"):
            produit.zones_autorisees.set([zones[z] for z in d["zones"]])
        for ordre, (sku, contenance, montant, stock, poids) in enumerate(d["variantes"]):
            variante, _ = Variante.objects.update_or_create(
                sku=sku,
                defaults={
                    "produit": produit,
                    "contenance": contenance or "",
                    "taille": d.get("taille", ""),
                    "poids_g": poids,
                    "ordre": ordre,
                    "actif": True,
                },
            )
            Prix.objects.update_or_create(variante=variante, marche=marche, defaults={"montant": montant})
            if stock and not variante.mouvements.exists():
                ajuster(
                    variante.pk,
                    stock,
                    TypeMouvement.INITIAL_DEMO,
                    "Stock initial de démonstration",
                    auteur_libelle="seed",
                )
            if d.get("lot") and not LotFournisseur.objects.filter(variante=variante, numero=d["lot"][0]).exists():
                recevoir_lot(variante.pk, d["lot"][0], d["lot"][1], "Fournisseur de démonstration")
        if not produit.images.exists():
            if d["photo"]:
                contenu, alt = (DOSSIER / d["photo"]).read_bytes(), d["alt"]
            else:
                contenu, alt = visuel_provisoire(d["nom"]), f"Visuel provisoire de démonstration — {d['nom']}"
            media = importer(
                contenu,
                d["photo"] or f"provisoire-{d['slug']}.png",
                alt=alt,
                source=SOURCE,
                droits=DROITS,
                usage_campagnes=True,
                est_demo=True,
            )
            ImageProduit.objects.create(produit=produit, media=media, ordre=0)
        cible = d.get("statut", Statut.PUBLIE)
        if cible == Statut.PUBLIE and produit.statut != Statut.PUBLIE:
            publier(produit, None)  # mêmes contrôles que WORKSHOP
        return produit

    def _collection(self, produits):
        collection, _ = Collection.objects.update_or_create(
            slug=COLLECTION["slug"],
            defaults={
                "nom": COLLECTION["nom"],
                "surtitre": COLLECTION["surtitre"],
                "accroche": COLLECTION["accroche"],
                "statut": Statut.PUBLIE,
                "mise_en_avant": True,
                "est_demo": True,
            },
        )
        if collection.visuel is None:
            collection.visuel = importer(
                (DOSSIER / "hero.jpg").read_bytes(),
                "hero.jpg",
                est_demo=True,
                alt="Flacon de sérum et pot de crème sur une pierre, fleurs prune",
                source=SOURCE,
                droits=DROITS,
                usage_campagnes=True,
            )
            collection.save(update_fields=["visuel"])
        for ordre, slug in enumerate(COLLECTION["produits"]):
            CollectionProduit.objects.update_or_create(
                collection=collection, produit=produits[slug], defaults={"ordre": ordre}
            )
        return collection

    def _publier_visuels(self, produits, collection):
        """Copie les dérivés des contenus publiés dans l'espace public (idempotent)."""
        from media.services import publier_si_documente

        for produit in produits.values():
            if produit.statut == Statut.PUBLIE:
                for image in produit.images.select_related("media"):
                    publier_si_documente(image.media)
        publier_si_documente(collection.visuel)

    def _campagne(self, collection):
        """Campagne d'accueil de démonstration en cours (14 jours), si l'emplacement est libre."""
        from datetime import timedelta

        from django.utils import timezone

        from campaigns.models import Campagne
        from campaigns.services import CampagneRefusee, programmer

        if Campagne.objects.filter(est_demo=True).exists():
            return
        debut = timezone.now().replace(second=0, microsecond=0)
        campagne = Campagne.objects.create(
            nom="Rituel Éclat — ouverture accueil (démo)",
            titre="La beauté, en signature.",
            accroche=COLLECTION["accroche"],
            visuel=collection.visuel,
            collection=collection,
            canal="instagram",
            angle="Routine du soir, gestes simples",
            debut=debut,
            fin=debut + timedelta(days=14),
            est_demo=True,
        )
        try:
            programmer(campagne, None)
        except CampagneRefusee:
            pass  # emplacement occupé : la campagne reste en brouillon

    def _politiques(self, marche):
        from orders.models import Politique

        textes = {
            "cgv": (
                "Conditions générales de vente",
                "Prix en FCFA, toutes taxes comprises, frais de livraison "
                "affichés avant paiement. Paiement par MTN MoMo ou Orange Money sur la page sécurisée du "
                "prestataire. La commande est confirmée après vérification du paiement.",
            ),
            "retours": (
                "Retours et remboursements",
                "Signalez un article endommagé ou non conforme depuis la page "
                "de suivi dans les 7 jours suivant la livraison. Les produits cosmétiques ouverts ne sont "
                "pas repris pour des raisons d'hygiène. Un article retourné est inspecté avant toute "
                "remise en stock ; le remboursement suit la procédure validée avec le prestataire.",
            ),
            "retractation": (
                "Rétractation",
                "Les conditions de rétractation applicables au Cameroun seront précisées après validation juridique.",
            ),
            "livraison": (
                "Livraison",
                "Livraison dans les zones et quartiers affichés, aux frais et délais indiqués avant paiement.",
            ),
        }
        for type_politique, (titre, contenu) in textes.items():
            Politique.objects.get_or_create(
                marche=marche,
                type=type_politique,
                defaults={"version": "provisoire-2026-11", "titre": titre, "contenu": contenu, "validee": False},
            )
