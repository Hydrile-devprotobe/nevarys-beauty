from django.apps import AppConfig


class CustomersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "customers"
    verbose_name = "Comptes clients"

    def ready(self):
        from operations import outbox

        from .messages import contexte_message

        outbox.inscrire_contexte("client", contexte_message)
