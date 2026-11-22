from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.utils.translation import gettext_lazy as _


class ConnexionForm(AuthenticationForm):
    """Connexion par e-mail. Même message pour un mot de passe faux et
    pour un compte hors équipe : aucune énumération des comptes."""

    username = forms.EmailField(
        label=_("E-mail professionnel"),
        widget=forms.EmailInput(attrs={"autocomplete": "username", "autofocus": True, "class": "saisie"}),
    )
    password = forms.CharField(
        label=_("Mot de passe"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password", "class": "saisie"}),
    )
    error_messages = {
        "invalid_login": _("E-mail ou mot de passe incorrect."),
        "inactive": _("E-mail ou mot de passe incorrect."),
    }

    def confirm_login_allowed(self, user):
        if not user.is_active or not user.is_staff:
            raise forms.ValidationError(self.error_messages["invalid_login"], code="invalid_login")


class CodeForm(forms.Form):
    jeton = forms.CharField(
        label=_("Code de vérification"),
        max_length=16,
        strip=True,
        widget=forms.TextInput(
            attrs={
                "autocomplete": "one-time-code",
                "inputmode": "numeric",
                "class": "saisie code-mfa",
                "autocapitalize": "none",
                "spellcheck": "false",
            }
        ),
        help_text=_("6 chiffres de votre application, ou un code de secours."),
    )

    def clean_jeton(self):
        return self.cleaned_data["jeton"].replace(" ", "").replace("-", "").lower()


class CodeTotpForm(CodeForm):
    jeton = forms.RegexField(
        label=_("Code à 6 chiffres"),
        regex=r"^\s*\d{3}\s?\d{3}\s*$",
        error_messages={"invalid": _("Saisissez les 6 chiffres affichés par l'application.")},
        widget=forms.TextInput(
            attrs={
                "autocomplete": "one-time-code",
                "inputmode": "numeric",
                "class": "saisie code-mfa",
                "pattern": r"\d{3}\s?\d{3}",
                "maxlength": "7",
            }
        ),
    )
