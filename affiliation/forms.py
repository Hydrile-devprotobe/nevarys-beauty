from django import forms
from django.utils.translation import gettext_lazy as _l

from .models import CanalPartage


def _saisie(champ, autocomplete=None, **attrs):
    champ.widget.attrs.setdefault("class", "saisie")
    if autocomplete:
        champ.widget.attrs["autocomplete"] = autocomplete
    champ.widget.attrs.update(attrs)


class CandidatureForm(forms.Form):
    nom_affiche = forms.CharField(
        label=_l("Nom affiché"), max_length=40, help_text=_l("Visible seulement par l'équipe NÉVARYS.")
    )
    email = forms.EmailField(label=_l("Adresse e-mail"), max_length=120)
    telephone = forms.CharField(
        label=_l("Téléphone"), max_length=20, help_text=_l("Numéro camerounais, pour vous joindre si besoin.")
    )
    canal = forms.ChoiceField(label=_l("Où partagerez-vous vos liens ?"), choices=CanalPartage.choices)
    mot_de_passe = forms.CharField(
        label=_l("Mot de passe"),
        widget=forms.PasswordInput,
        help_text=_l("12 caractères minimum, sans mot de passe courant."),
    )
    charte = forms.BooleanField(
        label=_l("J'ai lu la charte pilote et je l'accepte (un seul niveau, aucune rémunération du recrutement)."),
        error_messages={"required": _l("Acceptez la charte pour candidater.")},
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["nom_affiche"], "nickname")
        _saisie(self.fields["email"], "email", inputmode="email")
        _saisie(self.fields["telephone"], "tel", inputmode="tel")
        _saisie(self.fields["canal"])
        _saisie(self.fields["mot_de_passe"], "new-password")


class ConnexionForm(forms.Form):
    email = forms.EmailField(label=_l("Adresse e-mail"), max_length=120)
    mot_de_passe = forms.CharField(label=_l("Mot de passe"), widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["email"], "username", inputmode="email")
        _saisie(self.fields["mot_de_passe"], "current-password")


class LienForm(forms.Form):
    produit = forms.SlugField(label=_l("Produit (facultatif)"), required=False, max_length=140)
    canal = forms.ChoiceField(label=_l("Canal de partage"), choices=CanalPartage.choices)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["produit"])
        _saisie(self.fields["canal"])


class MotDePasseForm(forms.Form):
    actuel = forms.CharField(label=_l("Mot de passe actuel"), widget=forms.PasswordInput)
    nouveau = forms.CharField(
        label=_l("Nouveau mot de passe"), widget=forms.PasswordInput, help_text=_l("12 caractères minimum.")
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["actuel"], "current-password")
        _saisie(self.fields["nouveau"], "new-password")


class ReauthForm(forms.Form):
    mot_de_passe = forms.CharField(label=_l("Mot de passe"), widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["mot_de_passe"], "current-password")
