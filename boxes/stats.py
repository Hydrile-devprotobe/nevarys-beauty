"""Indicateurs d'abonnement (D05, D12) : définitions explicites, calculées depuis les échéances et commandes réelles."""

from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone

from .models import Abonnement, Echeance, FormuleAbonnement, StatutAbonnement


def tableau(aujourdhui=None):
    jour = aujourdhui or timezone.localdate()
    ouvertes = Echeance.objects.filter(
        payee_le__isnull=True, annulee_le__isnull=True, abonnement__statut=StatutAbonnement.ACTIF
    )
    return {
        "par_statut": {s: Abonnement.objects.filter(statut=s).count() for s in StatutAbonnement.values},
        "a_venir_7j": ouvertes.filter(date_echeance__gte=jour, date_echeance__lte=jour + timedelta(days=7)).count(),
        "a_venir_30j": ouvertes.filter(date_echeance__gte=jour, date_echeance__lte=jour + timedelta(days=30)).count(),
        "en_retard": ouvertes.filter(date_echeance__lt=jour).count(),
        "rappels_envoyes": ouvertes.filter(rappel_envoye_le__isnull=False).count(),
    }


def statistiques(aujourdhui=None):
    jour = aujourdhui or timezone.localdate()
    debut_90 = jour - timedelta(days=90)
    echues = Echeance.objects.filter(date_echeance__lt=jour, date_echeance__gte=debut_90, annulee_le__isnull=True)
    payees = echues.filter(payee_le__isnull=False).count()
    nb_echues = echues.count()
    resilies_30 = Abonnement.objects.filter(resilie_le__gte=timezone.now() - timedelta(days=30)).count()
    actifs = Abonnement.objects.filter(statut=StatutAbonnement.ACTIF).count()
    mois = []
    for i in range(5, -1, -1):
        premier = (jour.replace(day=1) - timedelta(days=30 * i)).replace(day=1)
        suivant = (premier + timedelta(days=32)).replace(day=1)
        total = (
            Echeance.objects.filter(
                payee_le__isnull=False, commande__paye_le__date__gte=premier, commande__paye_le__date__lt=suivant
            ).aggregate(t=Sum("commande__total"))["t"]
            or 0
        )
        mois.append((premier, total))
    formules = [
        {"formule": f, "actifs": f.nb_actifs, "total": f.nb_total}
        for f in FormuleAbonnement.objects.select_related("box")
        .annotate(
            nb_actifs=Count("abonnements", filter=Q(abonnements__statut=StatutAbonnement.ACTIF)),
            nb_total=Count("abonnements"),
        )
        .order_by("box_id", "ordre", "id")  # Meta.ordering est ignoré dès qu'il y a une agrégation
    ]
    return {
        "taux_renouvellement": round(100 * payees / nb_echues) if nb_echues else None,
        "echeances_echues_90j": nb_echues,
        "echeances_payees_90j": payees,
        "resilies_30j": resilies_30,
        "resiliation_30j_pct": round(100 * resilies_30 / (actifs + resilies_30)) if (actifs + resilies_30) else None,
        "encaisse_par_mois": mois,
        "formules": formules,
        "par_periodicite": list(
            Abonnement.objects.filter(statut=StatutAbonnement.ACTIF)
            .values("formule__periodicite")
            .annotate(n=Count("id"))
            .order_by("formule__periodicite")
        ),
    }
