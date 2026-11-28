from django import forms
from django.utils.translation import gettext_lazy as _l

NOTES = [
    (5, _l("5 — Excellent")),
    (4, _l("4 — Très bien")),
    (3, _l("3 — Correct")),
    (2, _l("2 — Décevant")),
    (1, _l("1 — Mauvais")),
]


class AvisForm(forms.Form):
    note = forms.TypedChoiceField(
        label=_l("Votre note"),
        choices=NOTES,
        coerce=int,
        widget=forms.RadioSelect,
        error_messages={"required": _l("Choisissez une note de 1 à 5.")},
    )
    titre = forms.CharField(label=_l("Titre"), max_length=80, required=False)
    texte = forms.CharField(
        label=_l("Votre avis"),
        max_length=1500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text=_l("Parlez du produit lui-même. Aucune coordonnée personnelle : l'avis est relu avant publication."),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nom in ("titre", "texte"):
            self.fields[nom].widget.attrs["class"] = "saisie"


class DecisionForm(forms.Form):
    action = forms.ChoiceField(choices=[("publier", ""), ("refuser", ""), ("retirer", ""), ("repondre", "")])
    motif = forms.CharField(max_length=200, required=False)
    reponse = forms.CharField(max_length=800, required=False)
