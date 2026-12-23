"""Génère les jetons NÉVARYS (E02-D) depuis les sources jetons/*.json.

    python3 scripts/jetons/generer.py              # écrit static/css/nv-jetons.css et mobile/src/jetons.ts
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


def generer_css():
    d, t = design(), lire("themes.json")
    imperial, quiet = t["imperial"], dict(d["semantic"])
    # Le défaut est Imperial Nocturne : les sémantiques E01-D servent de repli pour ce que le thème ne redéfinit pas.
    racine = d["primitive"] | {**quiet, **imperial["commun"]}
    composants = {k: v for k, v in d["component"].items() if k not in DOCUMENTAIRES}
    lignes = [f"/* {NOTE} */", bloc(":root", racine)]
    for nom in t["plateformes"]:
        if imperial[nom]:
            lignes.append(bloc(f'[data-nv-plateforme="{nom}"]', imperial[nom]))
    couleurs = {
        k: v
        for k, v in quiet.items()
        if k.split("-")[0] in {"surface", "text", "border", "action", "status", "decor", "elevation", "focus"}
    }
    base = {
        **couleurs,
        **t["quiet"]["alias"],
        "platform-accent": "{color.champagne}",
        "platform-secondary": "{color.cachemire}",
        "platform-surface-tint": "{color.anthracite}",
    }
    lignes.append(bloc('[data-nv-theme="quiet"]', base))
    for nom in t["plateformes"]:
        lignes.append(bloc(f'[data-nv-theme="quiet"][data-nv-plateforme="{nom}"]', plateforme_quiet(d, nom)))
    # Une propriété personnalisée se résout là où elle est déclarée : les jetons de composant sont donc redéclarés sur
    # chaque porteur de plateforme, sinon ils garderaient les couleurs de :root.
    lignes.append(bloc(":root,[data-nv-plateforme]", composants))
    lignes.append(bloc(":root", mouvement(), "nvm"))
    return "\n".join(lignes) + "\n"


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
    attendus = {CIBLE_CSS: generer_css(), CIBLE_TS: generer_ts()}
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
