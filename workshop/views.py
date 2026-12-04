from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.db.models import F, Min
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _l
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
    # Accueil opérationnel (LOT 03) : rappels, échéances, livraisons, anomalies de paiement.
    if user.has_perm("demandes_resa.traiter_demandes"):
        from reservations.models import DemandeReservation, Etat

        actives = DemandeReservation.objects.filter(etat__in=[Etat.RECUE, Etat.RAPPELEE, Etat.CONFIRMEE])
        tuiles["rappels"] = {
            "a_appeler": actives.filter(etat__in=[Etat.RECUE, Etat.RAPPELEE]).count(),
            "echeances": actives.filter(detention_jusqu_a__lte=maintenant + timedelta(hours=1)).count(),
        }
    if user.has_perm("accounts.livrer_commandes"):
        from livraisons.models import Livraison, StatutLivraison

        tuiles["livraisons"] = {
            "en_cours": Livraison.objects.filter(statut=StatutLivraison.EN_COURS).count(),
            "echecs": Livraison.objects.filter(statut__in=[StatutLivraison.ECHEC, StatutLivraison.RETOUR]).count(),
        }
    if user.has_perm("accounts.rapprocher_paiements") or user.has_perm("accounts.voir_finance"):
        from livraisons.models import Encaissement, StatutEncaissement
        from orders.models import Commande, StatutPaiement

        tuiles["anomalies"] = {
            "a_verifier": Commande.objects.filter(
                statut_paiement=StatutPaiement.A_VERIFIER, annulee_le__isnull=True
            ).count(),
            "ecarts": Encaissement.objects.filter(statut=StatutEncaissement.ECART).count(),
        }
    # Alertes (W012) : regroupées dans « À traiter » (workshop/menu.py, a_traiter), affiché par le gabarit.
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


ACTIONS_RAPIDES = (
    ("demandes_resa.traiter_demandes", "workshop:centre_appels", "telephone", _l("Appeler le prochain client")),
    ("demandes_resa.traiter_demandes", "workshop:reservation_nouvelle", "plus", _l("Saisie assistée")),
    ("accounts.voir_commandes", "workshop:commandes", "suivi", _l("Commandes")),
    ("accounts.livrer_commandes", "workshop:livraisons", "camion", _l("Livraisons")),
    ("accounts.voir_stock", "workshop:stock", "stock", _l("Stock")),
    ("accounts.voir_finance", "workshop:encaissements", "tableau", _l("Encaissements")),
)


def _actions_rapides(user):
    return [
        {"url": reverse(vue), "icone": icone, "libelle": libelle}
        for perm, vue, icone, libelle in ACTIONS_RAPIDES
        if user.has_perm(perm)
    ]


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
            "actions_rapides": _actions_rapides(request.user),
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
