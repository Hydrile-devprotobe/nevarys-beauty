"""LOT R2 V04 — recense (et retire avec --ecrire) les règles dont une classe n'est plus utilisée nulle part
(gabarits, JavaScript, Python, autre feuille), après recherche des usages statiques et dynamiques.

    python3 -I scripts/r2/v4/orphelins_css.py <feuille.css> [--ecrire]
Une règle n'est retirée que si TOUS ses sélecteurs (séparés par des virgules) contiennent une classe orpheline.
Les @font-face, @keyframes et @media sont conservés tels quels ; les règles internes d'un @media suivent la même règle.
"""

import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[3]


def usages():
    texte = ""
    for motif in ("*.html", "*.js", "*.py", "*.css"):
        for f in RACINE.rglob(motif):
            s = str(f)
            if any(x in s for x in ("/.venv/", "/node_modules/", "/staticfiles/", "/mobile/", "/var/")):
                continue
            if f.name == sys.argv[1].split("/")[-1]:
                continue
            texte += f.read_text("utf-8", errors="ignore")
    return texte


def main(feuille, ecrire):
    css = Path(feuille).read_text("utf-8")
    ext = usages()
    classes = set(re.findall(r"\.([a-zA-Z][\w-]*)", css))
    # une classe est orpheline si absente de tout fichier hors cette feuille ET non fabriquée dynamiquement dans la
    # feuille
    orphelines = {
        c for c in classes if c not in ext and not c.startswith("nv-sup")
    }  # nv-sup--* : classes composées dynamiquement par nv3.js
    # une classe peut être posée par la feuille elle-même via un autre sélecteur composé : on ne la garde que si
    # utilisée ailleurs
    retire = 0

    def filtrer(bloc):
        nonlocal retire
        sorties, j, n = [], 0, len(bloc)
        while j < n:
            k = bloc.find("{", j)
            if k < 0:
                sorties.append(bloc[j:])
                break
            prelude = bloc[j:k]
            d, m = 1, k + 1
            while d and m < n:
                d += (bloc[m] == "{") - (bloc[m] == "}")
                m += 1
            corps = bloc[k + 1 : m - 1]
            commentaires = re.findall(r"/\*.*?\*/", prelude, flags=re.S)
            tete_sans = re.sub(r"/\*.*?\*/", "", prelude, flags=re.S).strip()
            if tete_sans.startswith("@media") or tete_sans.startswith("@supports"):
                interne = filtrer(corps)
                if interne.strip():
                    sorties.append(prelude + "{" + interne + "}")
                else:
                    retire += 1
            elif tete_sans.startswith("@"):
                sorties.append(prelude + "{" + corps + "}")
            else:
                sels = [s.strip() for s in tete_sans.split(",") if s.strip()]
                gardes = [s for s in sels if not any(c in orphelines for c in re.findall(r"\.([a-zA-Z][\w-]*)", s))]
                if gardes:
                    sorties.append("".join(commentaires) + ",\n".join(gardes) + "{" + corps + "}")
                    retire += len(sels) - len(gardes)
                else:
                    retire += 1
            j = m
        return "\n".join(x.strip("\n") for x in sorties if x.strip())

    nouveau = filtrer(css)
    print(f"{len(orphelines)} classes orphelines ; {retire} règles retirées ; {len(css)} -> {len(nouveau)} octets")
    print("classes orphelines :", ", ".join(sorted(orphelines))[:1500])
    if ecrire:
        Path(feuille).write_text(nouveau + "\n", "utf-8")


if __name__ == "__main__":
    main(sys.argv[1], "--ecrire" in sys.argv)
