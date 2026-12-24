from django import forms
from django.utils.translation import gettext_lazy as _l

from media.models import Media
from orders.services import telephone_e164

from .models import Densite, PreferenceAffichage, ProfilEntreprise

CHAMPS_PROFIL = [
    "raison_sociale",
    "nom_commercial",
    "adresse",
    "ville",
    "email_contact",
    "telephone_contact",
    "horaires",
    "numero_contribuable",
    "registre_commerce",
    "lien_instagram",
    "lien_facebook",
    "lien_tiktok",
    "lien_whatsapp",
]


class _Saisie:
    def _classes(self):
        for champ in self.fields.values():
            if not isinstance(champ.widget, (forms.CheckboxInput, forms.RadioSelect)):
                champ.widget.attrs.setdefault("class", "saisie")


class ProfilForm(_Saisie, forms.ModelForm):
    class Meta:
        model = ProfilEntreprise
        fields = CHAMPS_PROFIL

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._classes()
        for nom in ("lien_instagram", "lien_facebook", "lien_tiktok", "lien_whatsapp"):
            self.fields[nom].widget.attrs["placeholder"] = "https://"

    def clean_telephone_contact(self):
        valeur = self.cleaned_data["telephone_contact"].strip()
        if not valeur:
            return ""
        e164 = telephone_e164(valeur, "CM")
        if not e164:
            raise forms.ValidationError(_l("Saisissez un numéro camerounais valide, par exemple 6 99 00 00 00."))
        return e164

    def _lien_https(self, nom):
        valeur = self.cleaned_data[nom].strip()
        if valeur and not valeur.lower().startswith("https://"):
            raise forms.ValidationError(_l("Le lien doit commencer par https://"))
        return valeur

    def clean_lien_instagram(self):
        return self._lien_https("lien_instagram")

    def clean_lien_facebook(self):
        return self._lien_https("lien_facebook")

    def clean_lien_tiktok(self):
        return self._lien_https("lien_tiktok")

    def clean_lien_whatsapp(self):
        return self._lien_https("lien_whatsapp")


class BrandingForm(_Saisie, forms.ModelForm):
    class Meta:
        model = ProfilEntreprise
        fields = ["slogan", "logo"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._classes()
        self.fields["logo"].queryset = Media.objects.exclude(derives={}).order_by("-id")
        self.fields["logo"].empty_label = _l("Logo statique NÉVARYS (par défaut)")
        self.fields["logo"].help_text = _l(
            "Seuls les visuels documentés (texte alternatif, source, droits) peuvent être publiés comme logo."
        )

    def clean_logo(self):
        logo = self.cleaned_data["logo"]
        if logo is not None and not logo.publiable:
            raise forms.ValidationError(
                _l("Visuel non publiable. Manque : %(m)s.")
                % {"m": ", ".join(str(x) for x in logo.manques_publication())}
            )
        return logo


class AffichageForm(forms.ModelForm):
    """Les niveaux viennent de WORKSHOP ; une valeur absente du modèle s'enregistre comme la densité courante."""

    densite = forms.ChoiceField(label=_l("Niveau d’affichage des tableaux"), widget=forms.RadioSelect)

    class Meta:
        model = PreferenceAffichage
        fields = ["densite", "animations_reduites", "texte_agrandi"]
        labels = {
            "animations_reduites": _l("Réduire les animations"),
            "texte_agrandi": _l("Agrandir le texte"),
        }

    def __init__(self, *args, niveaux=Densite.choices, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["densite"].choices = niveaux
        self.choix = None

    def clean_densite(self):
        self.choix = self.cleaned_data["densite"]
        return self.choix if self.choix in Densite.values else Densite.CONFORTABLE
