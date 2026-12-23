"""Fichiers statiques de production : feuilles de style allégées avant empreinte et compression (E02-D).

Seules les feuilles du projet (css/*.css) sont concernées : commentaires et blancs inutiles retirés dans STATIC_ROOT,
jamais dans les sources. Aucune dépendance ; les chaînes et les url() sont conservées telles quelles.
"""

import re

from whitenoise.storage import CompressedManifestStaticFilesStorage

JETON = re.compile(r"""(/\*.*?\*/)|("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|url\([^)]*\))|(\s+)""", re.S)


def alleger(css):
    """Retire les commentaires et réduit les blancs, sans toucher aux chaînes ni aux url(). Idempotent."""

    def remplacer(m):
        if m[1] is not None:
            return " "
        return m[2] if m[2] is not None else " "

    morceaux, fin = [], 0
    for m in JETON.finditer(css):
        morceaux += [(css[fin : m.start()], False), (remplacer(m), m[2] is not None)]
        fin = m.end()
    morceaux.append((css[fin:], False))
    # Les chaînes protégées sont mises de côté pendant la réduction des blancs.
    gardes = [t for t, garde in morceaux if garde]
    texte = "".join("\0" if garde else t for t, garde in morceaux)
    texte = re.sub(r"\s+", " ", texte)
    texte = re.sub(r"\s*([{};])\s*", r"\1", texte)
    texte = re.sub(r",\s+", ",", texte)
    texte = re.sub(r"([\w-]):\s+", r"\1:", texte).replace(";}", "}").strip()
    suite = iter(gardes)
    return re.sub("\0", lambda _m: next(suite), texte)


class StatiquesAllegees(CompressedManifestStaticFilesStorage):
    def post_process(self, paths, dry_run=False, **options):
        if not dry_run:
            paths = dict(paths)
            for nom in paths:
                if nom.startswith("css/") and nom.endswith(".css"):
                    with self.open(nom) as f:
                        source = f.read().decode("utf-8")
                    with open(self.path(nom), "w", encoding="utf-8") as f:
                        f.write(alleger(source))
                    paths[nom] = (self, nom)  # l'empreinte se calcule sur la copie allégée, plus sur la source
        yield from super().post_process(paths, dry_run, **options)
