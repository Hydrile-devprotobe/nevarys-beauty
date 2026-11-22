"""Publie les visuels documentés déjà utilisés par un contenu en ligne.

À exécuter une fois après la mise à jour du lot 4 sur une base existante :
avant ce lot, les dérivés étaient servis depuis l'espace privé. Idempotent ;
un visuel non documenté est seulement signalé (il reste masqué sur BEAUTY).

  manage.py nevarys_medias_rattraper            # liste ce qui serait publié
  manage.py nevarys_medias_rattraper --executer # publie (action tracée)
"""

from django.core.management.base import BaseCommand

from media.models import Media, StatutMedia
from media.services import publier, usages_publics


class Command(BaseCommand):
    help = "Publie les visuels documentés utilisés par une fiche, une collection ou une campagne en ligne."

    def add_arguments(self, parser):
        parser.add_argument("--executer", action="store_true", help="Publier effectivement (sinon : simulation).")

    def handle(self, *args, **options):
        a_publier, a_documenter = [], []
        for media in Media.objects.filter(statut=StatutMedia.PRIVE):
            if not usages_publics(media):
                continue
            (a_publier if media.publiable else a_documenter).append(media)
        for media in a_publier:
            if options["executer"]:
                publier(media, None)
            self.stdout.write(f"{'Publié' if options['executer'] else 'À publier'} : {media.cle} {media.nom_origine}")
        for media in a_documenter:
            manques = ", ".join(media.manques_publication())
            self.stdout.write(f"À documenter (reste masqué) : {media.cle} {media.nom_origine} — {manques}")
        if not options["executer"] and a_publier:
            self.stdout.write("Simulation : relancer avec --executer pour publier.")
