from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class OrdersConfig(AppConfig):
    name = "orders"
    verbose_name = _("Commandes")

    def ready(self):
        from operations import outbox

        from .messages import contexte_message

        outbox.inscrire_contexte(None, contexte_message)
