from django import forms
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from django.contrib.auth.models import Group
from django.utils.translation import gettext_lazy as _

from operations.models import AuditEvent, journaliser

from . import mfa
from .models import User
from .roles import roles_de


class CreationCompteForm(UserCreationForm):
    """Création par la Direction : mot de passe initial à transmettre de vive
    voix, rôle obligatoire, enrôlement MFA à faire sous 24 h."""

    groups = forms.ModelMultipleChoiceField(
        queryset=Group.objects.all(),
        required=True,
        label=_("Rôles"),
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "groups")


class ModificationCompteForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = ModificationCompteForm
    add_form = CreationCompteForm
    ordering = ("last_name", "first_name")
    list_display = ("email", "get_full_name", "is_active", "roles", "mfa_actif", "last_login")
    list_filter = ("is_active", "groups")
    search_fields = ("email", "first_name", "last_name")
    readonly_fields = ("last_login", "date_joined", "mfa_enrolement_jusqu_a")
    filter_horizontal = ("groups",)
    actions = ["reinitialiser_mfa"]
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (_("Identité"), {"fields": ("first_name", "last_name")}),
        (_("Accès"), {"fields": ("is_active", "groups")}),
        (_("MFA et historique"), {"fields": ("mfa_enrolement_jusqu_a", "last_login", "date_joined")}),
    )
    fieldsets_superutilisateur = fieldsets[:2] + (
        (_("Accès"), {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        fieldsets[3],
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "first_name",
                    "last_name",
                    "password1",
                    "password2",
                    "groups",
                ),
            },
        ),
    )

    def get_fieldsets(self, request, obj=None):
        if obj is not None and request.user.is_superuser:
            return self.fieldsets_superutilisateur
        return super().get_fieldsets(request, obj)

    @admin.display(description=_("Rôles"))
    def roles(self, obj):
        return ", ".join(sorted(roles_de(obj))) or "—"

    @admin.display(description=_("MFA"), boolean=True)
    def mfa_actif(self, obj):
        return mfa.a_mfa_actif(obj)

    def save_model(self, request, obj, form, change):
        nouveau = obj.pk is None
        if nouveau:
            obj.is_staff = True
        self._roles_avant = set() if nouveau else roles_de(obj)
        super().save_model(request, obj, form, change)
        if nouveau:
            mfa.ouvrir_fenetre_enrolement(obj)
            journaliser(AuditEvent.Action.COMPTE_CREE, acteur=request.user, cible=obj)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        apres = roles_de(form.instance)
        if apres != getattr(self, "_roles_avant", apres):
            journaliser(
                AuditEvent.Action.ROLES_MODIFIES,
                acteur=request.user,
                cible=form.instance,
                avant=sorted(self._roles_avant),
                apres=sorted(apres),
            )

    @admin.action(description=_("Réinitialiser le MFA (nouvel enrôlement sous 24 h)"), permissions=["gerer_equipe"])
    def reinitialiser_mfa(self, request, queryset):
        for user in queryset:
            if user.pk == request.user.pk:
                self.message_user(
                    request,
                    _(
                        "Votre propre MFA se réinitialise par une autre personne "
                        "de la Direction ou en ligne de commande."
                    ),
                    messages.ERROR,
                )
                continue
            mfa.reinitialiser_mfa(user, acteur=request.user, motif="administration")
            self.message_user(request, _("MFA réinitialisé pour %(u)s.") % {"u": user.email}, messages.SUCCESS)

    def has_gerer_equipe_permission(self, request):
        return request.user.has_perm("accounts.gerer_equipe")

    def has_delete_permission(self, request, obj=None):
        return False  # désactiver le compte plutôt que le supprimer (traçabilité)
