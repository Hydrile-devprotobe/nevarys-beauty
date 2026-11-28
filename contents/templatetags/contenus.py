"""Rendu sûr du texte éditorial : tout est échappé, seules des balises produites ici sont émises."""

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def corps_html(texte):
    """Paragraphes (lignes vides), titres (« ## »), listes (« - »). Aucun HTML saisi n'est interprété."""
    blocs, sortie = (texte or "").replace("\r\n", "\n").split("\n\n"), []
    for bloc in blocs:
        lignes = [ligne for ligne in bloc.split("\n") if ligne.strip()]
        if not lignes:
            continue
        if lignes[0].startswith("## "):
            sortie.append(f"<h2>{escape(lignes[0][3:].strip())}</h2>")
            lignes = lignes[1:]
            if not lignes:
                continue
        if all(ligne.lstrip().startswith("- ") for ligne in lignes):
            sortie.append(
                "<ul>" + "".join(f"<li>{escape(ligne.lstrip()[2:].strip())}</li>" for ligne in lignes) + "</ul>"
            )
        else:
            sortie.append("<p>" + "<br>".join(escape(ligne.strip()) for ligne in lignes) + "</p>")
    return mark_safe("".join(sortie))  # noqa: S308 — chaque fragment est construit ici à partir de texte échappé
