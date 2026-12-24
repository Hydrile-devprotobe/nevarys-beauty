"""Inventaire du mouvement web, tiré des feuilles de style (E02-F).

    python scripts/jetons/mouvement.py              écrit docs/e02/partie02_v02/c05/INVENTAIRE_MOTION.csv
    python scripts/jetons/mouvement.py --verifier   échoue si l'inventaire est périmé ou une règle enfreinte

Règles E01-E : durées et courbes prises dans les jetons, images clés et transitions limitées à transform et opacity,
jamais de propriété de mise en page, un but pour chaque animation. Seule exception : display et overlay sur les fenêtres
(dialog), qui ne sont pas interpolées et rendent la fermeture réversible. Couleur, bordure et ombre changent sans fondu.
Repli commun : la règle « mouvement réduit » de nevarys.css. L'inventaire de la V01 reste dans partie02_v01/.
"""

import csv
import io
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "docs/e02/partie02_v02/c05/INVENTAIRE_MOTION.csv"
IGNOREES = {"nv-jetons.css"}
COMPOSITEUR = {"transform", "opacity"}
DISCRETES = {"display", "overlay"}
# But de chaque animation, par sélecteur : le premier motif qui convient l'emporte.
BUTS = (
    (r"::view-transition", "Relier deux pages sans retarder la navigation"),
    (r"squelette", "Indiquer un chargement (4 passages au plus)"),
    (r"spinner|aria-busy", "Indiquer une attente en cours"),
    (r"toast", "Annoncer un message, puis le retirer"),
    (r"^dialog|visionneuse|nv-fenetre|nv-sup", "Ouvrir et fermer une fenêtre, réversible en cours de route"),
    (r"panneau|tiroir|nv3-tiroir", "Montrer d'où vient un panneau"),
    (r"menu-mobile|w-menu", "Montrer l'ouverture d'un menu"),
    (r"accordeon|w-groupe|nw-chev", "Indiquer l'état plié ou déplié"),
    (r"nv-incline", "Donner de la profondeur au visuel principal (niveau immersif)"),
    (r"grille-produits > li|univers > li", "Accompagner le défilement, sous le premier écran"),
    (r"ouverture|vedette", "Entrée en scène unique de l'accueil"),
    (r"messages|avis|nw-gw", "Faire remarquer un message ou une boîte de connexion"),
    (r"barre", "Répondre au survol d'un graphique"),
    (r"visuel img", "Répondre au survol d'un visuel"),
    (r"tableau", "Suivre la ligne survolée"),
    (r"infobulle|apercu", "Révéler une aide ou une action au survol et au focus"),
    (r".", "Répondre au survol, à la pression ou au focus"),
)


def regles(css):
    """(sélecteur, déclarations) de chaque règle, y compris dans @media et @supports ; images clés à part."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    cles = {}
    for m in re.finditer(r"@keyframes\s+([\w-]+)\s*\{((?:[^{}]*\{[^{}]*\})*)\s*\}", css):
        cles[m[1]] = sorted(
            {p.strip() for bloc in re.findall(r"\{([^{}]*)\}", m[2]) for p in re.findall(r"([\w-]+)\s*:", bloc)}
        )
    css = re.sub(r"@keyframes\s+[\w-]+\s*\{(?:[^{}]*\{[^{}]*\})*\s*\}", "", css)
    return [(re.sub(r"\s+", " ", s).strip(), d) for s, d in re.findall(r"([^{};]+)\{([^{}]*)\}", css)], cles


def morceaux(valeur):
    return [v.strip() for v in re.split(r",(?![^(]*\))", valeur)]


def inventaire():
    lignes, cles, defauts = [], {}, []
    feuilles = [f for f in sorted((RACINE / "static/css").glob("*.css")) if f.name not in IGNOREES]
    lues = {f.name: regles(f.read_text()) for f in feuilles}
    for _, c in lues.values():
        cles |= c
    for nom, (liste, _) in lues.items():
        for selecteur, declarations in liste:
            for prop, valeur in re.findall(
                r"(?:^|;)\s*(transition|animation|transition-duration|animation-duration)\s*:\s*([^;]+)", declarations
            ):
                valeur = valeur.strip()
                if re.match(r"none\b", valeur):
                    continue
                props = set()
                if prop == "transition":
                    props = {m.split()[0] for m in morceaux(valeur)}
                elif prop == "animation":
                    trouvees = [k for k in cles if re.search(rf"(?<![\w-]){re.escape(k)}(?![\w-])", valeur)]
                    props = {p for k in trouvees for p in cles[k]}
                    if not trouvees:
                        defauts.append(f"{nom} : {selecteur} : images clés introuvables")
                durees = sorted(set(re.findall(r"var\((--(?:nvm-dur|d)-[\w]+)", valeur)))
                courbes = sorted(set(re.findall(r"var\((--(?:nvm-easing|e)-[\w]+)", valeur))) or (
                    ["linear"] if "linear" in valeur else []
                )
                if re.search(r"(?<![\w-])(?!0m?s)\d*\.?\d+m?s\b", valeur):
                    defauts.append(f"{nom} : {selecteur} : durée écrite en dur ({valeur})")
                if re.search(r"(?<![\w-])ease(-in|-out|-in-out)?(?![\w-])|cubic-bezier", valeur):
                    defauts.append(f"{nom} : {selecteur} : courbe hors jetons ({valeur})")
                if not durees and "linear both" not in valeur:
                    defauts.append(f"{nom} : {selecteur} : aucune durée de jeton ({valeur})")
                fenetre = prop == "transition" and selecteur.startswith("dialog")
                autorisees = COMPOSITEUR | DISCRETES if fenetre else COMPOSITEUR
                if props - autorisees:
                    defauts.append(f"{nom} : {selecteur} : propriété interdite {sorted(props - autorisees)}")
                but = next(b for motif, b in BUTS if re.search(motif, selecteur))
                nature = "compositeur" if props <= COMPOSITEUR else "fermeture réversible"
                lignes.append(
                    [
                        nom,
                        selecteur[:160],
                        prop,
                        " ".join(sorted(props)),
                        " ".join(durees) or "défilement",
                        " ".join(courbes),
                        nature,
                        but,
                        "aucun mouvement",
                    ]
                )
    return lignes, defauts


def rendu(lignes):
    s = io.StringIO()
    w = csv.writer(s, delimiter=";", lineterminator="\n")
    w.writerow("feuille selecteur type proprietes durees courbes nature but repli_mouvement_reduit".split())
    w.writerows(lignes)
    return s.getvalue()


def main():
    lignes, defauts = inventaire()
    texte = rendu(lignes)
    if "--verifier" not in sys.argv:
        SORTIE.write_text(texte)
    elif not SORTIE.exists() or SORTIE.read_text() != texte:
        defauts.append("INVENTAIRE_MOTION.csv n'est plus à jour : relancer scripts/jetons/mouvement.py")
    composites = sum(x[6] == "compositeur" for x in lignes)
    print(f"{len(lignes)} animations, {composites} limitées à transform et opacity, {len(defauts)} défaut(s)")
    print("\n".join(defauts))
    return bool(defauts)


if __name__ == "__main__":
    sys.exit(main())
