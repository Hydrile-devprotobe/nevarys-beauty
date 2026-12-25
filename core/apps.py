from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = "core"
    verbose_name = "Socle"

    def ready(self):
        from django.db.models.signals import pre_save

        from . import checks  # noqa: F401
        from .journal import correler_audit

        pre_save.connect(correler_audit, sender="operations.AuditEvent", dispatch_uid="nevarys-correlation-audit")
