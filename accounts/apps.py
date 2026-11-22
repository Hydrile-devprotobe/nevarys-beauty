from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.utils.translation import gettext_lazy as _


def _synchroniser(sender, **kwargs):
    from .roles import synchroniser_roles

    synchroniser_roles(using=kwargs.get("using", "default"))


class AccountsConfig(AppConfig):
    name = "accounts"
    verbose_name = _("Comptes et rôles")

    def ready(self):
        # Après chaque migrate : groupes et permissions alignés sur roles.py.
        post_migrate.connect(_synchroniser, dispatch_uid="nevarys.synchroniser_roles")
