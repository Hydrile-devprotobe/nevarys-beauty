"""Balise d'image responsive : srcset des dérivés et dimensions déclarées."""

from django import template
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from media.models import Media

register = template.Library()


def url_derive(media, largeur, urlconf=None):
    return reverse(
        "medias:derive", urlconf=urlconf, kwargs={"cle": media.cle, "empreinte": media.empreinte, "largeur": largeur}
    )


def _masque(context, media):
    """Sur BEAUTY, un visuel non publié n'est jamais référencé (repli sans image)."""
    requete = context.get("request")
    surface = getattr(requete, "surface", None) if requete is not None else None
    return surface != "workshop" and not context.get("apercu") and not (media.est_publie and media.publiable)


@register.simple_tag(takes_context=True)
def image_media(context, media, tailles="(min-width: 1024px) 40vw, 100vw", classe="", prioritaire=False, alt=None):
    if not isinstance(media, Media) or not media.derives or _masque(context, media):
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


@register.simple_tag(takes_context=True)
def url_media(context, media, largeur=640):
    if not isinstance(media, Media) or str(largeur) not in media.derives or _masque(context, media):
        return ""
    return url_derive(media, largeur)
