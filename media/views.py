from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET

from . import acces
from .models import Media
from .traitement import lire_derive


@require_GET
def derive(request, cle, empreinte, largeur):
    media = get_object_or_404(Media, cle=cle)
    surface = getattr(request, "surface", None)
    if surface == "beauty":
        if empreinte != media.empreinte or not acces.visible_sur_beauty(media):
            raise Http404
        cache = "public, max-age=31536000, immutable"
    elif surface == "workshop" and acces.visible_sur_workshop(request.user):
        cache = "private, no-store"
    else:
        raise Http404
    try:
        contenu = lire_derive(media, largeur)
    except FileNotFoundError:
        contenu = None
    if contenu is None:
        raise Http404
    reponse = HttpResponse(contenu, content_type="image/webp")
    reponse["Cache-Control"] = cache
    reponse["X-Content-Type-Options"] = "nosniff"
    return reponse
