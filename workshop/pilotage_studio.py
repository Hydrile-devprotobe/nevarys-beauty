"""Lecture seule de l'écran W06 (Creative Studio).

Audience, budget et retour publicitaire ne sont pas mesurés par NÉVARYS (aucun traceur, budgets tenus dans les régies) :
l'écran montre à leur place l'effet réellement enregistré, celui des promotions utilisées sur les commandes."""

from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.utils.translation import ngettext

from campaigns.models import Etat
from contents.models import Contenu, StatutContenu
from core.graphes import barres
from media.models import Media, StatutMedia
from promotions.models import UtilisationPromotion

from .indicateurs import evolution, indicateur, par_jour

ETATS = {
    Etat.BROUILLON: {"etat": "neutre", "symbole": "i-crayon", "libelle": _l("Brouillon")},
    Etat.A_VENIR: {"etat": "info", "symbole": "i-horloge", "libelle": _l("Programmée")},
    Etat.EN_COURS: {"etat": "ok", "symbole": "i-ok", "libelle": _l("En cours")},
    Etat.TERMINEE: {"etat": "neutre", "symbole": "i-ok", "libelle": _l("Terminée")},
    Etat.RETIREE: {"etat": "erreur", "symbole": "i-refus", "libelle": _l("Retirée")},
}
GROUPES = {"jour": 1, "7j": 1, "30j": 6, "90j": 15}  # jours réunis dans une barre : sept barres au plus
PLANNING_MAX, MEDIAS_MAX = 4, 7


def utilisations(bornes):
    """Promotions utilisées, hors commandes échouées, expirées ou annulées (même règle que la rubrique Analytics)."""
    return UtilisationPromotion.objects.filter(cree_le__date__range=bornes, commande__annulee_le__isnull=True).exclude(
        commande__statut_paiement__in=["echoue", "expire"]
    )


def kpis(campagnes, affichee, p, montants, maintenant):
    etats = [c.etat(maintenant) for c in campagnes]
    actives, prevues = etats.count(Etat.EN_COURS), etats.count(Etat.A_VENIR)
    medias = Media.objects.aggregate(total=Count("pk"), publies=Count("pk", filter=Q(statut=StatutMedia.PUBLIE)))
    serie = par_jour(utilisations(p.trace), "cree_le", p.trace)
    n, avant = utilisations(p.bornes).count(), utilisations(p.avant).count()
    sortie = [
        indicateur(
            _("Campagnes actives"),
            actives,
            "i-campagne",
            "or",
            note=(_("en ligne : %(t)s") % {"t": affichee.titre})
            if affichee
            else ngettext("accueil permanent, %(n)d programmée", "accueil permanent, %(n)d programmées", prevues)
            % {"n": prevues},
        ),
        indicateur(
            _("Médias publiés"),
            medias["publies"],
            "i-image",
            "violet",
            note=_("sur %(n)d dans la bibliothèque") % {"n": medias["total"]},
        ),
        indicateur(
            _("Promotions utilisées"),
            n,
            "w-cible",
            "violet",
            serie=list(serie.values()),
            evolution=evolution(n, avant),
            note="" if avant else _("sur %(p)s") % {"p": p.titre.lower()},
        ),
    ]
    if montants:
        ca = utilisations(p.bornes).filter(commande__paye_le__isnull=False).aggregate(v=Sum("commande__total"))["v"]
        ca_avant = (
            utilisations(p.avant).filter(commande__paye_le__isnull=False).aggregate(v=Sum("commande__total"))["v"]
        )
        sortie.append(
            indicateur(
                _("Ventes avec promotion"),
                ca or 0,
                "e-pieces",
                "rouge",
                unite="FCFA",
                evolution=evolution(ca or 0, ca_avant or 0),
                note="" if ca_avant else _("payées sur %(p)s") % {"p": p.titre.lower()},
            )
        )
    else:
        brouillons = etats.count(Etat.BROUILLON)
        sortie.append(indicateur(_("Brouillons"), brouillons, "i-crayon", "or", note=_("à vérifier puis programmer")))
    return sortie


def performance(p):
    """Utilisations par tranche de jours : une barre par tranche, dans l'ordre du temps."""
    serie = list(par_jour(utilisations(p.trace), "cree_le", p.trace).items())
    pas = GROUPES[p.cle]
    groupes = [serie[i : i + pas] for i in range(0, len(serie), pas)]
    return barres([(date_format(g[0][0], "j b"), sum(v for _j, v in g)) for g in groupes])


def planning(campagnes, user, maintenant):
    """Prochaines dates : campagnes en cours ou programmées et, selon le droit, contenus planifiés."""
    lignes = [
        {
            "date": c.debut,
            "media": c.visuel,
            "titre": c.titre,
            "type": _("Campagne"),
            "url": reverse("workshop:campagne", args=[c.pk]),
            "fait": c.debut <= maintenant,
        }
        for c in campagnes
        if c.etat(maintenant) in (Etat.EN_COURS, Etat.A_VENIR)
    ]
    if user.has_perm("accounts.gerer_contenus"):
        contenus = Contenu.objects.filter(
            statut__in=[StatutContenu.PLANIFIE, StatutContenu.PUBLIE], publie_le__gte=maintenant - timedelta(days=3)
        ).select_related("visuel")
        lignes += [
            {
                "date": c.publie_le,
                "media": c.visuel,
                "titre": c.titre,
                "type": c.get_type_display(),
                "url": reverse("workshop:contenu", args=[c.pk]),
                "fait": c.publie_le <= timezone.now(),
            }
            for c in contenus.order_by("publie_le")[:PLANNING_MAX]
        ]
    return sorted(lignes, key=lambda x: x["date"])[:PLANNING_MAX]


def derniers_medias():
    return list(Media.objects.order_by("-cree_le", "-id")[:MEDIAS_MAX])
