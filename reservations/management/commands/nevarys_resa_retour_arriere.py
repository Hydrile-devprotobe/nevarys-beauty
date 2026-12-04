"""Retour arrière du parcours de réservation : désactivation + restitution du stock détenu.

Sans --appliquer, affiche seulement l'état (demandes actives, détentions, écarts d'invariants).
À exécuter AVANT tout `migrate demandes_resa zero` (voir docs/lot02/B_MIGRATIONS.md).
"""

from django.core.management.base import BaseCommand, CommandError

from reservations import services


class Command(BaseCommand):
    help = "Désactive le parcours de réservation et rend tout le stock détenu (retour arrière)."

    def add_arguments(self, parser):
        parser.add_argument("--appliquer", action="store_true", help="Exécute réellement le retour arrière.")

    def handle(self, *args, **options):
        etat = services.retour_arriere() if options["appliquer"] else services.etat_retour_arriere()
        for cle in ("mode_actif", "demandes_actives", "detentions_actives", "terminees"):
            if cle in etat:
                self.stdout.write(f"{cle}={etat[cle]}")
        self.stdout.write(f"ecarts={len(etat['ecarts'])}")
        if etat["ecarts"]:
            raise CommandError(f"écarts d'invariants de stock : {etat['ecarts'][:5]}")
        if etat["demandes_actives"] or etat["detentions_actives"]:
            if options["appliquer"]:
                raise CommandError("des détentions restent actives : ne pas supprimer les tables.")
            raise CommandError("détentions actives : exécuter --appliquer avant `migrate demandes_resa zero`.")
