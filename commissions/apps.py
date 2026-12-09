from django.apps import AppConfig


class CommissionsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "commissions"
    verbose_name = "Commissions d'affiliation (sous-ledger simulé)"

    def ready(self):
        from django.conf import settings

        if getattr(settings, "NEVARYS_ENV", "") == "test":
            # Tests seulement : le vidage des tables entre deux tests transactionnels (TRUNCATE) est refusé par les
            # protections append-only du ledger ; on l'autorise pour la SESSION de test uniquement. Jamais ailleurs.
            from django.db.backends.signals import connection_created

            from .protections import autoriser_vidage_de_test

            connection_created.connect(autoriser_vidage_de_test, dispatch_uid="commissions_vidage_test")
