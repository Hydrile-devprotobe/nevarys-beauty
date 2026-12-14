"""LOT 07 (R-63) : amorçage des liens compte ↔ personne par l'OPÉRATEUR (jamais depuis l'application).

    manage.py equipe_identites --compte prenom.nom@exemple.test --personne "Libellé interne" --motif "..."

Le motif doit référencer la vérification humaine de l'identité (procédure du LOT 08).
Aucune donnée réelle dans le dépôt."""

from django.core.management.base import BaseCommand, CommandError

from accounts import personnes
from accounts.models import PersonneEquipe, User


class Command(BaseCommand):
    help = "Rattache un compte WORKSHOP à une personne (amorçage opérateur, audité)."

    def add_arguments(self, parser):
        parser.add_argument("--compte", required=True)
        parser.add_argument("--personne", required=True, help="Libellé interne EXACT d'une personne existante.")
        parser.add_argument(
            "--nouvelle-personne",
            action="store_true",
            help="Crée la personne, SANS doublon existant (un doublon contournerait les quatre yeux).",
        )
        parser.add_argument("--motif", required=True)

    def handle(self, *args, **o):
        try:
            compte = User.objects.get(email__iexact=o["compte"])
        except User.DoesNotExist:
            raise CommandError("Compte inconnu.") from None
        personne = PersonneEquipe.objects.filter(libelle=o["personne"]).first()
        if personne is None:
            if not o["nouvelle_personne"]:
                raise CommandError("Personne inconnue : libellé exact requis, ou --nouvelle-personne (sans doublon).")
            personne = PersonneEquipe.objects.create(libelle=o["personne"][:120], cree_par=compte)
        try:
            lien = personnes.amorcer_lien(compte, personne, motif=o["motif"])
        except personnes.IdentiteRefusee as e:
            raise CommandError(e.message) from None
        self.stdout.write(f"Lien approuvé : compte {compte.pk} → personne {lien.personne_id}.")
