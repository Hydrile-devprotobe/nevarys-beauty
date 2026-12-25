from django.core.management.base import BaseCommand

from orders import services
from orders.models import Commande


class Command(BaseCommand):
    help = (
        "Après une rotation de DJANGO_SECRET_KEY : recalcule l'empreinte du jeton de suivi de chaque commande. "
        "Les nouveaux e-mails fonctionnent ; les anciens liens restent refusés."
    )

    def handle(self, *args, **options):
        nombre = 0
        for commande in Commande.objects.exclude(jeton_empreinte="").only("id", "jeton_sel").iterator():
            empreinte = services.empreinte_jeton(services.jeton_de(commande))
            nombre += (
                Commande.objects.filter(pk=commande.pk)
                .exclude(jeton_empreinte=empreinte)
                .update(jeton_empreinte=empreinte)
            )
        self.stdout.write(f"jetons de suivi réémis : {nombre}")
