"""Diagnostic du SMTP transactionnel (D13). Sans option : contrôles de configuration, aucun réseau, aucun envoi.

Pour valider un fournisseur APRÈS autorisation du propriétaire :
    manage.py nevarys_smtp_diagnostic --envoyer-a adresse@exemple.cm --oui-envoi-reel
Le mot de passe et l'identifiant ne sont jamais affichés. Refuse d'envoyer si le mode n'est pas SMTP.
"""

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from entreprise import diagnostic


class Command(BaseCommand):
    help = "Contrôle la configuration e-mail ; envoi d'essai uniquement avec --oui-envoi-reel."

    def add_arguments(self, parser):
        parser.add_argument("--envoyer-a", help="Adresse destinataire de l'e-mail d'essai.")
        parser.add_argument(
            "--oui-envoi-reel", action="store_true", help="Confirme l'envoi réel d'un seul e-mail d'essai."
        )

    def handle(self, *args, **options):
        statut = diagnostic.statut_email()
        self.stdout.write(f"mode : {statut['libelle']}")
        self.stdout.write(f"expéditeur : {statut['expediteur']}")
        for c in statut["controles"]:
            self.stdout.write(f"  [{'OK' if c['ok'] else '--'}] {c['libelle']}")
        self.stdout.write("prêt pour l'activation : " + ("oui" if statut["pret"] else "non"))
        if not options["envoyer_a"]:
            self.stdout.write("aucun envoi (diagnostic seul)")
            return
        if not options["oui_envoi_reel"]:
            raise CommandError("Envoi refusé : ajoutez --oui-envoi-reel pour confirmer un envoi réel.")
        if not statut["reel"]:
            raise CommandError("Envoi refusé : le mode d'envoi n'est pas SMTP (console ou test).")
        if not statut["pret"]:
            raise CommandError("Envoi refusé : les contrôles de préparation ne sont pas tous conformes.")
        send_mail(
            "NÉVARYS — e-mail d'essai",
            f"Message d'essai du {timezone.now():%d/%m/%Y %H:%M} (UTC). Aucune action requise.",
            settings.DEFAULT_FROM_EMAIL,
            [options["envoyer_a"]],
            fail_silently=False,
        )
        self.stdout.write("e-mail d'essai envoyé")
