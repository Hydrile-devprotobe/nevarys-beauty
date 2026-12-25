"""Contrôle en lecture seule des invariants financiers. Code de sortie 1 si un écart existe."""

from django.core.management.base import BaseCommand

from core.journal import evenement
from storefront import invariants


class Command(BaseCommand):
    help = "Contrôle stock, paiements, remboursements, cartes cadeaux et ledger (lecture seule)."

    def handle(self, *args, **options):
        ecarts = invariants.controler()
        for e in ecarts:
            self.stdout.write(f"{e.code} {e.reference} — {e.detail}")
        self.stdout.write(f"écarts : {len(ecarts)}")
        if ecarts:
            evenement("finance.invariants", "critique", nombre=len(ecarts), codes=sorted({e.code for e in ecarts}))
            raise SystemExit(1)
