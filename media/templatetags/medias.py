"""Balise d'image responsive : srcset des dérivés et dimensions déclarées."""

from django import template
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()


def url_derive(media, largeur, urlconf=None):
    return reverse(
        "medias:derive", urlconf=urlconf, kwargs={"cle": media.cle, "empreinte": media.empreinte, "largeur": largeur}
    )


@register.simple_tag
def image_media(media, tailles="(min-width: 1024px) 40vw, 100vw", classe="", prioritaire=False, alt=None):
    if media is None or not media.derives:
        return ""
    largeurs = media.tailles()
    srcset = ", ".join(f"{url_derive(media, lg)} {media.derives[str(lg)]['l']}w" for lg in largeurs)
    defaut = largeurs[1] if len(largeurs) > 1 else largeurs[0]
    info = media.derives[str(defaut)]
    chargement = mark_safe('fetchpriority="high"' if prioritaire else 'loading="lazy"')  # noqa: S308 — constante
    return format_html(
        '<img src="{}" srcset="{}" sizes="{}" width="{}" height="{}" alt="{}" class="{}" decoding="async" {}>',
        url_derive(media, defaut),
        srcset,
        tailles,
        info["l"],
        info["h"],
        media.alt if alt is None else alt,
        classe,
        chargement,
    )


@register.simple_tag
def url_media(media, largeur=640):
    if media is None or str(largeur) not in media.derives:
        return ""
    return url_derive(media, largeur)
