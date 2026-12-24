"""Lecture seule de la gouvernance des affiliés (A06) : agrégats réels, chacun derrière le droit qui l'ouvrait déjà.

Aucune donnée de client, aucune coordonnée d'affilié, aucun classement. Les montants des ventes suivent le droit
« commissions » ou les droits financiers ; les commissions et les retraits restent deux indicateurs distincts."""

from django.db.models import Count, Exists, F, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce, TruncDate
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from affiliation.cycle import PERM_GERER
from affiliation.models import (
    Affilie,
    AnomalieAffiliation,
    AttributionVente,
    CanalPartage,
    SecondFacteurAffilie,
    StatutAffilie,
)
from commissions import services as commissions
from commissions.models import Commission, StatutCommission
from retraits import services as retraits
from retraits.models import DemandeRetrait

from .indicateurs import evolution, indicateur, jours, parts_bornees, trace_jours, voit_montants

DOSSIERS = (StatutAffilie.EN_ATTENTE, StatutAffilie.CANDIDATURE)
VENTE = F("commande__sous_total") - F("commande__remise")
STATUTS = {  # état affiché, symbole
    "candidature": ("neutre", "i-crayon"),
    "en_attente": ("attente", "i-horloge"),
    "actif": ("ok", "i-ok"),
    "suspendu": ("erreur", "i-alerte"),
    "refuse": ("neutre", "i-refus"),
    "revoque": ("erreur", "i-refus"),
}


def ventes_attribuees(bornes=None):
    """Attributions dont la commande est payée (la date retenue est celle de l'attribution)."""
    qs = AttributionVente.objects.filter(commande__statut_paiement="paye", commande__annulee_le__isnull=True)
    return qs.filter(cree_le__date__range=bornes) if bornes else qs


def synthese(p):
    """Compteurs du programme en une seule requête, conformité comprise : charte, coordonnées et second facteur."""
    facteur = SecondFacteurAffilie.objects.filter(affilie=OuterRef("pk"), confirme_le__isnull=False)
    inscrit, actif = ~Q(statut=StatutAffilie.CANDIDATURE), Q(statut=StatutAffilie.ACTIF)
    en_regle = Q(
        second=True,
        charte_acceptee_le__isnull=False,
        email_verifie_le__isnull=False,
        telephone_verifie_le__isnull=False,
    )
    valide = Q(liens__expire_le__isnull=True) | Q(liens__expire_le__gt=timezone.now())
    return Affilie.objects.annotate(second=Exists(facteur)).aggregate(
        inscrits=Count("pk", distinct=True, filter=inscrit),
        nouveaux=Count("pk", distinct=True, filter=inscrit & Q(cree_le__date__range=p.bornes)),
        candidatures=Count("pk", distinct=True, filter=Q(statut=StatutAffilie.EN_ATTENTE)),
        dossiers=Count("pk", distinct=True, filter=Q(statut__in=DOSSIERS)),
        actifs=Count("pk", distinct=True, filter=actif),
        en_regle=Count("pk", distinct=True, filter=actif & en_regle),
        liens=Count(
            "liens",
            distinct=True,
            filter=actif & valide & Q(liens__actif=True, liens__revoque_le__isnull=True),
        ),
    )


def ventes_par_jour_et_canal(p, valeur):
    """(série quotidienne, [(canal, total de la période)]) à partir d'un seul regroupement."""
    lignes = (
        ventes_attribuees(p.trace)
        .order_by()
        .annotate(jour=TruncDate("cree_le"))
        .values("jour", "lien__canal")
        .annotate(v=valeur)
        .order_by("lien__canal", "jour")
    )
    serie, canaux = dict.fromkeys(jours(p.trace), 0), {}
    noms = dict(CanalPartage.choices)
    for x in lignes:
        serie[x["jour"]] += x["v"]
        if x["jour"] >= p.bornes[0]:
            nom = str(noms.get(x["lien__canal"], _("Attribution manuelle")))
            canaux[nom] = canaux.get(nom, 0) + x["v"]
    return serie, list(canaux.items())


def derniers_affilies(montants, voit_commissions, nombre=5):
    ventes = ventes_attribuees().filter(affilie=OuterRef("pk")).order_by().values("affilie")
    gains = (
        Commission.objects.filter(affilie=OuterRef("pk"))
        .exclude(statut=StatutCommission.ANNULEE)
        .order_by()
        .values("affilie")
        .annotate(v=Sum("montant_net"))
    )
    qs = Affilie.objects.annotate(nb=Coalesce(Subquery(ventes.annotate(v=Count("pk")).values("v")), 0))
    if montants:
        qs = qs.annotate(ventes=Coalesce(Subquery(ventes.annotate(v=Sum(VENTE)).values("v")), 0))
    if voit_commissions:
        qs = qs.annotate(gains=Coalesce(Subquery(gains.values("v")), 0))
    lignes = []
    for a in qs.order_by("-cree_le")[:nombre]:
        etat, symbole = STATUTS[a.statut]
        lignes.append({"affilie": a, "etat": etat, "symbole": symbole})
    return lignes


def gouvernance(user, p, url, a_traiter):
    """Données de A06. `url` : fonction reverse ; `a_traiter` : compteurs du menu, déjà calculés pour la requête."""
    voit_commissions = user.has_perm(commissions.PERM_VOIR)
    voit_retraits = user.has_perm(retraits.PERM_VOIR)
    montants = voit_commissions or voit_montants(user)
    n = synthese(p)
    inscrits, nouveaux, candidatures = n["inscrits"], n["nouveaux"], n["candidatures"]
    if user.has_perm(PERM_GERER):
        anomalies = a_traiter.get("affilies_anomalies", {}).get("nombre", 0)
    else:
        anomalies = AnomalieAffiliation.objects.filter(traitee_le__isnull=True).count()
    attente = _("En attente")
    kpis = [
        indicateur(
            _("Affiliés inscrits"),
            inscrits,
            "e-groupe",
            "or",
            url=url("workshop:affilies_liste"),
            note=ngettext("+%(n)d sur la période", "+%(n)d sur la période", nouveaux) % {"n": nouveaux}
            if nouveaux
            else _("aucun nouveau"),
        ),
        indicateur(
            _("Liens actifs"),
            n["liens"],
            "i-lien",
            "violet",
            url=url("workshop:affilies_liens"),
            note=_("affiliés actifs seulement"),
        ),
    ]
    if voit_commissions:
        du = Commission.objects.filter(statut=StatutCommission.EN_ATTENTE).aggregate(v=Sum("montant_net"))["v"] or 0
        kpis.append(
            indicateur(
                _("Commissions"),
                du,
                "e-pieces",
                "magenta",
                unite="FCFA",
                url=url("workshop:commissions") + "?statut=en_attente",
                etat=("attente", "i-horloge", attente) if du else None,
                note="" if du else _("rien à valider"),
            )
        )
    else:
        kpis.append(
            indicateur(
                _("Candidatures"),
                candidatures,
                "i-utilisateur",
                "magenta",
                url="#candidatures",
                etat=("attente", "i-horloge", attente) if candidatures else None,
                note="" if candidatures else _("rien à examiner"),
            )
        )
    if voit_retraits:
        verse = DemandeRetrait.objects.filter(statut="reussi").aggregate(v=Sum("montant_net"))["v"] or 0
        kpis.append(
            indicateur(
                _("Retraits versés"),
                verse,
                "e-portefeuille",
                "bleu",
                unite="FCFA",
                url=url("workshop:retraits") + "?statut=reussi",
                note=_("simulés, preuve vérifiée"),
            )
        )
    else:
        ventes, avant = ventes_attribuees(p.bornes).count(), ventes_attribuees(p.avant).count()
        kpis.append(
            indicateur(
                _("Ventes attribuées"),
                ventes,
                "e-sac",
                "bleu",
                url=url("workshop:affilies_attributions"),
                evolution=evolution(ventes, avant),
            )
        )
    kpis.append(
        indicateur(
            _("Anomalies ouvertes"),
            anomalies,
            "i-bouclier",
            "rouge" if anomalies else "vert",
            url=url("workshop:affilies_anomalies"),
            etat=("erreur", "i-alerte", _("À traiter")) if anomalies else ("ok", "i-ok", _("Rien à revoir")),
        )
    )
    valeur = Sum(VENTE) if montants else Count("pk")
    serie, canaux = ventes_par_jour_et_canal(p, valeur)
    return {
        "kpis": kpis,
        "montants": montants,
        "voit_commissions": voit_commissions,
        "courbe": trace_jours(serie),
        "repartition": parts_bornees(canaux),
        "derniers": derniers_affilies(montants, voit_commissions),
        "conformite": {
            "pourcent": round(100 * n["en_regle"] / n["actifs"]),
            "en_regle": n["en_regle"],
            "total": n["actifs"],
        }
        if n["actifs"]
        else None,
        "anomalies": anomalies,
        "anomalies_texte": ngettext("%(n)d anomalie à revoir", "%(n)d anomalies à revoir", anomalies)
        % {"n": anomalies},
        "candidatures": candidatures,
        "dossiers": n["dossiers"],
    }
