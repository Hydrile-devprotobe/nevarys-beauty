"""Processus léger de tâches : rapprochement des paiements et file de messages.

Une instance suffit sur la VM (service « taches » de Compose). Les verrous
de ligne (SELECT … FOR UPDATE, SKIP LOCKED) rendent une seconde instance
sans danger.
"""

import logging
import os
import signal
import time
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from analytics.services import cycle as cycle_rapports
from boxes.services import cycle as boxes_cycle
from giftcards.services import expirer as expirer_cartes
from loyalty.services import expirer as expirer_points
from operations.outbox import traiter_file
from payments.services import reconcilier
from reservations.services import cycle as cycle_reservations
from supervision.services import enregistrer_passage

journal = logging.getLogger("nevarys.taches")
# Battement lu par le healthcheck Compose : fichier touché à chaque passage.
BATTEMENT = Path(os.environ.get("NEVARYS_TACHES_BATTEMENT", "/tmp/nevarys-taches.battement"))  # noqa: S108


class Command(BaseCommand):
    help = "Rapproche les paiements non terminés et envoie les messages en file."

    def add_arguments(self, parser):
        parser.add_argument("--une-fois", action="store_true", help="Un seul passage puis sortie.")
        parser.add_argument("--intervalle", type=int, default=30, help="Secondes entre deux passages.")

    def handle(self, *args, **options):
        self.arret = False
        signal.signal(signal.SIGTERM, lambda *_: setattr(self, "arret", True))
        while True:
            close_old_connections()
            debut = time.monotonic()
            bilan, erreur = {}, ""
            try:
                # Expiration des demandes de réservation d'abord et isolée : une panne du prestataire de paiement
                # ne doit jamais retarder la restitution du stock détenu (R-37).
                bilan = cycle_reservations()
            except Exception as exc:  # noqa: BLE001 — journalisée ; le passage continue
                journal.exception("expiration des réservations en échec")
                erreur = type(exc).__name__
            try:
                bilan.update(reconcilier())
                bilan.update(expirer_points())
                bilan.update(expirer_cartes())
                bilan.update(cycle_rapports())  # points PRIVILÈGE échus
                bilan.update(boxes_cycle())  # abonnements : synchronisation, rappels, suspension des impayés
                envoyes = traiter_file()
                if any(bilan.values()) or envoyes:
                    journal.info("taches : %s, %s message(s) envoyé(s)", bilan, envoyes)
            except Exception as exc:  # noqa: BLE001 — le processus continue, l'erreur est journalisée
                journal.exception("passage de tâches en échec")
                erreur = type(exc).__name__
            if not erreur:  # battement seulement si TOUT le passage a réussi, expiration des réservations comprise
                try:
                    BATTEMENT.touch()
                except OSError:
                    journal.warning("battement impossible à écrire : %s", BATTEMENT)
            enregistrer_passage(not erreur, time.monotonic() - debut, bilan, erreur)
            if options["une_fois"] or self.arret:
                break
            for _ in range(options["intervalle"]):
                if self.arret:
                    break
                time.sleep(1)
