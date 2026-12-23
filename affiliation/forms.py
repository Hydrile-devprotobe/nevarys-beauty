from django import forms
from django.utils.translation import gettext_lazy as _l

from .models import CanalPartage


def _saisie(champ, autocomplete=None, **attrs):
    champ.widget.attrs.setdefault("class", "saisie")
    if autocomplete:
        champ.widget.attrs["autocomplete"] = autocomplete
    champ.widget.attrs.update(attrs)


class FormulaireAccessible(forms.Form):
    """Relie chaque champ à son aide et à son erreur (aria-describedby) et marque les champs en erreur."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nom, champ in self.fields.items():
            champ.widget.attrs.setdefault("aria-describedby", f"id_{nom}_helptext id_{nom}_erreur")

    def full_clean(self):
        super().full_clean()
        for nom in self.errors:
            if nom in self.fields:
                self.fields[nom].widget.attrs["aria-invalid"] = "true"


class CandidatureForm(FormulaireAccessible):
    nom_affiche = forms.CharField(
        label=_l("Nom (ou pseudo)"),
        max_length=40,
        help_text=_l("Connu seulement de l'équipe NÉVARYS ; jamais montré aux clients."),
    )
    email = forms.EmailField(label=_l("Adresse e-mail"), max_length=120)
    telephone = forms.CharField(
        label=_l("Téléphone"), max_length=20, help_text=_l("Numéro camerounais, pour vous joindre si besoin.")
    )
    canal = forms.ChoiceField(
        label=_l("Où partagerez-vous vos liens ?"),
        choices=[("", _l("— Choisir —")), *CanalPartage.choices],
        error_messages={"required": _l("Choisissez un canal de partage.")},
    )
    mot_de_passe = forms.CharField(
        label=_l("Mot de passe"),
        max_length=128,
        widget=forms.PasswordInput,
        help_text=_l("12 caractères minimum, sans mot de passe courant."),
    )
    charte = forms.BooleanField(
        label=_l("J'ai lu la charte du programme pilote et je l'accepte."),
        error_messages={"required": _l("Acceptez la charte pour candidater.")},
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["nom_affiche"], "nickname")
        _saisie(self.fields["email"], "email", inputmode="email")
        _saisie(self.fields["telephone"], "tel", inputmode="tel")
        _saisie(self.fields["canal"])
        _saisie(self.fields["mot_de_passe"], "new-password")


class ConnexionForm(FormulaireAccessible):
    email = forms.EmailField(label=_l("Adresse e-mail"), max_length=120)
    mot_de_passe = forms.CharField(label=_l("Mot de passe"), max_length=128, widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["email"], "username", inputmode="email")
        _saisie(self.fields["mot_de_passe"], "current-password")


class LienForm(FormulaireAccessible):
    produit = forms.SlugField(label=_l("Produit (facultatif)"), required=False, max_length=140)
    canal = forms.ChoiceField(label=_l("Canal de partage"), choices=CanalPartage.choices)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["produit"])
        _saisie(self.fields["canal"])


class MotDePasseForm(FormulaireAccessible):
    actuel = forms.CharField(label=_l("Mot de passe actuel"), max_length=128, widget=forms.PasswordInput)
    nouveau = forms.CharField(
        label=_l("Nouveau mot de passe"),
        max_length=128,
        widget=forms.PasswordInput,
        help_text=_l("12 caractères minimum."),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["actuel"], "current-password")
        _saisie(self.fields["nouveau"], "new-password")


class ReauthForm(FormulaireAccessible):
    mot_de_passe = forms.CharField(label=_l("Mot de passe"), max_length=128, widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["mot_de_passe"], "current-password")


class EmailRecuperationForm(FormulaireAccessible):
    """LOT 05 (R-53) : demande de réinitialisation ; réponse toujours identique."""

    email = forms.EmailField(label=_l("Adresse e-mail de votre compte affilié"), max_length=120)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["email"], "username", inputmode="email")


class NouveauMotDePasseForm(FormulaireAccessible):
    nouveau = forms.CharField(
        label=_l("Nouveau mot de passe"),
        max_length=128,
        widget=forms.PasswordInput,
        help_text=_l("12 caractères minimum, sans mot de passe courant."),
    )
    confirmation = forms.CharField(
        label=_l("Confirmez le nouveau mot de passe"), max_length=128, widget=forms.PasswordInput
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["nouveau"], "new-password")
        _saisie(self.fields["confirmation"], "new-password")

    def clean(self):
        donnees = super().clean()
        if donnees.get("nouveau") and donnees.get("nouveau") != donnees.get("confirmation"):
            self.add_error("confirmation", _l("Les deux mots de passe ne correspondent pas."))
        return donnees


class CodeForm(FormulaireAccessible):
    code = forms.CharField(
        label=_l("Code reçu (8 chiffres)"), max_length=12, help_text=_l("Valable 10 minutes, 5 essais.")
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["code"], "one-time-code", inputmode="numeric")


class CodeSecondFacteurForm(FormulaireAccessible):
    code = forms.CharField(
        label=_l("Code de votre application"), max_length=20, help_text=_l("6 chiffres, ou un code de secours.")
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["code"], "one-time-code")
