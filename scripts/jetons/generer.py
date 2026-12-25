"""Génère les jetons NÉVARYS (E02-D) depuis les sources jetons/*.json.

    python3 scripts/jetons/generer.py              # écrit nv-jetons.css, nv-quiet.css et mobile/src/jetons.ts
    python3 scripts/jetons/generer.py --verifier   # échoue si un fichier généré diffère de sa source

Deux espaces séparés : --nv-* (design, 172 feuilles E01-D) et --nvm-* (mouvement, 61 jetons E01-E). Déterministe :
ordre des sources, aucune date, bibliothèque standard seulement.
"""

import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SOURCES = RACINE / "jetons"
CIBLE_CSS = RACINE / "static" / "css" / "nv-jetons.css"
CIBLE_QUIET = RACINE / "static" / "css" / "nv-quiet.css"
CIBLE_TS = RACINE / "mobile" / "src" / "jetons.ts"

# Feuilles documentaires de E01-D : des consignes, pas des valeurs CSS. Conservées dans la source, jamais émises.
DOCUMENTAIRES = {"price-format", "nav-bottom-reserve"}
NOTE = "GÉNÉRÉ par scripts/jetons/generer.py depuis jetons/*.json — ne pas modifier à la main."


def lire(nom):
    return json.loads((SOURCES / nom).read_text(encoding="utf-8"))


def feuilles(arbre, prefixe=""):
    """Aplatit un arbre de jetons en paires (nom-complet, valeur), dans l'ordre de la source."""
    for cle, valeur in arbre.items():
        if isinstance(valeur, dict):
            yield from feuilles(valeur, f"{prefixe}{cle}-")
        else:
            yield f"{prefixe}{cle}", valeur


def design():
    source = lire("design.json")
    return {niveau: dict(feuilles(source[niveau])) for niveau in ("primitive", "semantic", "component", "themes")}


def mouvement():
    return dict(feuilles(lire("motion.json")["tokens"]))


def css(valeur, espace="nv"):
    if not isinstance(valeur, str):
        return str(valeur)
    return re.sub(r"\{([^}]+)\}", lambda m: f"var(--{espace}-{m.group(1).replace('.', '-')})", valeur)


def plateforme_quiet(jetons, nom):
    """Accents de plateforme de E01-D (themes.platform.*) ; les consignes rédigées ne sont pas des valeurs CSS."""
    champs = {"accent": "platform-accent", "secondary": "platform-secondary", "surface-tint": "platform-surface-tint"}
    return {
        c: jetons["themes"][f"platform-{nom}-{s}"]
        for s, c in champs.items()
        if f"platform-{nom}-{s}" in jetons["themes"]
    }


def bloc(selecteur, valeurs, espace="nv"):
    return selecteur + "{" + "".join(f"--{espace}-{k}:{css(v, espace)};" for k, v in valeurs.items()) + "}"


def composants(d):
    """Une propriété personnalisée se résout là où elle est déclarée : les jetons de composant sont donc redéclarés sur
    chaque porteur de plateforme, sinon ils garderaient les couleurs de :root."""
    valeurs = {k: v for k, v in d["component"].items() if k not in DOCUMENTAIRES}
    return bloc(":root,[data-nv-plateforme]", valeurs)


def quiet_commun(d, t):
    return (
        d["semantic"]
        | t["quiet"]["alias"]
        | {
            "platform-accent": "{color.champagne}",
            "platform-secondary": "{color.cachemire}",
            "platform-surface-tint": "{color.anthracite}",
        }
    )


def quiet_plateforme(d, t, nom):
    """Accents de E01-D, puis la palette propre à la plateforme (C03), qui l'emporte."""
    return plateforme_quiet(d, nom) | t["quiet"].get(nom, {})


def generer_css():
    """Feuille en service : Imperial Nocturne seul."""
    d, t = design(), lire("themes.json")
    imperial = t["imperial"]
    # Les sémantiques E01-D servent de repli pour ce que le thème ne redéfinit pas.
    racine = d["primitive"] | {**d["semantic"], **imperial["commun"]}
    lignes = [f"/* {NOTE} */", bloc(":root", racine)]
    for nom in t["plateformes"]:
        if imperial[nom]:
            lignes.append(bloc(f'[data-nv-plateforme="{nom}"]', imperial[nom]))
    lignes.append(composants(d))
    lignes.append(bloc(":root", mouvement(), "nvm"))
    return "\n".join(lignes) + "\n"


def jetons_lus(definitions):
    """Noms (« nv-… », « nvm-… ») réellement lus par les feuilles, les scripts et les gabarits, références comprises."""
    fichiers = [p for p in (RACINE / "static" / "css").glob("*.css") if p not in (CIBLE_CSS, CIBLE_QUIET)]
    fichiers += [*(RACINE / "static" / "js").glob("*.js"), *RACINE.glob("*/templates/**/*.html")]
    fichiers += [*(RACINE / "templates").rglob("*.html"), SOURCES / "quiet.css"]
    a_voir = set()
    for f in sorted(fichiers):
        a_voir |= set(re.findall(r"--(nvm?-[\w-]+)", f.read_text(encoding="utf-8")))
    lus = set()
    while a_voir:
        nom = a_voir.pop()
        lus.add(nom)
        for valeur in definitions.get(nom, ()):
            references = {"nv-" + r.replace(".", "-") for r in re.findall(r"\{([^}]+)\}", str(valeur))}
            a_voir |= references - lus
    return lus


def generer_quiet():
    """Feuille du thème cible, autonome : elle remplace la feuille en service au lieu de s'y ajouter (budget CSS).
    Elle ne porte donc que les jetons lus ; l'oubli d'un jeton nouvellement lu fait échouer les tests de dérive."""
    d, t = design(), lire("themes.json")
    commun = quiet_commun(d, t)
    propres = {nom: quiet_plateforme(d, t, nom) for nom in t["plateformes"]}
    composant = {k: v for k, v in d["component"].items() if k not in DOCUMENTAIRES}
    definitions = {}
    for valeurs in (d["primitive"], commun, composant, *propres.values()):
        for k, v in valeurs.items():
            definitions.setdefault(f"nv-{k}", []).append(v)
    definitions.update({f"nvm-{k}": [v] for k, v in mouvement().items()})
    lus = jetons_lus(definitions)

    def utiles(valeurs, espace="nv"):
        return {k: v for k, v in valeurs.items() if f"{espace}-{k}" in lus}

    lignes = [f"/* {NOTE} */", bloc(":root", utiles(d["primitive"]))]
    lignes.append(bloc(':root,[data-nv-theme="quiet"]', utiles(commun)))
    for nom, valeurs in propres.items():
        lignes.append(bloc(f'[data-nv-theme="quiet"][data-nv-plateforme="{nom}"]', utiles(valeurs)))
    lignes.append(bloc(":root,[data-nv-plateforme]", utiles(composant)))
    lignes.append(bloc(":root", utiles(mouvement(), "nvm"), "nvm"))
    return "\n".join(lignes) + "\n" + (SOURCES / "quiet.css").read_text(encoding="utf-8")


def natif(valeur):
    """Valeur utilisable par React Native : nombres pour px et ms, tableau pour une courbe."""
    if isinstance(valeur, str):
        if m := re.fullmatch(r"(-?\d+(?:\.\d+)?)(px|ms)", valeur):
            return float(m[1]) if "." in m[1] else int(m[1])
        if m := re.fullmatch(r"cubic-bezier\(([^)]*)\)", valeur):
            return [float(x) for x in m[1].split(",")]
    return valeur


def resoudre(valeur, table):
    while isinstance(valeur, str) and (m := re.fullmatch(r"\{([^}]+)\}", valeur)):
        valeur = table[m[1].replace(".", "-")]
    return valeur


def ts(nom, objet):
    corps = "".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)},\n" for k, v in objet.items())
    return f"export const {nom} = {{\n{corps}}} as const;\n"


def generer_ts():
    d, t = design(), lire("themes.json")
    table = d["primitive"] | d["semantic"]
    exclus = ("ref-imperial", "z-", "breakpoint-", "easing-", "duration-", "line-height-")
    primitives = {k: natif(v) for k, v in d["primitive"].items() if not k.startswith(exclus)}
    semantique = {k: resoudre(v, table) for k, v in d["semantic"].items()}
    quiet = {
        k: v for k, v in semantique.items() if k.split("-")[0] in {"surface", "text", "border", "action", "status"}
    }
    mobile = {
        f"platform-{k}": natif(resoudre(v, table))
        for k, v in feuilles(lire("design.json")["themes"]["platform"]["mobile"])
    }
    parties = [f"// {NOTE}\n"]
    parties.append(
        "/** Couleurs en service (Imperial Nocturne) : mêmes valeurs que le web. */\n"
        + ts("couleursImperial", t["couleurs-mobile"])
    )
    parties.append(
        "/** Imperial adouci (C03, P2-03) : actif seulement si la variable dédiée est posée à la construction. */\n"
        + ts("couleursAdouci", t["couleurs-mobile-adouci"])
    )
    parties.append(
        "/** Jetons de design E01-D : espaces, rayons, tailles, opacités, palette d'étude. */\n"
        + ts("jetonsDesign", primitives)
    )
    parties.append(
        "/** Thème d'étude Quiet Luxury : non actif, réservé à l'arbitrage du propriétaire. */\n"
        + ts("couleursQuiet", quiet | mobile)
    )
    parties.append(
        "/** Jetons de mouvement E01-E : durées en ms, courbes en points de Bézier. */\n"
        + ts("jetonsMouvement", {k: natif(v) for k, v in mouvement().items()})
    )
    return "\n".join(parties)


def main():
    attendus = {CIBLE_CSS: generer_css(), CIBLE_QUIET: generer_quiet(), CIBLE_TS: generer_ts()}
    if "--verifier" in sys.argv:
        ecarts = [
            str(p.relative_to(RACINE))
            for p, texte in attendus.items()
            if not p.exists() or p.read_text(encoding="utf-8") != texte
        ]
        print("jetons à jour" if not ecarts else "dérive : " + ", ".join(ecarts))
        return 1 if ecarts else 0
    for p, texte in attendus.items():
        p.write_text(texte, encoding="utf-8")
        print(p.relative_to(RACINE), len(texte.encode()), "octets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
