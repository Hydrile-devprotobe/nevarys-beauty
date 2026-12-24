"""Lecture seule de l'espace affilié (E02-H) : ce que chaque écran a le droit de montrer, calculé à un seul endroit.

Mêmes sources et mêmes seuils qu'avant la refonte : statistiques agrégées, soldes dérivés du ledger, détail masqué sous
cinq ventes. Aucun nom, téléphone, adresse ni date de vente d'un client ; aucun montant hors simulation activée."""

from datetime import date

from django.conf import settings
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _

from core.graphes import anneau, courbe

from . import attribution
from .models import LienAffilie, ParametresAffiliation

SEUIL_DETAIL = 5  # pilote : en dessous, le détail pourrait révéler le sort d'une personne ou d'une vente précise
MOIS_AFFICHES = 6


def simulation_visible():
    from commissions.models import ParametresCommission

    return bool(settings.NEVARYS_COMMISSIONS_AFFILIES_SIMULATION and ParametresCommission.courants().programme_actif)


def _mois(aujourdhui, nombre):
    """Premier jour des `nombre` derniers mois, du plus ancien au mois en cours."""
    rang = aujourdhui.year * 12 + aujourdhui.month - 1
    return [date(r // 12, r % 12 + 1, 1) for r in range(rang - nombre + 1, rang + 1)]


def evolution_commissions(affilie, maintenant=None):
    """Commissions simulées par mois d'éligibilité : la même information que l'historique mensuel, additionnée."""
    from commissions.models import Commission, StatutCommission

    mois = _mois(timezone.localdate(maintenant), MOIS_AFFICHES)
    totaux = dict.fromkeys(mois, 0)
    lignes = (
        Commission.objects.filter(affilie=affilie, eligible_le__date__gte=mois[0])
        .exclude(statut=StatutCommission.ANNULEE)
        .values_list("eligible_le", "montant_net")
    )
    for eligible_le, montant in lignes:
        jour = timezone.localdate(eligible_le).replace(day=1)
        if jour in totaux:
            totaux[jour] += montant
    trace = courbe([(date_format(m, "N Y"), v) for m, v in totaux.items()])
    trace["mois_courant"] = totaux[mois[-1]]
    return trace


def regle_affichee():
    """La règle en vigueur, pour l'afficher sans aucun montant."""
    if not simulation_visible():
        return {"visible": False}
    from commissions import services

    return {"visible": True, "regle": services.regle_applicable(timezone.now())}


def commissions(affilie):
    """Situation des commissions simulées : non activées, sous le seuil de confidentialité, ou détaillées."""
    if not simulation_visible():
        return {"visible": False}
    from commissions import services
    from commissions.models import Commission

    nombre = Commission.objects.filter(affilie=affilie).count()
    detail = nombre >= SEUIL_DETAIL
    return {
        "visible": True,
        "nombre": nombre,
        "detail": detail,
        "seuil": SEUIL_DETAIL,
        # revue UX/fraude : sous le seuil, aucun solde (il révélerait le sort d'une vente précise)
        "soldes": services.soldes_affilie(affilie) if detail else None,
        "evolution": evolution_commissions(affilie) if detail else None,
        "regle": services.regle_applicable(timezone.now()),
    }


def dernieres_commissions(affilie, nombre=3):
    """Les plus récentes, comme dans l'historique : mois, état et montant ; rien sous le seuil de confidentialité."""
    if not simulation_visible():
        return []
    from commissions.models import Commission

    qs = Commission.objects.filter(affilie=affilie)
    return list(qs.order_by("-eligible_le", "-id")[:nombre]) if qs.count() >= SEUIL_DETAIL else []


def ventes(affilie):
    """Agrégats d'attribution ; la répartition par étape n'apparaît qu'à partir du seuil."""
    stats = attribution.statistiques(affilie)
    detail = max(stats["demandes"], stats["commandes"]) >= SEUIL_DETAIL
    return {
        "stats": stats,
        "vide": not (stats["demandes"] or stats["commandes"]),
        "detail": detail,
        "seuil": SEUIL_DETAIL,
        "repartition": anneau(
            [
                (_("En cours"), stats["actives"]),
                (_("Converties"), stats["converties"]),
                (_("Directes"), stats["directes"]),
                (_("Sans suite"), stats["terminees"]),
            ]
        )
        if detail
        else None,
    }


def liens_actifs(affilie):
    actifs = sum(1 for lien in LienAffilie.objects.filter(affilie=affilie, revoque_le__isnull=True) if lien.valide())
    maximum = ParametresAffiliation.courants().liens_max
    return {"actifs": actifs, "maximum": maximum, "part": min(100, round(100 * actifs / maximum)) if maximum else 0}
