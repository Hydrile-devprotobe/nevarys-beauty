from django.contrib.admin.apps import AdminConfig


class NevarysAdminConfig(AdminConfig):
    """Administration Django protégée par MFA et réservée à la Direction."""

    default_site = "accounts.admin_site.NevarysAdminSite"
