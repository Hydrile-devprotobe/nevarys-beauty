"""Purge technique des données de comptes clients (D01).

- Toujours : codes de vérification échus depuis plus d'un jour, compteurs de limitation inertes (plus anciens
  que deux fois la fenêtre maximale, par lots bornés).
- Seulement si NEVARYS_CLIENT_CONSERVATION_COMMANDES_JOURS > 0 (durée soumise à validation juridique, 0 par défaut) :
  anonymisation des coordonnées des commandes closes (payées et livrées, ou échouées/expirées)
  plus anciennes que cette durée.
- Seulement si NEVARYS_JOURNAUX_CONNEXION_JOURS > 0 (même réserve, 0 par défaut) : suppression des lignes de
  blocage de connexion (identifiant et adresse IP, R-149) plus anciennes que cette durée.
  Sans --appliquer, la commande affiche seulement ce qu'elle ferait.
"""

from datetime import timedelta

from axes.models import AccessAttempt, AccessFailureLog, AccessLog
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
        parser.add_argument("--appliquer", action="store_true", help="Écrit réellement anonymisation et suppressions.")

    def handle(self, *args, **options):
        maintenant = timezone.now()
        codes = CodeVerification.objects.filter(expire_le__lt=maintenant - timedelta(days=1)).delete()[0]
        limites = purger_limites(maintenant)  # lignes inertes seulement, par lots (COR-03)
        self.stdout.write(f"codes purgés : {codes} ; compteurs purgés : {limites}")
        self._journaux_de_connexion(maintenant, options["appliquer"])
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

    def _journaux_de_connexion(self, maintenant, appliquer):
        jours = settings.NEVARYS_JOURNAUX_CONNEXION_JOURS
        if jours <= 0:
            self.stdout.write("journaux de connexion : durée non définie, aucune ligne supprimée")
            return
        limite = maintenant - timedelta(days=jours)
        anciennes = [m.objects.filter(attempt_time__lt=limite) for m in (AccessAttempt, AccessFailureLog, AccessLog)]
        if not appliquer:
            self.stdout.write(f"journaux de connexion concernés : {sum(q.count() for q in anciennes)} (simulation)")
            return
        # Compte les seules lignes de ces tables (la suppression en cascade n'est pas comptée).
        nombre = sum(q.delete()[1].get(q.model._meta.label, 0) for q in anciennes)
        self.stdout.write(f"journaux de connexion supprimés : {nombre}")
