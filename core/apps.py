from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = "core"
    verbose_name = "Socle"

    def ready(self):
        from axes.signals import user_locked_out
        from django.db.models.signals import pre_save

        from . import checks  # noqa: F401
        from .journal import compte_verrouille, correler_audit

        user_locked_out.connect(compte_verrouille, dispatch_uid="nevarys-compte-verrouille")

        pre_save.connect(correler_audit, sender="operations.AuditEvent", dispatch_uid="nevarys-correlation-audit")
