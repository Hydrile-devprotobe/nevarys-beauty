"""Purge technique des données de comptes clients (D01).

- Toujours : codes de vérification échus depuis plus d'un jour, compteurs de limitation inertes (plus anciens
  que deux fois la fenêtre maximale, par lots bornés).
- Seulement si NEVARYS_CLIENT_CONSERVATION_COMMANDES_JOURS > 0 (durée soumise à validation juridique, 0 par défaut) :
  anonymisation des coordonnées des commandes closes (payées et livrées, ou échouées/expirées)
  plus anciennes que cette durée.
  Sans --appliquer, la commande affiche seulement ce qu'elle ferait.
"""

from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from customers.models import CodeVerification
from customers.services import purger_limites
from orders.models import Commande

ANONYME = "Anonymisé"


class Command(BaseCommand):
    help = "Purge les codes et compteurs périmés ; anonymise les anciennes commandes si une durée est configurée."

    def add_arguments(self, parser):
        parser.add_argument("--appliquer", action="store_true", help="Écrit réellement l'anonymisation des commandes.")

    def handle(self, *args, **options):
        maintenant = timezone.now()
        codes = CodeVerification.objects.filter(expire_le__lt=maintenant - timedelta(days=1)).delete()[0]
        limites = purger_limites(maintenant)  # lignes inertes seulement, par lots (COR-03)
        self.stdout.write(f"codes purgés : {codes} ; compteurs purgés : {limites}")
        jours = settings.NEVARYS_CLIENT_CONSERVATION_COMMANDES_JOURS
        if jours <= 0:
            self.stdout.write("durée de conservation des commandes non définie : aucune commande modifiée")
            return
        limite = maintenant - timedelta(days=jours)
        concernees = (
            Commande.objects.filter(cree_le__lt=limite)
            .filter(Q(statut_paiement="paye", statut_logistique="livree") | Q(statut_paiement__in=["echoue", "expire"]))
            .exclude(nom=ANONYME)
        )
        self.stdout.write(f"commandes concernées par l'anonymisation : {concernees.count()}")
        if not options["appliquer"]:
            self.stdout.write("simulation : relancez avec --appliquer pour écrire")
            return
        nombre = concernees.update(
            nom=ANONYME, telephone="", email="anonyme@anonyme.invalide", quartier="", repere="", client=None
        )
        self.stdout.write(f"commandes anonymisées : {nombre}")
