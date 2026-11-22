"""Récupération contrôlée du MFA d'un compte (perte du téléphone et des codes)."""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from accounts import mfa


class Command(BaseCommand):
    help = "Supprime les appareils MFA, ferme les sessions et ouvre une fenêtre d'enrôlement de 24 h."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--motif", required=True, help="Motif tracé dans le journal d'audit.")
        parser.add_argument("--operateur", required=True, help="Personne qui exécute la commande.")

    def handle(self, *args, **options):
        User = get_user_model()
        try:
            user = User.objects.get(email__iexact=options["email"])
        except User.DoesNotExist as exc:
            raise CommandError("Compte introuvable.") from exc
        mfa.reinitialiser_mfa(
            user, acteur_libelle=f"ligne de commande ({options['operateur']})", motif=options["motif"]
        )
        self.stdout.write(
            self.style.SUCCESS(f"MFA réinitialisé pour {user.email}. Nouvel enrôlement possible pendant 24 h.")
        )
