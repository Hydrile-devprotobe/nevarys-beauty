"""Formulaires WORKSHOP du catalogue et du stock."""

from django import forms
from django.core.validators import RegexValidator
from django.db.models import Q
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from campaigns.models import Campagne
from catalog.models import (
    Collection,
    CollectionProduit,
    Famille,
    FamilleOlfactive,
    Marque,
    Prix,
    Produit,
    Statut,
    Variante,
    ZoneLivraison,
)
from inventory.models import TypeMouvement
from loyalty.models import ParametresFidelite, Recompense
from media.models import Media
from promotions.models import Banniere, Promotion, TypePromotion, TypeRemise


class SaisieMixin:
    """Applique la classe CSS commune à tous les widgets."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for champ in self.fields.values():
            widget = champ.widget
            if isinstance(widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple, forms.RadioSelect)):
                continue
            widget.attrs.setdefault("class", "saisie")


class NouveauProduitForm(SaisieMixin, forms.ModelForm):
    class Meta:
        model = Produit
        fields = ["nom", "categorie", "accroche"]

    def save(self, commit=True):
        produit = super().save(commit=False)
        base = slugify(produit.nom)[:120] or "produit"
        slug, n = base, 2
        while Produit.objects.filter(slug=slug).exists():
            slug, n = f"{base}-{n}", n + 1
        produit.slug = slug
        if commit:
            produit.save()
        return produit


CHAMPS_FAMILLE = {
    Famille.COSMETIQUE: ["fonction", "inci", "precautions", "dossier_fournisseur"],
    Famille.PARFUM: [
        "famille_olfactive",
        "concentration",
        "notes",
        "inci",
        "precautions",
        "dossier_fournisseur",
        "zones_autorisees",
    ],
    Famille.TEXTILE: ["composition", "guide_mesures"],
}
EXIGES_PUBLICATION = {
    Famille.COSMETIQUE: ["accroche", "fonction", "inci", "precautions", "dossier_fournisseur"],
    Famille.PARFUM: [
        "accroche",
        "concentration",
        "notes",
        "inci",
        "precautions",
        "dossier_fournisseur",
        "zones_autorisees",
    ],
    Famille.TEXTILE: ["accroche", "composition", "guide_mesures"],
}
OPTIONS_FAMILLE = {
    Famille.COSMETIQUE: ["contenance"],
    Famille.PARFUM: ["contenance"],
    Famille.TEXTILE: ["taille", "couleur"],
}
CHAMPS_COMMUNS = [
    "nom",
    "categorie",
    "marque",
    "accroche",
    "description",
    "usage",
    "code_fiscal",
    "matiere_dangereuse",
    "est_demo",
]


class ProduitForm(SaisieMixin, forms.ModelForm):
    class Meta:
        model = Produit
        fields = CHAMPS_COMMUNS + [
            "famille_olfactive",
            "fonction",
            "inci",
            "precautions",
            "dossier_fournisseur",
            "concentration",
            "notes",
            "zones_autorisees",
            "composition",
            "guide_mesures",
        ]
        widgets = {
            "accroche": forms.Textarea(attrs={"rows": 2, "maxlength": 200}),
            "description": forms.Textarea(attrs={"rows": 4}),
            "usage": forms.Textarea(attrs={"rows": 3}),
            "inci": forms.Textarea(attrs={"rows": 3}),
            "precautions": forms.Textarea(attrs={"rows": 3}),
            "notes": forms.Textarea(attrs={"rows": 2}),
            "guide_mesures": forms.Textarea(attrs={"rows": 3}),
            "zones_autorisees": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, marche=None, **kwargs):
        super().__init__(*args, **kwargs)
        famille = self.instance.categorie.famille if self.instance.categorie_id else None
        utiles = set(CHAMPS_COMMUNS) | set(CHAMPS_FAMILLE.get(famille, []))
        for nom in list(self.fields):
            if nom not in utiles:
                del self.fields[nom]
        for nom, modele in (("marque", Marque), ("famille_olfactive", FamilleOlfactive)):
            if nom in self.fields:
                actuel = getattr(self.instance, f"{nom}_id", None)
                self.fields[nom].queryset = modele.objects.filter(Q(actif=True) | Q(pk=actuel))
                self.fields[nom].empty_label = _("— Non renseignée —")
        if "zones_autorisees" in self.fields:
            self.fields["zones_autorisees"].queryset = (
                ZoneLivraison.objects.livrables(marche) if marche else ZoneLivraison.objects.none()
            )
        for nom in EXIGES_PUBLICATION.get(famille, []):
            if nom in self.fields:
                self.fields[nom].exige_publication = True
        if self.instance.statut != "brouillon":
            # La famille détermine les contrôles : on ne la change pas sur une fiche publiée.
            self.fields["categorie"].disabled = True

    def groupes(self):
        """Champs regroupés pour l'affichage."""
        familles = [n for n in self.fields if n not in CHAMPS_COMMUNS]
        if "famille_olfactive" in self.fields:
            familles.remove("famille_olfactive")
        return [
            (
                _("Informations"),
                [
                    self[n]
                    for n in ("nom", "categorie", "marque", "famille_olfactive", "accroche", "description", "usage")
                    if n in self.fields
                ],
            ),
            (_("Dossier fournisseur et réglementation"), [self[n] for n in familles]),
            (_("Fiscalité et transport"), [self[n] for n in ("code_fiscal", "matiere_dangereuse", "est_demo")]),
        ]


class VarianteForm(SaisieMixin, forms.ModelForm):
    montant = forms.IntegerField(label=_("Prix TTC (FCFA)"), min_value=1, required=False)

    class Meta:
        model = Variante
        fields = ["sku", "contenance", "taille", "couleur", "poids_g", "seuil_alerte", "actif"]

    def __init__(self, *args, marche=None, peut_modifier_prix=False, famille=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.marche = marche
        options = OPTIONS_FAMILLE.get(famille, ["contenance", "taille", "couleur"])
        for nom in ("contenance", "taille", "couleur"):
            if nom not in options:
                del self.fields[nom]  # non soumis : jamais écrasé
        if "contenance" in self.fields and famille:
            self.fields["contenance"].exige_publication = True
        if "taille" in self.fields and famille == Famille.TEXTILE:
            self.fields["taille"].exige_publication = True
        if self.instance.pk:
            self.fields["sku"].disabled = True  # SKU figé : références de stock et de commande
            self.fields["montant"].initial = (
                Prix.objects.filter(variante=self.instance, marche=marche).values_list("montant", flat=True).first()
            )
        if not peut_modifier_prix:
            self.fields["montant"].disabled = True
            self.fields["montant"].help_text = _("Modifiable par la Direction.")
        self.fields["sku"].widget.attrs.update({"autocapitalize": "characters", "spellcheck": "false"})

    def clean_sku(self):
        return (self.cleaned_data.get("sku") or "").strip().upper()


class VariantesFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        vus = set()
        for form in self.forms:
            donnees = getattr(form, "cleaned_data", None)
            if not donnees:
                continue  # ligne vide
            sku = (donnees.get("sku") or form.instance.sku or "").upper()
            if not sku:
                continue
            if sku in vus:
                form.add_error("sku", _("Ce SKU est saisi deux fois."))
            vus.add(sku)


def formset_variantes(**kwargs):
    return inlineformset_factory(
        Produit, Variante, form=VarianteForm, formset=VariantesFormSet, extra=1, can_delete=False, **kwargs
    )


class VisuelForm(SaisieMixin, forms.Form):
    fichier = forms.ImageField(
        label=_("Image (JPEG, PNG ou WebP, 10 Mo max.)"),
        widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
    )
    alt = forms.CharField(
        label=_("Texte alternatif"),
        max_length=200,
        help_text=_("Décrit le produit tel qu’il apparaît, sans allégation."),
    )
    source = forms.CharField(label=_("Auteur ou source"), max_length=200)
    droits = forms.CharField(label=_("Titulaire et conditions des droits"), max_length=200)
    est_demo = forms.BooleanField(label=_("Visuel de démonstration"), required=False)


class DocumentationVisuelForm(SaisieMixin, forms.Form):
    alt = forms.CharField(label=_("Texte alternatif"), max_length=200, required=False)
    source = forms.CharField(label=_("Auteur ou source"), max_length=200, required=False)
    droits = forms.CharField(label=_("Droits"), max_length=200, required=False)


class AjustementForm(SaisieMixin, forms.Form):
    type = forms.ChoiceField(
        label=_("Type de mouvement"),
        choices=[c for c in TypeMouvement.choices if c[0] not in (TypeMouvement.RECEPTION, TypeMouvement.INITIAL_DEMO)],
    )
    quantite = forms.IntegerField(label=_("Quantité (+ entrée, − sortie)"))
    motif = forms.CharField(label=_("Motif ou référence"), max_length=200)

    def clean_quantite(self):
        quantite = self.cleaned_data["quantite"]
        if quantite == 0:
            raise forms.ValidationError(_("La quantité doit être différente de zéro."))
        return quantite


class ReceptionForm(SaisieMixin, forms.Form):
    numero = forms.CharField(label=_("Numéro de lot"), max_length=60)
    fournisseur = forms.CharField(label=_("Fournisseur"), max_length=120)
    quantite = forms.IntegerField(label=_("Quantité reçue"), min_value=1)
    peremption = forms.DateField(
        label=_("Date de péremption"), required=False, widget=forms.DateInput(attrs={"type": "date"})
    )


def visuels_site(courant_id=None):
    """Visuels documentés et autorisés sur le site (droits et texte alternatif renseignés)."""
    documentes = [m.pk for m in Media.objects.filter(usage_site=True) if m.publiable]
    if courant_id:
        documentes.append(courant_id)
    return Media.objects.filter(pk__in=documentes)


class CollectionForm(SaisieMixin, forms.ModelForm):
    class Meta:
        model = Collection
        fields = ["nom", "surtitre", "accroche", "visuel", "mise_en_avant", "est_demo"]
        help_texts = {
            "visuel": _("Ouverture de l’accueil et de la page collection. Seuls les visuels documentés sont proposés."),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["visuel"].queryset = visuels_site(self.instance.visuel_id)


class NouvelleCollectionForm(CollectionForm):
    class Meta(CollectionForm.Meta):
        fields = ["nom", "surtitre", "accroche", "visuel", "est_demo"]

    def save(self, commit=True):
        collection = super().save(commit=False)
        base = slugify(collection.nom)[:130] or "collection"
        slug, n = base, 2
        while Collection.objects.filter(slug=slug).exists():
            slug, n = f"{base}-{n}", n + 1
        collection.slug = slug
        if commit:
            collection.save()
        return collection


CollectionProduitsFormSet = inlineformset_factory(
    Collection,
    CollectionProduit,
    fields=["produit", "ordre"],
    extra=2,
    can_delete=True,
    widgets={"produit": forms.Select(attrs={"class": "saisie"}), "ordre": forms.NumberInput(attrs={"class": "saisie"})},
)


# --- Médiathèque et campagnes (lot 4) -----------------------------------------


class DateLocale(forms.DateInput):
    input_type = "date"


class MediaDocumentationForm(SaisieMixin, forms.ModelForm):
    """Documentation exigée avant publication : alt, source, droits, usages."""

    class Meta:
        model = Media
        fields = ["alt", "source", "droits", "droits_fin", "usage_site", "usage_campagnes"]
        widgets = {"droits_fin": DateLocale(format="%Y-%m-%d"), "alt": forms.Textarea(attrs={"rows": 2})}
        help_texts = {
            "alt": _("Décrit l’image telle qu’elle apparaît, sans allégation."),
            "source": _("Photographe, agence, fournisseur ou « visuel généré »."),
            "droits": _("Titulaire, licence ou contrat, conditions d’usage."),
            "droits_fin": _("Vide si les droits ne sont pas limités dans le temps."),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nom in ("alt", "source", "droits"):
            self.fields[nom].exige_publication = True


class MediaDepotForm(MediaDocumentationForm):
    fichier = forms.ImageField(
        label=_("Image (JPEG, PNG ou WebP, 10 Mo et 6000 px max.)"),
        widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
    )
    est_demo = forms.BooleanField(label=_("Visuel de démonstration (provisoire)"), required=False)

    class Meta(MediaDocumentationForm.Meta):
        fields = ["fichier", *MediaDocumentationForm.Meta.fields, "est_demo"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nom in ("alt", "source", "droits"):
            self.fields[nom].required = False  # on peut documenter après le dépôt


class DateHeureDouala(forms.DateTimeInput):
    input_type = "datetime-local"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%dT%H:%M", **kwargs)


class CampagneForm(SaisieMixin, forms.ModelForm):
    """Saisie en heure de Douala (fuseau actif) ; stockage en UTC."""

    class Meta:
        model = Campagne
        fields = [
            "nom",
            "titre",
            "accroche",
            "collection",
            "produit",
            "visuel",
            "debut",
            "fin",
            "canal",
            "angle",
            "utm_source",
            "utm_medium",
            "utm_campaign",
            "utm_content",
        ]
        widgets = {"debut": DateHeureDouala(), "fin": DateHeureDouala()}
        labels = {
            "utm_source": _("Source UTM (utm_source)"),
            "utm_medium": _("Support UTM (utm_medium)"),
            "utm_campaign": _("Nom UTM (utm_campaign)"),
            "utm_content": _("Contenu UTM (utm_content)"),
        }
        help_texts = {
            "titre": _("Playfair Display sur BEAUTY. 40 caractères conseillés, 60 au plus."),
            "visuel": _("Seuls les visuels documentés et autorisés en campagne sont proposés."),
            "fin": _("À cette heure, l’accueil revient au contenu permanent."),
            "utm_source": _("Vide : le canal prévu."),
            "utm_medium": _("Vide : social, messaging ou print selon le canal."),
            "utm_campaign": _("Vide : dérivé du nom interne."),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["collection"].queryset = Collection.objects.filter(statut=Statut.PUBLIE)
        self.fields["produit"].queryset = Produit.objects.filter(statut=Statut.PUBLIE)
        self.fields["collection"].help_text = _("Collection publiée, ou bien un produit ci-dessous.")
        documentes = [m.pk for m in Media.objects.filter(usage_campagnes=True, usage_site=True) if m.publiable]
        if self.instance.visuel_id:
            documentes.append(self.instance.visuel_id)
        self.fields["visuel"].queryset = Media.objects.filter(pk__in=documentes)
        for nom in ("utm_source", "utm_medium", "utm_campaign", "utm_content"):
            self.fields[nom].validators.append(
                RegexValidator(r"^[a-z0-9][a-z0-9_.-]*$", _("Minuscules, chiffres, « - », « _ » ou « . » uniquement."))
            )

    def clean(self):
        donnees = super().clean()
        collection, produit = donnees.get("collection"), donnees.get("produit")
        if bool(collection) == bool(produit):
            raise forms.ValidationError(_("Choisissez une destination : une collection ou un produit."))
        debut, fin = donnees.get("debut"), donnees.get("fin")
        if debut and fin and fin <= debut:
            self.add_error("fin", _("La fin doit être après le début."))
        return donnees


class ReferentielForm(SaisieMixin, forms.Form):
    """Marque ou famille olfactive : nom, ordre, visibilité. L'identifiant public se fige à la création."""

    nom = forms.CharField(label=_("Nom"), max_length=80)
    ordre = forms.IntegerField(label=_("Ordre d’affichage"), min_value=0, max_value=999, initial=0)
    actif = forms.BooleanField(label=_("Visible dans les filtres de la boutique"), required=False, initial=True)

    def __init__(self, *args, modele=None, instance=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.modele, self.instance = modele, instance
        if instance is not None and not self.is_bound:
            self.initial = {"nom": instance.nom, "ordre": instance.ordre, "actif": instance.actif}

    def clean_nom(self):
        nom = " ".join(self.cleaned_data["nom"].split())
        doublon = self.modele.objects.filter(nom__iexact=nom)
        if self.instance is not None:
            doublon = doublon.exclude(pk=self.instance.pk)
        if doublon.exists():
            raise forms.ValidationError(_("Ce nom existe déjà."))
        return nom

    def enregistrer(self):
        d = self.cleaned_data
        if self.instance is None:
            base = slugify(d["nom"])[:60] or "element"
            slug, n = base, 2
            while self.modele.objects.filter(slug=slug).exists():
                slug, n = f"{base}-{n}", n + 1
            self.instance = self.modele(slug=slug)
        self.instance.nom, self.instance.ordre, self.instance.actif = d["nom"], d["ordre"], d["actif"]
        self.instance.save()
        return self.instance


class PromotionForm(SaisieMixin, forms.ModelForm):
    """Saisie en heure de Douala. Les règles métier sont contrôlées ici ET par les contraintes de la base."""

    class Meta:
        model = Promotion
        fields = [
            "nom",
            "description",
            "type",
            "code",
            "type_remise",
            "valeur",
            "plafond",
            "minimum_panier",
            "categories",
            "produits",
            "debut",
            "fin",
            "limite_globale",
            "limite_par_client",
            "niveau_minimum",
            "cumulable",
            "public",
            "afficher_code",
        ]
        widgets = {
            "debut": DateHeureDouala(),
            "fin": DateHeureDouala(),
            "categories": forms.CheckboxSelectMultiple,
            "produits": forms.SelectMultiple(attrs={"size": 8}),
        }
        help_texts = {
            "code": _("Vide : un code est généré. Majuscules et chiffres, sans espace."),
            "plafond": _("Remise maximum en FCFA (pour un pourcentage). Vide : aucun plafond."),
            "minimum_panier": _("0 : aucun minimum. Calculé sur les articles éligibles, hors livraison."),
            "categories": _("Aucune catégorie ni produit : toute la boutique est concernée."),
            "limite_globale": _("Vide : illimité. Les commandes échouées, expirées ou annulées ne comptent pas."),
            "limite_par_client": _("Vide : illimité. Comptée par adresse e-mail de commande."),
            "cumulable": _("Interdit par défaut : une seule promotion, la plus avantageuse, s'applique."),
            "afficher_code": _("Le code apparaît sur la page publique des promotions."),
            "niveau_minimum": _(
                "Offre VIP : réservée aux membres de ce niveau et au-delà (programme ouvert uniquement)."
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["produits"].queryset = Produit.objects.order_by("nom")
        self.fields["categories"].required = False
        self.fields["produits"].required = False

    def clean_code(self):
        code = (self.cleaned_data.get("code") or "").strip().upper()
        if code and not code.replace("-", "").isalnum():
            raise forms.ValidationError(_("Lettres, chiffres et tirets uniquement."))
        if code and Promotion.objects.filter(code=code).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(_("Ce code existe déjà."))
        return code

    def clean(self):
        donnees = super().clean()
        debut, fin = donnees.get("debut"), donnees.get("fin")
        if debut and fin and fin <= debut:
            self.add_error("fin", _("La fin doit suivre le début."))
        if donnees.get("type") == TypePromotion.FLASH and not (debut and fin):
            self.add_error("fin", _("Une vente flash exige un début et une fin."))
        valeur = donnees.get("valeur")
        if donnees.get("type_remise") == TypeRemise.POURCENTAGE and valeur and valeur > 100:
            self.add_error("valeur", _("Un pourcentage ne peut pas dépasser 100."))
        return donnees


class BanniereForm(SaisieMixin, forms.ModelForm):
    class Meta:
        model = Banniere
        fields = ["texte", "lien", "promotion", "debut", "fin", "priorite", "actif"]
        widgets = {"debut": DateHeureDouala(), "fin": DateHeureDouala()}

    def clean_lien(self):
        lien = self.cleaned_data.get("lien", "").strip()
        if lien and not (lien.startswith("/") and not lien.startswith("//")) and not lien.startswith("https://"):
            raise forms.ValidationError(_("Lien interne (/…) ou https:// uniquement."))
        return lien

    def clean(self):
        donnees = super().clean()
        if donnees.get("debut") and donnees.get("fin") and donnees["fin"] <= donnees["debut"]:
            self.add_error("fin", _("La fin doit suivre le début."))
        return donnees


class ParametresFideliteForm(SaisieMixin, forms.ModelForm):
    class Meta:
        model = ParametresFidelite
        fields = [
            "fcfa_par_point",
            "valeur_point",
            "validite_mois",
            "points_parrain",
            "points_filleul",
            "parrainage_max_an",
            "seuil_silver",
            "seuil_gold",
            "seuil_platinum",
            "conversion_minimum",
            "bon_validite_jours",
        ]


class RecompenseForm(SaisieMixin, forms.ModelForm):
    class Meta:
        model = Recompense
        fields = ["nom", "description", "cout_points", "valeur_fcfa", "niveau_minimum", "ordre", "actif"]
