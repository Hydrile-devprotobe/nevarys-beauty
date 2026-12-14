"""Rapprochement du sous-ledger, en LECTURE SEULE par défaut. Code de sortie 1 si un constat critique existe.
--consigner écrit une trace ; --arret-sur suspend en plus les validations en cas de constat critique."""

from django.core.management.base import BaseCommand

from commissions import rapprochement


class Command(BaseCommand):
    help = "Contrôle l'intégrité du sous-ledger de commissions (lecture seule par défaut)."

    def add_arguments(self, parser):
        parser.add_argument("--par-lots", action="store_true", help="Grand volume : contrôle COMPLET, lot par lot.")
        parser.add_argument("--consigner", action="store_true", help="Écrire la trace du contrôle.")
        parser.add_argument("--arret-sur", action="store_true", help="Suspendre les validations si critique.")

    def handle(self, *args, **options):
        resultat = rapprochement.rapprocher_par_lots() if options["par_lots"] else rapprochement.rapprocher()
        for c in resultat.constats:
            self.stdout.write(f"[{c.gravite}] {c.code} {c.reference} — {c.detail}")
        self.stdout.write(
            f"contrôles : {resultat.controles} · critiques : {len(resultat.critiques)} · "
            f"avertissements : {len(resultat.avertissements)}"
        )
        if options["consigner"] or options["arret_sur"]:
            rapprochement.consigner(resultat, arret_sur=options["arret_sur"])
        if resultat.critiques:
            raise SystemExit(1)
