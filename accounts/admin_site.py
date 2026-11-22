from functools import update_wrapper

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django_otp.admin import OTPAdminSite

from .roles import a_acces_workshop


class NevarysAdminSite(OTPAdminSite):
    """Administration : second facteur vérifié (OTPAdminSite), rôle WORKSHOP
    et permission « gérer l'équipe ». La connexion passe toujours par
    WORKSHOP, jamais par un formulaire d'administration."""

    site_header = _("NÉVARYS WORKSHOP — administration")
    site_title = _("Administration WORKSHOP")
    index_title = _("Équipe, rôles et journal")
    site_url = "/"

    def has_permission(self, request):
        user = request.user
        return super().has_permission(request) and a_acces_workshop(user) and user.has_perm("accounts.gerer_equipe")

    def login(self, request, extra_context=None):
        if request.user.is_authenticated:
            raise PermissionDenied
        return redirect_to_login(request.get_full_path(), reverse("comptes:connexion"))

    def admin_view(self, view, cacheable=False):
        """Compte connecté sans le droit : 403 direct, sans formulaire d'administration."""
        interne = super().admin_view(view, cacheable)

        def garde(request, *args, **kwargs):
            if request.user.is_authenticated and not self.has_permission(request):
                raise PermissionDenied
            return interne(request, *args, **kwargs)

        return update_wrapper(garde, interne)
