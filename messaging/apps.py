from django.apps import AppConfig


class MessagingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "messaging"
    verbose_name = "Messagerie et notifications"

    def ready(self):
        from operations import outbox

        from .services import notifier_depuis_outbox

        outbox.apres_mise_en_file(notifier_depuis_outbox)
