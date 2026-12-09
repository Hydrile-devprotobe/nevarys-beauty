"""R-61 : pose (--appliquer) ou vérifie (--verifier) le rôle SQL applicatif de moindre privilège.

À exécuter avec l'identité PROPRIÉTAIRE (alias « proprietaire » si DATABASE_URL_PROPRIETAIRE est défini, sinon «
default »).
Aucun mot de passe en argument de commande : variable NEVARYS_ROLE_APP_MOT_DE_PASSE (à la création) ;
vérification : DATABASE_URL_APPLICATIF (identité applicative réelle)."""

import os

import psycopg
from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from psycopg.conninfo import make_conninfo

from commissions import roles_sql


def _dsn(alias):
    s = connections[alias].settings_dict
    return make_conninfo(host=s["HOST"], port=s["PORT"], dbname=s["NAME"], user=s["USER"], password=s["PASSWORD"])


class Command(BaseCommand):
    help = __doc__

    def add_arguments(self, parser):
        parser.add_argument("--role", default="nevarys_app")
        parser.add_argument("--appliquer", action="store_true")
        parser.add_argument("--verifier", action="store_true")

    def handle(self, *args, **options):
        alias = "proprietaire" if "proprietaire" in connections else "default"
        if options["appliquer"]:
            with psycopg.connect(_dsn(alias)) as c:
                roles_sql.appliquer(c, options["role"], os.environ.get("NEVARYS_ROLE_APP_MOT_DE_PASSE"))
            self.stdout.write(f"Rôle {options['role']} : privilèges posés (moindre privilège).")
        if options["verifier"]:
            dsn = os.environ.get("DATABASE_URL_APPLICATIF")
            if not dsn:
                raise CommandError("DATABASE_URL_APPLICATIF (identité applicative réelle) requis pour la vérification.")
            proprietaire = connections[alias].settings_dict["USER"]
            ecarts = roles_sql.verifier(dsn, options["role"], proprietaire)
            for e in ecarts:
                self.stderr.write(f"ÉCART : {e}")
            if ecarts:
                raise CommandError(f"{len(ecarts)} écart(s) de privilèges.")
            self.stdout.write(
                "Identité applicative conforme : aucun DDL, aucune modification du journal, aucune élévation."
            )
