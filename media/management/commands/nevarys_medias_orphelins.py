"""Vérifie la cohérence entre la médiathèque et les espaces de stockage.

Par défaut : **rapport seul**, rien n'est supprimé.

  manage.py nevarys_medias_orphelins            # rapport lisible
  manage.py nevarys_medias_orphelins --json     # rapport machine

Suppression effective : uniquement des objets nommés, encore orphelins au
moment de l'exécution, dans un espace explicitement désigné :

  manage.py nevarys_medias_orphelins --espace public \\
      --supprimer derives/<uuid>/<version>/640.webp [--supprimer …]

Catégories :
- ``prives_orphelins`` : objets privés sans fiche média (supprimables) ;
- ``publics_orphelins`` : objets publics sans fiche, d'un visuel non publié
  ou d'une ancienne version (supprimables) ;
- ``fichiers_manquants`` : fiches dont un fichier attendu est absent (à
  réimporter, jamais supprimé ici) ;
- ``inutilises`` : visuels qu'aucun contenu n'utilise (information).
"""

import json
import re

from django.core.management.base import BaseCommand, CommandError

from media.models import Media, StatutMedia
from media.services import cle_privee, cle_publique
from media.stockage import stockage
from operations.models import AuditEvent, journaliser

MOTIF_CLE = re.compile(r"^(?:originaux/|derives/)(?P<cle>[0-9a-f-]{36})")


def _cle(nom):
    correspondance = MOTIF_CLE.match(nom)
    return correspondance.group("cle") if correspondance else None


def analyser():
    medias = {str(m.cle): m for m in Media.objects.all()}
    prive, public = stockage("prive"), stockage("public")
    objets_prives, objets_publics = prive.lister(), public.lister()
    rapport = {"prives_orphelins": [], "publics_orphelins": [], "fichiers_manquants": [], "inutilises": []}
    for nom in objets_prives:
        if _cle(nom) not in medias:
            rapport["prives_orphelins"].append(nom)
    attendus_publics = set()
    for media in medias.values():
        if media.statut == StatutMedia.PUBLIE:
            attendus_publics |= {cle_publique(media, lg) for lg in media.tailles()}
    for nom in objets_publics:
        if nom not in attendus_publics:
            rapport["publics_orphelins"].append(nom)
    presents_prives, presents_publics = set(objets_prives), set(objets_publics)
    for cle, media in medias.items():
        originaux = {f"originaux/{cle}.jpg", f"originaux/{cle}.png"}
        manquants = [] if originaux & presents_prives else [f"originaux/{cle}.(jpg|png)"]
        manquants += [cle_privee(media, lg) for lg in media.tailles() if cle_privee(media, lg) not in presents_prives]
        if media.statut == StatutMedia.PUBLIE:
            manquants += [
                f"public:{cle_publique(media, lg)}"
                for lg in media.tailles()
                if cle_publique(media, lg) not in presents_publics
            ]
        if manquants:
            rapport["fichiers_manquants"].append({"media": cle, "nom": media.nom_origine, "objets": manquants})
        if not (media.images_produit.exists() or media.collections.exists() or media.campagnes.exists()):
            rapport["inutilises"].append({"media": cle, "nom": media.nom_origine, "statut": media.statut})
    return rapport


class Command(BaseCommand):
    help = "Rapport des références média orphelines ; suppression seulement sur objets explicitement nommés."

    def add_arguments(self, parser):
        parser.add_argument("--json", action="store_true", help="Rapport au format JSON.")
        parser.add_argument("--espace", choices=["prive", "public"], help="Espace visé par --supprimer.")
        parser.add_argument(
            "--supprimer", action="append", default=[], metavar="OBJET", help="Objet orphelin à supprimer."
        )

    def handle(self, *args, **options):
        rapport = analyser()
        if options["supprimer"]:
            return self._supprimer(rapport, options["espace"], options["supprimer"])
        if options["json"]:
            self.stdout.write(json.dumps(rapport, ensure_ascii=False, indent=2))
            return
        titres = {
            "prives_orphelins": "Objets privés sans fiche média (supprimables)",
            "publics_orphelins": "Objets publics orphelins ou périmés (supprimables)",
            "fichiers_manquants": "Fiches dont un fichier manque (à réimporter)",
            "inutilises": "Visuels inutilisés (information)",
        }
        for categorie, titre in titres.items():
            elements = rapport[categorie]
            self.stdout.write(f"{titre} : {len(elements)}")
            for element in elements:
                ligne = element if isinstance(element, str) else f"{element['media']} {element['nom']}"
                details = "" if isinstance(element, str) else " ".join(element.get("objets", []))
                self.stdout.write(f"  - {ligne} {details}".rstrip())
        self.stdout.write("Rapport seul : aucune suppression. Voir --help pour une suppression ciblée.")

    def _supprimer(self, rapport, espace, objets):
        if espace is None:
            raise CommandError("--espace prive|public est obligatoire avec --supprimer.")
        supprimables = set(rapport["prives_orphelins" if espace == "prive" else "publics_orphelins"])
        refuses = [nom for nom in objets if nom not in supprimables]
        if refuses:
            raise CommandError(
                "Suppression refusée : objets absents du rapport d'orphelins de l'espace "
                f"{espace} : {', '.join(refuses)}"
            )
        cible = stockage(espace)
        for nom in objets:
            cible.supprimer(nom)
            self.stdout.write(f"Supprimé ({espace}) : {nom}")
        journaliser(
            AuditEvent.Action.MEDIA_NETTOYE,
            acteur_libelle="ligne de commande (nevarys_medias_orphelins)",
            espace=espace,
            objets=objets[:200],
            nombre=len(objets),
        )
