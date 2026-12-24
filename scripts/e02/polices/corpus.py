"""C02 (V02) : corpus des sous-ensembles de polices. Aucune donnée de la base ni donnée personnelle : seulement
des plages linguistiques et les titres fixes écrits dans les gabarits.

COURANT : lettres, chiffres, ponctuation et signes usuels d'une interface en français, € et flèches.
NOMS : répertoire des noms d'articles et de rubriques (Playfair 500 droit et italique, Cormorant 500).
TITRES : texte fixe des quatre titres de l'accueil BEAUTY, servis par les familles « NV Titres ».
Les graisses et styles sans sous-ensemble restent servis par les fichiers d'origine, comme avant.
Tout autre caractère (symbole rare, lettre étrangère, ɛ ɔ ŋ ɓ ɗ) est servi par le fichier d'origine, inchangé, ou
par la police système quand l'origine ne le contient pas (comme avant)."""

_LETTRES = "".join(map(chr, range(0x41, 0x5B))) + "".join(map(chr, range(0x61, 0x7B))) + "0123456789"
_FRANCAIS = "àâçéèêëîïôöùûüœ"
COURANT = _LETTRES + _FRANCAIS + "ÀÂÇÈÉÊËÎÔŒ" + " \u00a0\u202f\u2009.,;:!?'’‘\"“”«»()-–—…·•/%+&@#*_°€→←−©®=×"
# Signes rares dans le texte courant (Manrope) : petit fichier à part, chargé seulement quand une page les emploie.
SIGNES_RARES = "ÂÇÈÊËÎÔŒ‘“”_@#*→←−"
NOMS = _LETTRES + _FRANCAIS + "É" + " \u00a0'’-&.,()…"

# (groupe, variante) -> textes ; le test core.tests.test_polices compare ces ensembles aux gabarits.
TITRES = {
    ("affiche", "titres-400"): ["NÉVARYS", "Votre beauté."],
    ("affiche", "titres-400i"): ["Votre signature."],
    ("cormorant", "titres-400"): [
        "Collections",
        "signatures",
        "Crystal Filters",
        "La Boutique NÉVARYS",
        "La boutique se prépare",
        "AI Glass Concierge",
        "Imperial Privilege",
    ],
    ("cormorant", "titres-400i"): ["Collection"],
}
# Signes des pages que Manrope n'a pas (espace fine insécable des prix, ⌘) : le repli ne doit pas être demandé.
ABSENTS_CONNUS = "\u202f\u2318"
# PF italique 500 sert aussi les titres d'écran de B02 à B10 : leur ponctuation est un petit fichier à part,
# chargé seulement quand un titre l'emploie (B01 n'en a pas besoin).
PONCTUATION_TITRES = "?!:;«»–—…°/"


def texte(groupe, variante):
    """Caractères demandés pour un sous-ensemble, triés et sans doublon."""
    if (groupe, variante) in TITRES:
        caracteres = "".join(TITRES[groupe, variante])
    elif (groupe, variante) == ("affiche", "500i-signes"):
        caracteres = PONCTUATION_TITRES
    elif (groupe, variante) == ("manrope", "courant-signes"):
        caracteres = SIGNES_RARES
    elif (groupe, variante) == ("manrope", "courant"):
        caracteres = "".join(c for c in COURANT if c not in SIGNES_RARES)
    else:
        caracteres = NOMS
    return "".join(sorted(set(caracteres)))
