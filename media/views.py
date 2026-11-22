"""Diffusion des dérivés.

BEAUTY lit uniquement l'espace public, sous la version courante : la
réponse est cacheable (URL versionnée). WORKSHOP lit l'espace privé pour les
aperçus, sans cache, selon les droits de l'équipe.
"""

from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET

from . import acces
from .models import Media
from .services import cle_privee, lire_publie
from .stockage import ObjetIntrouvable, stockage


@require_GET
def derive(request, cle, empreinte, largeur):
    media = get_object_or_404(Media, cle=cle)
    surface = getattr(request, "surface", None)
    if str(largeur) not in media.derives:
        raise Http404
    if surface == "beauty":
        if empreinte != media.empreinte or not acces.visible_sur_beauty(media):
            raise Http404
        contenu = lire_publie(media, largeur)
        cache = f"public, max-age={settings.NEVARYS_MEDIA_CACHE_SECONDES}, immutable"
    elif surface == "workshop" and acces.visible_sur_workshop(request.user):
        try:
            contenu = stockage().lire(cle_privee(media, largeur))
        except ObjetIntrouvable:
            contenu = None
        cache = "private, no-store"
    else:
        raise Http404
    if contenu is None:
        raise Http404
    reponse = HttpResponse(contenu, content_type="image/webp")
    reponse["Cache-Control"] = cache
    reponse["X-Content-Type-Options"] = "nosniff"
    reponse["Content-Security-Policy"] = "default-src 'none'"
    return reponse
