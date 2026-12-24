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

from . import indicateurs
from .menu import a_traiter
from .sections import PAR_CLE


def a_traiter_de(request):
    """« À traiter », calculé une seule fois par requête (même cache que la balise menu_workshop)."""
    if getattr(request, "_nx_a_traiter", None) is None:
        request._nx_a_traiter = a_traiter(request.user)
    return request._nx_a_traiter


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


# Les cinq premières sont celles de la maquette W02 ; les suivantes, historiques, servent aux autres rôles.
ACTIONS_RAPIDES = (
    ("accounts.gerer_catalogue", "workshop:nouveau_produit", "i-plus", _l("Ajouter un produit")),
    ("accounts.gerer_campagnes", "workshop:nouvelle_campagne", "i-campagne", _l("Créer une campagne")),
    ("accounts.gerer_inventaire", "workshop:inventaires", "w-cube", _l("Enregistrer un stock")),
    ("accounts.voir_commandes", "workshop:commandes", "i-camion", _l("Suivre une commande")),
    ("accounts.rapprocher_paiements", "workshop:finance_remboursements", "w-boucle", _l("Gérer un remboursement")),
    ("demandes_resa.traiter_demandes", "workshop:centre_appels", "i-telephone", _l("Appeler le prochain client")),
    ("demandes_resa.traiter_demandes", "workshop:reservation_nouvelle", "i-plus", _l("Saisie assistée")),
    ("accounts.livrer_commandes", "workshop:livraisons", "i-camion", _l("Livraisons")),
    ("accounts.voir_stock", "workshop:stock", "w-cubes", _l("Stock")),
    ("accounts.voir_finance", "workshop:encaissements", "e-pieces", _l("Encaissements")),
)
ACTIONS_VISIBLES = 5


def actions_autorisees(user, actions):
    """[(permission, vue, symbole, libellé)] filtrées par droit ; l'adresse reste protégée par sa propre vue."""
    return [
        {"url": reverse(vue), "symbole": symbole, "libelle": libelle}
        for perm, vue, symbole, libelle in actions
        if user.has_perm(perm)
    ]


STATUTS_LOGISTIQUES = {  # état affiché, symbole : le libellé reste celui du modèle
    "a_preparer": ("attente", "w-cube"),
    "en_preparation": ("info", "w-cube"),
    "expediee": ("attente", "i-camion"),
    "livree": ("ok", "i-ok"),
    "bloquee": ("erreur", "i-alerte"),
    "retournee": ("neutre", "i-demitour"),
}
STATUTS_PAIEMENT = {
    "en_attente": ("attente", "i-horloge"),
    "paye": ("ok", "i-ok"),
    "echoue": ("erreur", "i-refus"),
    "expire": ("neutre", "i-horloge"),
    "a_verifier": ("erreur", "i-alerte"),
}


def statut_commande(c):
    """Statut utile d'une commande : annulation, puis préparation si elle a commencé, sinon paiement."""
    if c.annulee_le:
        return {"etat": "neutre", "symbole": "i-refus", "libelle": _l("Annulée")}
    if c.statut_logistique in STATUTS_LOGISTIQUES:
        etat, symbole = STATUTS_LOGISTIQUES[c.statut_logistique]
        return {"etat": etat, "symbole": symbole, "libelle": c.get_statut_logistique_display()}
    etat, symbole = STATUTS_PAIEMENT.get(c.statut_paiement, ("neutre", "i-info"))
    return {"etat": etat, "symbole": symbole, "libelle": c.get_statut_paiement_display()}


def premier_visuel(lignes):
    """Visuel de la première ligne d'une commande (images et médias préchargés), sinon None."""
    for ligne in lignes:
        images = list(ligne.variante.produit.images.all())
        if images:
            return images[0].media
    return None


def _recentes(user):
    """Quatre dernières commandes, sans donnée client (le nom reste dans la rubrique Commandes, selon le droit)."""
    if not user.has_perm("accounts.voir_commandes"):
        return None
    from orders.models import Commande

    qs = Commande.objects.prefetch_related("lignes__variante__produit__images__media").order_by("-cree_le")[:4]
    return [
        {
            "commande": c,
            "articles": sum(x.quantite for x in c.lignes.all()),
            "media": premier_visuel(c.lignes.all()),
        }
        | statut_commande(c)
        for c in qs
    ]


def _activites(user):
    """Activités récentes (W013) : la Direction voit l'équipe, les autres rôles leurs propres actions."""
    qs = AuditEvent.objects.exclude(action__in=[AuditEvent.Action.CONNEXION, AuditEvent.Action.DECONNEXION])
    if not user.has_perm("accounts.gerer_equipe"):
        qs = qs.filter(acteur=user)
    return list(qs.order_by("-cree_le")[:8])


@require_GET
def tableau(request):
    periode = indicateurs.Periode(request.GET.get("periode"))
    ecran = indicateurs.commandement(request.user, periode, a_traiter_de(request), reverse)
    mesure = "commandes" if request.GET.get("mesure") == "commandes" or "courbe" not in ecran else "ca"
    courbe = ecran.get("courbe_commandes") if mesure == "commandes" else ecran.get("courbe")
    actions = actions_autorisees(request.user, ACTIONS_RAPIDES)
    return render(
        request,
        "workshop/tableau.html",
        {
            "actif": "tableau",
            "periode": periode,
            "ecran": ecran,
            "mesure": mesure,
            "courbe": (courbe or ecran.get("courbe")) and {**(courbe or ecran["courbe"]), "montant": mesure == "ca"},
            "recentes": _recentes(request.user),
            "codes_restants": mfa.codes_restants(request.user),
            "tuiles": _indicateurs(request.user, timezone.now()),
            "activites": _activites(request.user),
            "actions_rapides": actions[:ACTIONS_VISIBLES],
            "autres_actions": actions[ACTIONS_VISIBLES:],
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
