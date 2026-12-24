"""Niveaux de présentation des tableaux WORKSHOP : quotidien, pro, expert (E02-I).

Une présentation, jamais un droit : aucune vue ni aucune permission ne lit ce niveau. « Pro » et « Expert » sont les
deux densités déjà enregistrées (confortable, compacte). « Quotidien » n'a pas de valeur en base, car l'y ajouter
demanderait une migration soumise à l'accord du propriétaire : il est tenu dans un témoin signé, propre au compte et
au navigateur."""

from django.conf import settings
from django.core import signing
from django.utils.translation import gettext_lazy as _l

from entreprise.models import Densite

QUOTIDIEN, PRO, EXPERT = "quotidien", "pro", "expert"
CHOIX = (
    (QUOTIDIEN, _l("Quotidien : lignes aérées, pour consulter")),
    (Densite.CONFORTABLE, _l("Pro : lignes courantes, pour travailler")),
    (Densite.COMPACTE, _l("Expert : lignes serrées, pour comparer")),
)
TEMOIN = "nw_niveau"
DUREE = 180 * 24 * 3600


def _sel(user):
    return f"nw-niveau-{user.pk}"


def niveau_de(request, preference):
    if preference.densite == Densite.COMPACTE:
        return EXPERT
    try:
        valeur = request.get_signed_cookie(TEMOIN, salt=_sel(request.user), max_age=DUREE)
    except (KeyError, signing.BadSignature):
        return PRO
    return QUOTIDIEN if valeur == QUOTIDIEN else PRO


def retenir(reponse, user, choix):
    """Écrit ou retire le témoin selon le choix enregistré."""
    if choix != QUOTIDIEN:
        reponse.delete_cookie(TEMOIN, samesite="Lax")
        return reponse
    reponse.set_signed_cookie(
        TEMOIN,
        QUOTIDIEN,
        salt=_sel(user),
        max_age=DUREE,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite="Lax",
    )
    return reponse
