"""Minimisation des données personnelles dans les TEXTES LIBRES (motifs, preuves, notes) : un numéro de téléphone ou une
adresse e-mail saisi par mégarde est masqué AVANT enregistrement. Les références techniques (commande, appel, pièce)
ne sont pas touchées : seules les suites de 9 chiffres ou plus et les adresses e-mail le sont."""

import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_NUMERO = re.compile(r"(?<![\w])\+?\d(?:[\s.-]?\d){8,}(?![\w])")


def masquer_donnees_personnelles(texte):
    texte = _EMAIL.sub("[e-mail masqué]", texte or "")
    return _NUMERO.sub("[numéro masqué]", texte)
