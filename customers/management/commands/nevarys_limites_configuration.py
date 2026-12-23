"""Exploitation de la configuration de limitation (E02-A A02 V03, V03-01 et V03-02).

  --etat        : affiche l'époque active et configurée, le nombre d'empreintes et le budget. Aucun secret,
                  aucune empreinte, aucune adresse n'est affichée.
  --preparer    : enregistre la configuration NOUVELLE pour l'époque suivante. Exige NEVARYS_CLE_LIMITES (nouvelle),
                  NEVARYS_CLE_LIMITES_PRECEDENTE (ancienne, concordante avec l'état enregistré) et
                  NEVARYS_EPOQUE_LIMITES = époque active + 1. Pendant la préparation, les processus sont refusés (503).
  --activer     : active l'époque configurée et retire les empreintes anciennes. Exige une préparation préalable.

Procédure (arrêt contrôlé) : arrêter les processus, --preparer avec la configuration nouvelle, --activer avec la même,
redémarrer les processus avec la configuration nouvelle, conserver NEVARYS_CLE_LIMITES_PRECEDENTE pendant au moins
une fenêtre maximale (1 h). Toute erreur est affichée sans valeur de clé.
"""

from django.core.management.base import BaseCommand, CommandError

from customers import services
from customers.services import ConfigurationIncompatible


class Command(BaseCommand):
    help = "Affiche ou fait évoluer l'époque de configuration de la limitation (sans jamais afficher de secret)."

    def add_arguments(self, parser):
        groupe = parser.add_mutually_exclusive_group(required=True)
        groupe.add_argument("--etat", action="store_true", help="Affiche l'état (sans secret).")
        groupe.add_argument("--preparer", action="store_true", help="Prépare la rotation (époque suivante).")
        groupe.add_argument("--activer", action="store_true", help="Active l'époque préparée.")

    def handle(self, *args, **options):
        try:
            if options["preparer"]:
                etat = services.preparer_epoque()
                self.stdout.write("Préparation enregistrée. Les processus sont refusés jusqu'à --activer.")
            elif options["activer"]:
                etat = services.activer_epoque()
                self.stdout.write("Époque activée. Redémarrez les processus avec la configuration nouvelle.")
            else:
                etat = services.etat_configuration()
        except ConfigurationIncompatible as exc:
            raise CommandError(f"Configuration refusée : {exc}") from exc
        for cle, valeur in etat.items():
            self.stdout.write(f"{cle} : {valeur}")
