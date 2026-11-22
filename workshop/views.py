from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from accounts import mfa

from .sections import PAR_CLE


@require_GET
def tableau(request):
    return render(
        request, "workshop/tableau.html", {"actif": "tableau", "codes_restants": mfa.codes_restants(request.user)}
    )


@require_GET
def section(request, cle):
    """Module à venir : la permission serveur est déjà appliquée (403)."""
    section = PAR_CLE.get(cle)
    if section is None or section.disponible:
        raise Http404
    if not request.user.has_perm(section.permission):
        raise PermissionDenied
    return render(request, "workshop/section.html", {"actif": cle, "section": section})
