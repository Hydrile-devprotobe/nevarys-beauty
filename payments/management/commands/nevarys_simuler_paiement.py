"""Recette : change l'état d'un paiement chez le prestataire simulé.

Exemples :
  manage.py nevarys_simuler_paiement NV-ABC123-P1 complete
  manage.py nevarys_simuler_paiement NV-ABC123-P1 complete --montant 15999   # montant incohérent
  manage.py nevarys_simuler_paiement NV-ABC123-P1 complete --sans-notification
  manage.py nevarys_simuler_paiement NV-ABC123-P1 complete --rejouer 3
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from payments.fournisseurs import simule
from payments.models import PaiementSimule
from payments.services import traiter_notification


class Command(BaseCommand):
    help = "Simule une réponse du prestataire (interdit en production)."

    def add_arguments(self, parser):
        parser.add_argument("reference_marchande")
        parser.add_argument("statut", choices=["pending", "processing", "complete", "failed", "canceled", "expired"])
        parser.add_argument("--montant", type=int, help="Montant rapporté par le prestataire.")
        parser.add_argument("--sans-notification", action="store_true")
        parser.add_argument("--rejouer", type=int, default=1, help="Nombre d'envois de la même notification.")

    def handle(self, *args, **options):
        if settings.NEVARYS_ENV == "production":
            raise CommandError("Simulation interdite en production.")
        paiement = PaiementSimule.objects.filter(reference_marchande=options["reference_marchande"]).first()
        if paiement is None:
            raise CommandError("Paiement simulé introuvable.")
        paiement.statut = options["statut"]
        if options["montant"] is not None:
            paiement.montant_rapporte = options["montant"]
        paiement.save()
        if options["sans_notification"]:
            self.stdout.write("État changé chez le prestataire, aucune notification envoyée.")
            return
        corps, signature = simule.notification(paiement, f"payment.{options['statut']}")
        for _ in range(max(1, options["rejouer"])):
            code, resultat = traiter_notification("simule", corps, {"X-Notch-Signature": signature})
            self.stdout.write(f"Notification : HTTP {code}, {resultat}")
