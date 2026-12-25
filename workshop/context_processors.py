from accounts.roles import roles_de
from entreprise.services import preference_de

from .niveaux import niveau_de
from .sections import sections_autorisees


def navigation(request):
    """Navigation WORKSHOP filtrée par permissions (surface WORKSHOP uniquement)."""
    user = getattr(request, "user", None)
    if getattr(request, "surface", None) != "workshop" or not getattr(user, "is_authenticated", False):
        return {}
    affichage = preference_de(user)
    affichage.niveau = niveau_de(request, affichage)
    return {
        "sections": sections_autorisees(user),
        "roles": sorted(roles_de(user)),
        "peut_gerer_equipe": user.has_perm("accounts.gerer_equipe"),
        "affichage": affichage,
    }
