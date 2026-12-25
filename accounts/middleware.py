"""Garde d'accès WORKSHOP : toute vue staff exige authentification,
second facteur vérifié et rôle. Aucune exception, administration comprise."""

from functools import cache

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.functional import SimpleLazyObject

from .passkeys import etape_requise
from .roles import a_acces_workshop

URLCONF = "nevarys.urls_workshop"
VUES_LIBRES = (
    "comptes:connexion",
    "comptes:verification",
    "comptes:enrolement",
    "comptes:deconnexion",
    "healthz",
    "readyz",
)


@cache
def chemins_libres():
    return frozenset(reverse(nom, urlconf=URLCONF) for nom in VUES_LIBRES)


@cache
def prefixe_invitation():
    """Acceptation d'invitation (LOT 03) : accessible sans session, le jeton à usage unique fait foi."""
    return reverse("comptes:invitation", args=["x"], urlconf=URLCONF)[:-2]


class StaffAccessMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(request, "surface", None) != "workshop":
            return self.get_response(request)
        chemin = request.path_info
        if chemin in chemins_libres() or chemin.startswith((settings.STATIC_URL, prefixe_invitation())):
            return self.get_response(request)

        user = request.user
        connexion = reverse("comptes:connexion", urlconf=URLCONF)
        if not user.is_authenticated:
            return redirect_to_login(request.get_full_path(), connexion)
        if not (user.is_active and user.is_staff):
            logout(request)
            return redirect_to_login(request.get_full_path(), connexion)
        if not user.is_verified():
            if request.method == "GET":
                request.session["nevarys_suivant"] = request.get_full_path()
            return redirect(reverse("comptes:verification", urlconf=URLCONF))
        if not a_acces_workshop(user):
            return render(request, "workshop/sans_role.html", status=403)
        etape = etape_requise(user)  # E02-B : passkey obligatoire pour la Direction et la Finance
        if etape is not None and chemin != reverse(etape, urlconf=URLCONF):
            if request.method == "GET" and chemin != reverse("comptes:passkeys", urlconf=URLCONF):
                request.session["nevarys_suivant"] = request.get_full_path()
            return redirect(reverse(etape, urlconf=URLCONF))
        return self.get_response(request)


class MfaFacultatifMiddleware:
    """Recette seulement (NEVARYS_MFA_OBLIGATOIRE=0, refusé en production) :
    le mot de passe suffit, un compte connecté est tenu pour vérifié.
    Placé juste après OTPMiddleware ; aucun effet si le MFA est obligatoire."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not settings.NEVARYS_MFA_OBLIGATOIRE and getattr(request, "user", None) is not None:
            utilisateur = request.user

            def verifie():
                if utilisateur.is_authenticated:
                    utilisateur.is_verified = lambda: True
                return utilisateur

            request.user = SimpleLazyObject(verifie)
        return self.get_response(request)
