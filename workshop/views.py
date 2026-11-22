from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from accounts import mfa
from accounts.roles import roles_de

from .sections import PAR_CLE, sections_autorisees


def _contexte(request, **extra):
    return {
        "sections": sections_autorisees(request.user),
        "roles": sorted(roles_de(request.user)),
        "peut_gerer_equipe": request.user.has_perm("accounts.gerer_equipe"),
        **extra,
    }


@require_GET
def tableau(request):
    return render(
        request,
        "workshop/tableau.html",
        _contexte(request, actif="tableau", codes_restants=mfa.codes_restants(request.user)),
    )


@require_GET
def section(request, cle):
    """Module à venir : la permission serveur est déjà appliquée (403)."""
    section = PAR_CLE.get(cle)
    if section is None:
        raise Http404
    if not request.user.has_perm(section.permission):
        raise PermissionDenied
    return render(request, "workshop/section.html", _contexte(request, actif=cle, section=section))
