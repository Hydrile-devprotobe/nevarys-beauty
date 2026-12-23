"""Récupération contrôlée du MFA d'un compte (perte du téléphone et des codes)."""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from accounts import mfa, passkeys


class Command(BaseCommand):
    help = "Supprime les appareils MFA, ferme les sessions et ouvre une fenêtre d'enrôlement de 24 h."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--motif", required=True, help="Motif tracé dans le journal d'audit.")
        parser.add_argument("--operateur", required=True, help="Personne qui exécute la commande.")
        parser.add_argument(
            "--second-operateur", default="", help="Seconde personne présente (exigée pour la Direction et la Finance)."
        )

    def handle(self, *args, **options):
        User = get_user_model()
        try:
            user = User.objects.get(email__iexact=options["email"])
        except User.DoesNotExist as exc:
            raise CommandError("Compte introuvable.") from exc
        operateurs = [" ".join(options[c].split()) for c in ("operateur", "second_operateur")]
        if passkeys.recuperation_a_deux(user) and (
            not all(operateurs) or operateurs[0].casefold() == operateurs[1].casefold()
        ):
            raise CommandError(
                "Compte Direction, Finance ou à passkey : deux personnes distinctes (--second-operateur)."
            )
        libelle = f"ligne de commande ({' et '.join(o for o in operateurs if o)})"
        mfa.reinitialiser_mfa(user, acteur_libelle=libelle[:150], motif=options["motif"])
        self.stdout.write(
            self.style.SUCCESS(f"MFA réinitialisé pour {user.email}. Nouvel enrôlement possible pendant 24 h.")
        )
