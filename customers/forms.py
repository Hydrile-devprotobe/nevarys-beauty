from django import forms
from django.utils.translation import gettext_lazy as _l

from catalog.models import ZoneLivraison, marche_actif
from orders.services import _normaliser_texte, telephone_e164

from .models import AdresseClient

MOT_DE_PASSE_AIDE = _l("12 caractères minimum, sans mot de passe courant ni suite évidente.")


def _saisie(champ, autocomplete=None, **attrs):
    champ.widget.attrs.setdefault("class", "saisie")
    if autocomplete:
        champ.widget.attrs["autocomplete"] = autocomplete
    champ.widget.attrs.update(attrs)


class InscriptionForm(forms.Form):
    prenom = forms.CharField(label=_l("Prénom"), max_length=60, required=False)
    nom = forms.CharField(label=_l("Nom"), max_length=60, required=False)
    email = forms.EmailField(label=_l("Adresse e-mail"), max_length=120)
    telephone = forms.CharField(
        label=_l("Téléphone"),
        max_length=20,
        required=False,
        help_text=_l("Facultatif. Numéro camerounais pour la livraison."),
    )
    mot_de_passe = forms.CharField(label=_l("Mot de passe"), widget=forms.PasswordInput, help_text=MOT_DE_PASSE_AIDE)
    actualites = forms.BooleanField(
        label=_l("Je souhaite recevoir les actualités et offres NÉVARYS par e-mail."),
        required=False,
        help_text=_l("Facultatif, désactivé par défaut. Modifiable à tout moment."),
    )
    cgv = forms.BooleanField(
        label=_l("J’accepte les conditions de vente et la politique de confidentialité."),
        error_messages={"required": _l("Acceptez les conditions pour créer votre compte.")},
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["prenom"], "given-name")
        _saisie(self.fields["nom"], "family-name")
        _saisie(self.fields["email"], "email", inputmode="email", autocapitalize="none", spellcheck="false")
        _saisie(self.fields["telephone"], "tel-national", inputmode="tel")
        _saisie(self.fields["mot_de_passe"], "new-password")

    def clean_telephone(self):
        valeur = self.cleaned_data["telephone"].strip()
        if not valeur:
            return ""
        e164 = telephone_e164(valeur, marche_actif().code)
        if not e164:
            raise forms.ValidationError(_l("Saisissez un numéro camerounais valide, par exemple 6 99 00 00 00."))
        return e164


class ConnexionForm(forms.Form):
    email = forms.EmailField(label=_l("Adresse e-mail"), max_length=120)
    mot_de_passe = forms.CharField(label=_l("Mot de passe"), widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["email"], "username", inputmode="email", autocapitalize="none", spellcheck="false")
        _saisie(self.fields["mot_de_passe"], "current-password")


class CodeForm(forms.Form):
    code = forms.CharField(label=_l("Code à 6 chiffres"), max_length=12, min_length=6)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(
            self.fields["code"],
            "one-time-code",
            inputmode="numeric",
            pattern="[0-9 ]*",
            maxlength="12",
            autocapitalize="none",
            spellcheck="false",
        )
        self.fields["code"].widget.attrs["class"] = "saisie saisie-code"


class EmailSeulForm(forms.Form):
    email = forms.EmailField(label=_l("Adresse e-mail"), max_length=120)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["email"], "email", inputmode="email", autocapitalize="none", spellcheck="false")


class NouveauMotDePasseForm(forms.Form):
    mot_de_passe = forms.CharField(
        label=_l("Nouveau mot de passe"), widget=forms.PasswordInput, help_text=MOT_DE_PASSE_AIDE
    )
    confirmation = forms.CharField(label=_l("Confirmer le mot de passe"), widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["mot_de_passe"], "new-password")
        _saisie(self.fields["confirmation"], "new-password")

    def clean(self):
        données = super().clean()
        if (
            données.get("mot_de_passe")
            and données.get("confirmation")
            and données["mot_de_passe"] != données["confirmation"]
        ):
            self.add_error("confirmation", _l("Les deux mots de passe ne correspondent pas."))
        return données


class ChangerMotDePasseForm(NouveauMotDePasseForm):
    actuel = forms.CharField(label=_l("Mot de passe actuel"), widget=forms.PasswordInput)

    field_order = ["actuel", "mot_de_passe", "confirmation"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["actuel"], "current-password")


class MotDePasseSeulForm(forms.Form):
    mot_de_passe = forms.CharField(label=_l("Mot de passe"), widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["mot_de_passe"], "current-password")


class ProfilForm(forms.Form):
    prenom = forms.CharField(label=_l("Prénom"), max_length=60, required=False)
    nom = forms.CharField(label=_l("Nom"), max_length=60, required=False)
    telephone = forms.CharField(
        label=_l("Téléphone"),
        max_length=20,
        required=False,
        help_text=_l("Facultatif. Utilisé pour préremplir la livraison."),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _saisie(self.fields["prenom"], "given-name")
        _saisie(self.fields["nom"], "family-name")
        _saisie(self.fields["telephone"], "tel-national", inputmode="tel")

    clean_telephone = InscriptionForm.clean_telephone


class PreferencesForm(forms.Form):
    actualites = forms.BooleanField(
        label=_l("Recevoir les actualités et offres NÉVARYS par e-mail"),
        required=False,
        help_text=_l("Désactivé par défaut. Les e-mails de commande et de sécurité restent envoyés."),
    )


class AdresseForm(forms.ModelForm):
    par_defaut = forms.BooleanField(label=_l("Utiliser comme adresse par défaut"), required=False)

    class Meta:
        model = AdresseClient
        fields = ["libelle", "nom_complet", "telephone", "zone", "quartier", "repere"]
        labels = {
            "libelle": _l("Nom de l’adresse"),
            "nom_complet": _l("Nom du destinataire"),
            "telephone": _l("Téléphone de livraison"),
            "zone": _l("Ville de livraison"),
            "quartier": _l("Quartier"),
            "repere": _l("Repère de livraison"),
        }
        help_texts = {"libelle": _l("Par exemple : Domicile, Bureau.")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        marche = marche_actif()
        self.fields["zone"].queryset = ZoneLivraison.objects.livrables(marche)
        self.fields["zone"].empty_label = None
        self.fields["repere"].required = False
        for nom, champ in self.fields.items():
            if nom != "par_defaut":
                _saisie(champ)
        _saisie(self.fields["nom_complet"], "name")
        _saisie(self.fields["telephone"], "tel-national", inputmode="tel")
        self.fields["zone"].widget.attrs["class"] = "saisie"

    def clean_telephone(self):
        e164 = telephone_e164(self.cleaned_data["telephone"], marche_actif().code)
        if not e164:
            raise forms.ValidationError(_l("Saisissez un numéro camerounais valide, par exemple 6 99 00 00 00."))
        return e164

    def clean(self):
        donnees = super().clean()
        zone, quartier = donnees.get("zone"), (donnees.get("quartier") or "").strip()
        if zone is not None and quartier:
            connus = {_normaliser_texte(q): q for q in zone.quartiers}
            if connus:
                trouve = connus.get(_normaliser_texte(quartier))
                if trouve is None:
                    self.add_error(
                        "quartier",
                        _l("Nous ne livrons pas encore ce quartier. Quartiers desservis : %(q)s.")
                        % {"q": ", ".join(zone.quartiers)},
                    )
                else:
                    donnees["quartier"] = trouve
        return donnees
