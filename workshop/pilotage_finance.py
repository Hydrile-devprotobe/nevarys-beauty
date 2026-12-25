"""Lecture seule de l'écran W07 (Financial Intelligence).

Montants en XAF entiers, issus des mêmes services que les analyses (`analytics.services`). Aucune donnée personnelle de
client : seules des références de commande et de transaction sont affichées."""

from datetime import timedelta

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.utils.translation import ngettext

from analytics import services as analyses
from catalog.templatetags.catalogue import fcfa
from orders.models import Commande, Operateur, StatutPaiement
from payments.models import Remboursement, StatutRemboursement, StatutTentative, TentativePaiement

from .indicateurs import CA, evolution, indicateur, jours, par_jour, parts_bornees, trace_jours

A_RAPPROCHER = (StatutTentative.INDETERMINEE, StatutTentative.INCOHERENTE)
ATTENTE_LONGUE = timedelta(hours=48)
STATUTS = {  # état affiché, symbole, libellé court ; le libellé complet du modèle reste sur la fiche de la transaction
    StatutTentative.CREEE: ("neutre", "i-horloge", _l("Créée")),
    StatutTentative.EN_ATTENTE: ("attente", "i-horloge", _l("En attente")),
    StatutTentative.REUSSIE: ("ok", "i-ok", _l("Confirmée")),
    StatutTentative.ECHOUEE: ("erreur", "i-refus", _l("Échouée")),
    StatutTentative.EXPIREE: ("neutre", "i-horloge", _l("Expirée")),
    StatutTentative.ANNULEE: ("neutre", "i-refus", _l("Annulée")),
    StatutTentative.INDETERMINEE: ("attente", "i-alerte", _l("À rapprocher")),
    StatutTentative.INCOHERENTE: ("erreur", "i-alerte", _l("Incohérente")),
}
SYMBOLES_OPERATEUR = {Operateur.MTN: "i-telephone", Operateur.ORANGE: "i-telephone"}


def commandes_en_anomalie():
    """Commandes à vérifier ou dont un paiement reste à rapprocher, comptées une seule fois."""
    return Commande.objects.filter(
        Q(statut_paiement=StatutPaiement.A_VERIFIER) | Q(tentatives__statut__in=A_RAPPROCHER)
    ).distinct()


def finances_kpis(f, avant, p, anomalies):
    """`f`, `avant` : analytics.services.finances sur la période et la précédente."""
    payees = analyses.payees(p.trace)
    ca, ca_avant = f["brut"] - f["remises"], avant["brut"] - avant["remises"]
    rendus = dict(
        Remboursement.objects.exclude(statut=StatutRemboursement.ECHOUE)
        .filter(cree_le__date__range=p.trace)
        .annotate(jour=TruncDate("cree_le"))
        .values_list("jour")
        .annotate(v=Sum("montant"))
    )
    transactions = reverse("workshop:finance_transactions")

    def note(ancien):
        return "" if ancien else _("sur %(p)s") % {"p": p.titre.lower()}

    return [
        indicateur(
            _("Chiffre d’affaires"),
            ca,
            "e-pieces",
            "or",
            unite="FCFA",
            serie=list(par_jour(payees, "paye_le", p.trace, CA).values()),
            evolution=evolution(ca, ca_avant),
            note=note(ca_avant),
        ),
        indicateur(
            _("Paiements reçus"),
            f["encaisse"],
            "w-carte",
            "violet",
            unite="FCFA",
            url=f"{transactions}?statut=reussie",
            serie=list(par_jour(payees, "paye_le", p.trace, Sum("total")).values()),
            evolution=evolution(f["encaisse"], avant["encaisse"]),
            note=note(avant["encaisse"]),
        ),
        indicateur(
            _("Remboursements"),
            f["rembourse"],
            "w-boucle",
            "violet",
            unite="FCFA",
            url=reverse("workshop:finance_remboursements"),
            serie=[rendus.get(j, 0) for j in jours(p.trace)],
            evolution=evolution(f["rembourse"], avant["rembourse"]),
            note=note(avant["rembourse"]),
        ),
        indicateur(
            _("Anomalies financières"),
            anomalies,
            "i-alerte",
            "rouge" if anomalies else "vert",
            url=f"{reverse('workshop:commandes')}?file=averifier" if anomalies else "",
            note=ngettext("commande à examiner", "commandes à examiner", anomalies)
            if anomalies
            else _("rien à examiner"),
        ),
    ]


def courbe_revenus(p, mesure):
    valeur = Sum("total") if mesure == "encaisse" else CA
    return trace_jours(par_jour(analyses.payees(p.trace), "paye_le", p.trace, valeur))


def repartition_paiements(p):
    """Encaissements des commandes payées par moyen de paiement ; ordre fixe, la couleur suit le moyen."""
    payees = analyses.payees(p.bornes)
    par_operateur = dict(payees.values_list("operateur").order_by("operateur").annotate(v=Sum("total")))
    parts = [(titre, par_operateur.pop(cle, 0) or 0) for cle, titre in Operateur.choices]
    parts.append((_("Carte cadeau"), payees.aggregate(v=Sum("carte_cadeau"))["v"] or 0))
    parts.append((_("Non précisé"), sum(v or 0 for v in par_operateur.values())))
    return parts_bornees(parts)


def anomalies_et_alertes():
    """Trois transactions au plus, les plus anciennes d'abord : elles attendent depuis le plus longtemps."""
    limite = timezone.now() - ATTENTE_LONGUE
    qs = (
        TentativePaiement.objects.select_related("commande")
        .filter(Q(statut__in=A_RAPPROCHER) | Q(statut=StatutTentative.EN_ATTENTE, cree_le__lt=limite))
        .order_by("cree_le")[:3]
    )
    lignes = []
    for t in qs:
        if t.montant_constate is not None and t.montant_constate != t.montant:
            ecart = t.montant_constate - t.montant
            titre, detail = _("Écart de montant"), f"{'+' if ecart > 0 else '−'} {fcfa(abs(ecart))}"
        elif t.statut in A_RAPPROCHER:
            titre, detail = _("Paiement non rapproché"), fcfa(t.montant)
        else:
            titre, detail = _("Paiement en attente (> 48 h)"), fcfa(t.montant)
        lignes.append(
            {
                "symbole": "i-alerte" if t.statut in A_RAPPROCHER else "i-horloge",
                "ton": "rouge" if t.statut in A_RAPPROCHER else "or",
                "titre": titre,
                "note": f"{t.commande.reference} · {detail}",
                "url": reverse("workshop:finance_transaction", args=[t.pk]),
            }
        )
    return lignes


def derniers_remboursements(nombre=3):
    return Remboursement.objects.select_related("commande").order_by("-cree_le")[:nombre]


def a_rapprocher():
    return TentativePaiement.objects.filter(statut__in=A_RAPPROCHER).aggregate(n=Count("pk"), total=Sum(F("montant")))
