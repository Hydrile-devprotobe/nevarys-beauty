"""R-59 : purge des compteurs de limites échus et des défis de vérification expirés depuis plus de 30 jours.
Ne touche ni aux affiliés, ni aux attributions, ni au journal d'audit."""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from affiliation.models import DefiAffilie, LimiteAffilie


class Command(BaseCommand):
    help = "Purge les compteurs de limites échus (> 2 jours) et les défis expirés depuis plus de 30 jours."

    def handle(self, *args, **options):
        maintenant = timezone.now()
        limites, _d = LimiteAffilie.objects.filter(debut__lt=maintenant - timedelta(days=2)).delete()
        defis, _d = DefiAffilie.objects.filter(expire_le__lt=maintenant - timedelta(days=30)).delete()
        self.stdout.write(f"compteurs purgés : {limites} · défis purgés : {defis}")
