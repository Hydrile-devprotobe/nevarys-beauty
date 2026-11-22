"""Formulaires WORKSHOP du catalogue et du stock."""

from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from catalog.models import Collection, CollectionProduit, Famille, Prix, Produit, Variante, ZoneLivraison
from inventory.models import TypeMouvement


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
    Famille.PARFUM: ["concentration", "notes", "inci", "precautions", "dossier_fournisseur", "zones_autorisees"],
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
        return [
            (_("Informations"), [self[n] for n in ("nom", "categorie", "accroche", "description", "usage")]),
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
    droits = forms.CharField(label=_("Source et titulaire des droits"), max_length=200)
    est_demo = forms.BooleanField(label=_("Visuel de démonstration"), required=False)


class DocumentationVisuelForm(SaisieMixin, forms.Form):
    alt = forms.CharField(label=_("Texte alternatif"), max_length=200, required=False)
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


class CollectionForm(SaisieMixin, forms.ModelForm):
    class Meta:
        model = Collection
        fields = ["nom", "surtitre", "accroche", "mise_en_avant", "est_demo"]


CollectionProduitsFormSet = inlineformset_factory(
    Collection,
    CollectionProduit,
    fields=["produit", "ordre"],
    extra=2,
    can_delete=True,
    widgets={"produit": forms.Select(attrs={"class": "saisie"}), "ordre": forms.NumberInput(attrs={"class": "saisie"})},
)
