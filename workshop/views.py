from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.db.models import F, Min
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import ngettext as _n
from django.views.decorators.http import require_GET

from accounts import mfa
from operations.models import AuditEvent

from .sections import PAR_CLE


def _indicateurs(user, maintenant):
    """Tuiles du tableau de bord, selon les droits de chacun (aucune donnée client)."""
    tuiles = {}
    if user.has_perm("accounts.voir_commandes"):
        from orders.models import Commande, StatutLogistique, StatutPaiement

        a_preparer = Commande.objects.filter(
            statut_paiement=StatutPaiement.PAYE,
            statut_logistique__in=[StatutLogistique.A_PREPARER, StatutLogistique.EN_PREPARATION],
        )
        jour = timezone.localtime(maintenant).replace(hour=0, minute=0, second=0, microsecond=0)
        payees = Commande.objects.filter(statut_paiement=StatutPaiement.PAYE)
        tuiles["a_preparer"] = {
            "nombre": a_preparer.count(),
            "plus_ancienne": a_preparer.aggregate(m=Min("paye_le"))["m"],
        }
        tuiles["payees"] = {
            "semaine": payees.filter(paye_le__gte=jour - timedelta(days=6)).count(),
            "aujourdhui": payees.filter(paye_le__gte=jour).count(),
        }
    if user.has_perm("accounts.voir_stock"):
        from catalog.models import Statut, Variante

        ruptures = Variante.objects.filter(
            actif=True, produit__statut=Statut.PUBLIE, produit__nature="simple", stock_physique__lte=F("stock_reserve")
        ).order_by("sku")
        tuiles["ruptures"] = {"nombre": ruptures.count(), "skus": list(ruptures.values_list("sku", flat=True)[:4])}
    # Alertes (W012) : paiements à vérifier, SAV ouverts, stock bas — chacune selon le droit correspondant.
    alertes = []
    if user.has_perm("accounts.rapprocher_paiements"):
        from orders.models import Commande, StatutPaiement

        n = Commande.objects.filter(statut_paiement=StatutPaiement.A_VERIFIER, annulee_le__isnull=True).count()
        if n:
            alertes.append(
                {
                    "niveau": "erreur",
                    "texte": _n("%(n)d paiement à vérifier", "%(n)d paiements à vérifier", n) % {"n": n},
                    "url": reverse("workshop:commandes") + "?file=averifier",
                }
            )
    if user.has_perm("accounts.voir_commandes"):
        from orders.models import DemandeSAV, StatutSAV

        n = DemandeSAV.objects.exclude(statut__in=[StatutSAV.CLOTUREE, StatutSAV.REFUSEE]).count()
        if n:
            alertes.append(
                {
                    "niveau": "attente",
                    "texte": _n("%(n)d demande SAV ouverte", "%(n)d demandes SAV ouvertes", n) % {"n": n},
                    "url": reverse("workshop:sav_tableau"),
                }
            )
    if user.has_perm("accounts.voir_stock"):
        from catalog.models import Statut, Variante

        bas = Variante.objects.filter(
            actif=True,
            produit__statut=Statut.PUBLIE,
            produit__nature="simple",
            stock_physique__gt=F("stock_reserve"),
            stock_physique__lte=F("stock_reserve") + F("seuil_alerte"),
        ).count()
        if bas:
            alertes.append(
                {
                    "niveau": "attente",
                    "texte": _n("%(n)d SKU en stock bas", "%(n)d SKU en stock bas", bas) % {"n": bas},
                    "url": reverse("workshop:stock") + "?filtre=bas",
                }
            )
    if alertes:
        tuiles["alertes"] = alertes
    if user.has_perm("accounts.gerer_campagnes"):
        from campaigns.models import Campagne, StatutCampagne
        from campaigns.services import campagne_affichee, campagne_en_periode

        tuiles["campagne"] = {
            "affichee": campagne_affichee(maintenant),
            "en_periode": campagne_en_periode(maintenant),
            "prochaine": Campagne.objects.filter(statut=StatutCampagne.PROGRAMMEE, debut__gt=maintenant)
            .order_by("debut")
            .first(),
        }
    return tuiles


def _activites(user):
    """Activités récentes (W013) : la Direction voit l'équipe, les autres rôles leurs propres actions."""
    qs = AuditEvent.objects.exclude(action__in=[AuditEvent.Action.CONNEXION, AuditEvent.Action.DECONNEXION])
    if not user.has_perm("accounts.gerer_equipe"):
        qs = qs.filter(acteur=user)
    return list(qs.order_by("-cree_le")[:8])


@require_GET
def tableau(request):
    return render(
        request,
        "workshop/tableau.html",
        {
            "actif": "tableau",
            "codes_restants": mfa.codes_restants(request.user),
            "tuiles": _indicateurs(request.user, timezone.now()),
            "activites": _activites(request.user),
        },
    )


@require_GET
def section(request, cle):
    """Module à venir : la permission serveur est déjà appliquée (403)."""
    section = PAR_CLE.get(cle)
    if section is None or section.disponible:
        raise Http404
    if not request.user.has_perm(section.permission):
        raise PermissionDenied
    return render(request, "workshop/section.html", {"actif": cle, "section": section})
