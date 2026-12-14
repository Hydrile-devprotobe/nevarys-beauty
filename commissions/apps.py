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

        from django.core.checks import Error, Tags, register

        @register(Tags.security, deploy=True)
        def identite_sql_de_moindre_privilege(app_configs, databases=None, **kwargs):
            """LOT 07 : en production, l'application NE se connecte PAS avec l'identité propriétaire des tables : le
            démarrage refuse un compte capable de modifier ou de purger le journal (R-61, préparation LOT 08)."""
            if getattr(settings, "NEVARYS_ENV", "") != "production" or "default" not in (databases or ()):
                return []  # contrôle de base de données : `check --deploy --database default`
            from django.db import connection

            from .roles_sql import ecarts_identite_courante

            with connection.cursor() as curseur:
                ecarts = ecarts_identite_courante(curseur)
            return (
                [
                    Error(
                        "Identité SQL applicative trop puissante : " + " ; ".join(ecarts[:4]),
                        hint="Poser le rôle de moindre privilège (manage.py roles_sql --appliquer) et s'y connecter.",
                        id="nevarys.E061",
                    )
                ]
                if ecarts
                else []
            )
