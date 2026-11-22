"""Premier compte Direction, créé à la main sur le serveur.

Aucun mot de passe n'est commité ni passé en argument : saisie masquée, ou
lecture sur l'entrée standard avec --mot-de-passe-stdin (automatisation).
"""

import getpass
import sys

from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts import mfa
from accounts.roles import DIRECTION, synchroniser_roles
from operations.models import AuditEvent, journaliser


class Command(BaseCommand):
    help = "Crée le premier compte Direction (refusé si un compte Direction actif existe)."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--prenom", required=True)
        parser.add_argument("--nom", required=True)
        parser.add_argument(
            "--mot-de-passe-stdin", action="store_true", help="Lit le mot de passe sur l'entrée standard (une ligne)."
        )

    def handle(self, *args, **options):
        User = get_user_model()
        synchroniser_roles()
        if User.objects.filter(groups__name=DIRECTION, is_active=True).exists():
            raise CommandError("Un compte Direction actif existe déjà : créez les suivants depuis WORKSHOP.")
        email = User.objects.normalize_email(options["email"]).lower()
        if User.objects.filter(email__iexact=email).exists():
            raise CommandError("Un compte utilise déjà cet e-mail.")

        if options["mot_de_passe_stdin"]:
            mot_de_passe = sys.stdin.readline().rstrip("\n")
        else:
            mot_de_passe = getpass.getpass("Mot de passe : ")
            if mot_de_passe != getpass.getpass("Confirmation : "):
                raise CommandError("Les deux saisies diffèrent.")
        candidat = User(email=email, first_name=options["prenom"], last_name=options["nom"])
        try:
            password_validation.validate_password(mot_de_passe, candidat)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc

        with transaction.atomic():
            user = User.objects.create_user(
                email=email,
                password=mot_de_passe,
                first_name=options["prenom"],
                last_name=options["nom"],
                is_staff=True,
            )
            user.groups.add(Group.objects.get(name=DIRECTION))
            mfa.ouvrir_fenetre_enrolement(user)
            journaliser(AuditEvent.Action.COMPTE_CREE, cible=user, acteur_libelle="ligne de commande (bootstrap)")
        self.stdout.write(
            self.style.SUCCESS(
                f"Compte Direction créé : {email}. Connectez-vous sur WORKSHOP et enrôlez votre "
                f"application TOTP avant le {user.mfa_enrolement_jusqu_a:%d/%m/%Y %H:%M} UTC."
            )
        )
