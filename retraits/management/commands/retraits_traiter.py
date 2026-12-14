"""Reprise des retraits simulés : émissions sans réponse (→ incertain, jamais ré-émises) puis interrogation des
retraits en attente ou incertains. Idempotent, borné, sans effet tant que les retraits sont désactivés."""

from django.core.management.base import BaseCommand

from retraits import services
from retraits.models import ParametresRetrait


class Command(BaseCommand):
    help = __doc__

    def handle(self, *args, **options):
        # LOT 07 : les demandes sensibles sans décision se périment, même lorsque les retraits sont désactivés.
        from commissions.services import expirer_activations

        expirees = expirer_activations() + services.expirer_propositions()
        if expirees:
            self.stdout.write(f"{expirees} demande(s) sensible(s) expirée(s).")
        if not ParametresRetrait.courants().actif:
            self.stdout.write("Retraits désactivés : rien à faire.")
            return
        orphelines = services.reprendre_orphelines()
        interroges = services.interroger_en_cours()
        self.stdout.write(
            f"{orphelines} émission(s) orpheline(s) marquée(s) incertaine(s) ; {interroges} retrait(s) interrogé(s)."
        )
