from django.core.management.base import BaseCommand

from accounts.roles import ROLES, synchroniser_roles


class Command(BaseCommand):
    help = "Aligne les groupes Direction, Catalogue et Communication, Logistique sur accounts/roles.py."

    def handle(self, *args, **options):
        synchroniser_roles()
        self.stdout.write(self.style.SUCCESS(f"{len(ROLES)} rôles synchronisés."))
