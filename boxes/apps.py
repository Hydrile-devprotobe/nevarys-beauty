from django.apps import AppConfig


class BoxesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "boxes"
    verbose_name = "Box et abonnements"

    def ready(self):
        from operations import outbox

        from .messages import contexte_message

        outbox.inscrire_contexte("abonnement", contexte_message)
