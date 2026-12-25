from django.apps import AppConfig


class ReservationsConfig(AppConfig):
    """Demandes de réservation sans paiement (LOT 02).

    Label `demandes_resa` : évite toute collision avec `orders.Reservation`, qui reste la détention
    de stock d'une commande. Les deux notions ne sont jamais fusionnées.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "reservations"
    label = "demandes_resa"
    verbose_name = "Demandes de réservation"

    def ready(self):
        from operations import outbox

        from . import canal_alertes, messages

        outbox.inscrire_contexte("alerte", canal_alertes.contexte_message)
        outbox.inscrire_contexte("demande", messages.contexte_message)
