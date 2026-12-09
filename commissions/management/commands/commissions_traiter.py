"""Traitement idempotent des événements de commission (SIMULATION). Sans effet si le programme est désactivé
ou si aucune règle n'est approuvée ; rejouable à volonté (reprise après panne)."""

from django.core.management.base import BaseCommand

from commissions import services


class Command(BaseCommand):
    help = "Applique au sous-ledger simulé l'état attendu des ventes attribuées (idempotent)."

    def handle(self, *args, **options):
        resultat = services.traiter_tout()
        self.stdout.write(
            f"ventes traitées : {resultat['traitees']} · erreurs isolées : {resultat['erreurs']} · "
            f"incohérences : {resultat['incoherences']}"
        )
        if resultat["erreurs"] or resultat["incoherences"]:
            raise SystemExit(2)
