"""Comptes FICTIFS de recette : un par rôle WORKSHOP et un client BEAUTY vérifié.

Refusé hors des environnements local, test et recette (jamais en production). Les mots de passe sont générés
aléatoirement à chaque exécution (rotation) et écrits UNIQUEMENT sur la sortie standard, que le script de release
redirige vers un fichier lisible par root seul sur la VM (/var/lib/nevarys/comptes-recette.txt). Rien n'est journalisé.
"""

import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE, synchroniser_roles
from customers import services as clients
from customers.models import Client

COMPTES = [
    ("recette.direction@nevarys.test", "Direction", "Recette", DIRECTION),
    ("recette.catalogue@nevarys.test", "Catalogue", "Recette", CATALOGUE),
    ("recette.logistique@nevarys.test", "Logistique", "Recette", LOGISTIQUE),
]
CLIENT = "recette.client@nevarys.test"


def _mot_de_passe():
    return f"Rec-{secrets.token_urlsafe(12)}-9"


class Command(BaseCommand):
    help = "Crée ou réinitialise les comptes fictifs de recette (refusé en production)."

    def handle(self, *args, **options):
        if settings.NEVARYS_ENV not in ("local", "test", "recette"):
            raise CommandError("Comptes de recette refusés dans cet environnement.")
        synchroniser_roles()
        User = get_user_model()
        lignes = ["# NÉVARYS — comptes FICTIFS de recette (mots de passe temporaires, renouvelés à chaque release)", ""]
        with transaction.atomic():
            for email, prenom, nom, role in COMPTES:
                mdp = _mot_de_passe()
                user, _ = User.objects.get_or_create(
                    email=email, defaults={"first_name": prenom, "last_name": nom, "is_staff": True}
                )
                user.is_staff, user.is_active = True, True
                user.set_password(mdp)
                user.save()
                user.groups.set([Group.objects.get(name=role)])
                lignes.append(f"WORKSHOP {role:<28} {email:<36} {mdp}")
            mdp = _mot_de_passe()
            client = Client.objects.filter(email=CLIENT).first() or Client(email=CLIENT, prenom="Client", nom="Recette")
            client.definir_mot_de_passe(mdp)
            client.supprime_le = None
            client.save()
            clients.confirmer_email(client)
            client.jetons.all().delete()
            lignes.append(f"BEAUTY / application  client vérifié            {CLIENT:<36} {mdp}")
        self.stdout.write("\n".join(lignes))
