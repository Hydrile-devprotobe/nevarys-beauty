"""Lecture seule des écrans WORKSHOP (E02-I) : périodes, indicateurs, évolutions et séries, calculés à un seul endroit.

Rien n'est inventé : une évolution n'apparaît que si la période précédente contient des données, une courbe que si
l'historique existe. Le chiffre d'affaires reprend les définitions d'analytics.services ; aucun nom, téléphone, courriel
ni adresse de client n'est lu ici."""

from datetime import timedelta

from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.formats import date_format, number_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.utils.translation import ngettext

from analytics import services as analyses
from core.graphes import anneau, courbe

PERIODES = (
    ("jour", _l("Aujourd’hui"), 1),
    ("7j", _l("7 jours"), 7),
    ("30j", _l("30 jours"), 30),
    ("90j", _l("90 jours"), 90),
)
PERIODE_DEFAUT = "7j"
PARTS_MAX = 5  # au-delà, les plus petites parts sont réunies : cinq tons distincts au plus
MONTANTS = ("accounts.voir_analytics", "accounts.voir_finance", "accounts.rapprocher_paiements")


def voit_montants(user):
    """Le chiffre d'affaires reste réservé aux droits qui l'ouvraient déjà (analyses et finance)."""
    return any(user.has_perm(p) for p in MONTANTS)


class Periode:
    """Période en dates locales, bornes incluses, et période précédente de même durée."""

    def __init__(self, cle=None, aujourdhui=None, defaut=PERIODE_DEFAUT):
        connues = {c: (titre, jours) for c, titre, jours in PERIODES}
        self.cle = cle if cle in connues else defaut
        self.titre, self.jours = connues[self.cle]
        fin = aujourdhui or timezone.localdate()
        self.bornes = (fin - timedelta(days=self.jours - 1), fin)
        self.avant = (self.bornes[0] - timedelta(days=self.jours), self.bornes[0] - timedelta(days=1))
        # Une courbe d'un seul point ne se lit pas : « Aujourd'hui » garde la semaine en toile de fond.
        self.trace = (fin - timedelta(days=max(self.jours, 7) - 1), fin)

    @property
    def choix(self):
        return [{"cle": c, "titre": t, "actif": c == self.cle} for c, t, _j in PERIODES]


def jours(bornes):
    return [bornes[0] + timedelta(days=i) for i in range((bornes[1] - bornes[0]).days + 1)]


def evolution(actuel, avant, note=""):
    """Écart en pourcentage avec la période précédente, ou None sans point de comparaison."""
    if not avant:
        return None
    part = round(100 * (actuel - avant) / avant, 1)
    sens = "hausse" if part > 0 else "baisse" if part < 0 else "stable"
    texte = f"{'+' if part > 0 else '−' if part < 0 else ''}{number_format(abs(part), 1)} %"
    return {"sens": sens, "texte": texte, "note": note or _("vs période précédente")}


def etincelle(valeurs):
    """Petite courbe sans échelle ; aucune quand la série est vide ou plate à zéro."""
    valeurs = list(valeurs)
    return courbe([("", v) for v in valeurs]) if len(valeurs) > 1 and any(valeurs) else None


def indicateur(nom, valeur, symbole, ton, **options):
    """Options : unite, url, evolution, serie, note, texte (valeur non numérique), etat (état, symbole, libellé)."""
    serie = options.pop("serie", None)
    return {"nom": nom, "valeur": valeur, "symbole": symbole, "ton": ton, "trace": etincelle(serie or [])} | options


# --- Ventes -----------------------------------------------------------------------------------------------------


def par_jour(qs, champ, bornes, valeur=None):
    """{jour: total} complété par des zéros, en dates locales."""
    lignes = qs.annotate(jour=TruncDate(champ)).values("jour").annotate(v=valeur or Count("pk")).order_by("jour")
    connus = {x["jour"]: x["v"] or 0 for x in lignes}
    return {j: connus.get(j, 0) for j in jours(bornes)}


CA = Sum(F("sous_total") - F("remise") + F("frais_livraison"))


def ventes(p):
    """Commandes payées et chiffre d'affaires (après remises, livraison comprise), avec la période précédente."""
    payees, avant = analyses.payees(p.bornes), analyses.payees(p.avant)
    return {
        "commandes": payees.count(),
        "commandes_avant": avant.count(),
        "ca": payees.aggregate(v=CA)["v"] or 0,
        "ca_avant": avant.aggregate(v=CA)["v"] or 0,
        "ca_jours": par_jour(analyses.payees(p.trace), "paye_le", p.trace, CA),
        "commandes_jours": par_jour(analyses.payees(p.trace), "paye_le", p.trace),
    }


def trace_jours(serie):
    """Courbe quotidienne ; sept repères au plus sur l'axe, toutes les valeurs restent dans le tableau équivalent."""
    n = len(serie)
    trace = courbe([(date_format(j, "D j" if n <= 7 else "j b"), v) for j, v in serie.items()])
    pas = -(-n // 7)
    for i, point in enumerate(trace["points"]):
        point["repere"] = n <= 7 or (n - 1 - i) % pas == 0
    return trace


def parts_bornees(parts):
    """Au plus PARTS_MAX parts, dans un ordre stable (celui reçu) : la couleur suit l'entité, jamais son rang."""
    parts = [(nom, v) for nom, v in parts if v]
    if len(parts) > PARTS_MAX:
        gardees = set(sorted(parts, key=lambda x: -x[1])[: PARTS_MAX - 1])
        reste = sum(v for x in parts if x not in gardees for v in x[1:])
        parts = [x for x in parts if x in gardees] + [(_("Autres"), reste)]
    return anneau(parts)


def categories_vendues(p):
    """Articles vendus par catégorie sur la période."""
    from orders.models import LigneCommande

    lignes = (
        LigneCommande.objects.filter(commande__in=analyses.payees(p.bornes))
        .values("variante__produit__categorie__nom", "variante__produit__categorie_id")
        .annotate(q=Sum("quantite"))
        .order_by("variante__produit__categorie_id")
    )
    return [(x["variante__produit__categorie__nom"] or _("Sans catégorie"), x["q"]) for x in lignes]


# --- Stock ------------------------------------------------------------------------------------------------------


def variantes_suivies():
    from catalog.models import Statut, Variante

    return Variante.objects.filter(actif=True, produit__statut=Statut.PUBLIE, produit__nature="simple")


def stock(p):
    """Disponible aujourd'hui ; l'historique vient du journal des mouvements (stock physique des mêmes références)."""
    from inventory.models import MouvementStock

    qs = variantes_suivies()
    t = qs.aggregate(physique=Sum("stock_physique"), reserve=Sum("stock_reserve"))
    physique, reserve = t["physique"] or 0, t["reserve"] or 0
    debut = min(p.bornes[0], p.trace[0])
    mouvements = MouvementStock.objects.filter(variante__in=qs, cree_le__date__gte=debut)
    variations = par_jour(mouvements, "cree_le", (debut, p.bornes[1]), Sum("quantite"))
    niveau, serie = physique, {}
    for j in reversed(variations):  # on remonte le journal : stock de fin de journée, jour par jour
        serie[j] = max(niveau, 0)
        niveau -= variations[j]
    ouverture = physique - sum(v for j, v in variations.items() if j >= p.bornes[0])
    return {
        "disponible": physique - reserve,
        "physique": physique,
        "reserve": reserve,
        "ouverture": max(ouverture, 0),
        "jours": [serie[j] for j in sorted(serie)],
        "ruptures": qs.filter(stock_physique__lte=F("stock_reserve")).count(),
        "bas": qs.filter(
            stock_physique__gt=F("stock_reserve"), stock_physique__lte=F("stock_reserve") + F("seuil_alerte")
        ).count(),
    }


# --- Command Center (W02) ---------------------------------------------------------------------------------------


def commandement(user, p, a_traiter, url):
    """Données de W02, chacune derrière le droit qui l'ouvrait déjà. `url` : fonction reverse."""
    donnees = {"kpis": [], "tendances": []}
    voit_ventes, montants = user.has_perm("accounts.voir_commandes"), voit_montants(user)
    v = ventes(p) if voit_ventes or montants else None
    s = stock(p) if user.has_perm("accounts.voir_stock") else None
    if montants:
        donnees["kpis"].append(
            indicateur(
                _("Chiffre d’affaires"),
                v["ca"],
                "e-pieces",
                "or",
                unite="FCFA",
                url=url("workshop:analytics") if user.has_perm("accounts.voir_analytics") else "",
                evolution=evolution(v["ca"], v["ca_avant"]),
                serie=v["ca_jours"].values(),
            )
        )
    if voit_ventes:
        donnees["kpis"].append(
            indicateur(
                _("Commandes payées"),
                v["commandes"],
                "e-sac",
                "violet",
                url=url("workshop:commandes") + "?file=payees",
                evolution=evolution(v["commandes"], v["commandes_avant"]),
                serie=v["commandes_jours"].values(),
            )
        )
    if s:
        donnees["kpis"].append(
            indicateur(
                _("Stock disponible"),
                s["disponible"],
                "w-cubes",
                "bleu",
                url=url("workshop:stock"),
                evolution=evolution(s["physique"], s["ouverture"], _("stock physique, vs début de période")),
                serie=s["jours"],
            )
        )
    total = sum(a["nombre"] for a in a_traiter.values())
    sujets = len(a_traiter)
    donnees["kpis"].append(
        indicateur(
            _("Alertes"),
            total,
            "i-alerte",
            "rouge" if total else "vert",
            url="#t-a-traiter",
            note=ngettext("%(n)d sujet à traiter", "%(n)d sujets à traiter", sujets) % {"n": sujets}
            if sujets
            else _("rien en attente"),
        )
    )
    if v and montants:
        donnees["courbe"] = {"cle": "ca", "trace": trace_jours(v["ca_jours"])}
    if v and voit_ventes:
        donnees["courbe_commandes"] = {"cle": "commandes", "trace": trace_jours(v["commandes_jours"])}
    if v:
        parts = categories_vendues(p)
        donnees["repartition"] = parts_bornees(parts)
        donnees["tendances"] += _tendances_ventes(p, v if montants else None, parts)
    if user.has_perm("accounts.gerer_catalogue") or s:
        dormants = produits_sans_vente()
        if dormants:
            donnees["tendances"].append(
                {
                    "symbole": "w-cible",
                    "ton": "violet",
                    "titre": ngettext("%(n)d produit à promouvoir", "%(n)d produits à promouvoir", dormants)
                    % {"n": dormants},
                    "note": _("Publiés et en stock, sans vente depuis 30 jours."),
                }
            )
    return donnees


def _tendances_ventes(p, v, parts):
    lignes = []
    ecart = evolution(v["ca"], v["ca_avant"]) if v else None
    if ecart:
        phrases = {
            "hausse": _("Votre chiffre d’affaires progresse par rapport à la période précédente."),
            "baisse": _("Votre chiffre d’affaires recule par rapport à la période précédente."),
            "stable": _("Votre chiffre d’affaires est stable par rapport à la période précédente."),
        }
        lignes.append(
            {
                "symbole": "e-courbe",
                "ton": "vert" if ecart["sens"] != "baisse" else "rouge",
                "titre": _("%(e)s de chiffre d’affaires") % {"e": ecart["texte"]},
                "note": phrases[ecart["sens"]],
            }
        )
    total = sum(q for _nom, q in parts)
    if total:
        nom, q = max(parts, key=lambda x: x[1])
        lignes.append(
            {
                "symbole": "w-etincelle",
                "ton": "or",
                "titre": _("%(c)s en tête des ventes") % {"c": nom},
                "note": _("%(p)d %% des articles vendus sur la période.") % {"p": round(100 * q / total)},
            }
        )
    return lignes


def produits_sans_vente(jours_=30):
    """Produits publiés, disponibles, sans aucune vente payée depuis `jours_` jours."""
    from orders.models import LigneCommande

    fin = timezone.localdate()
    vendus = LigneCommande.objects.filter(commande__in=analyses.payees((fin - timedelta(days=jours_ - 1), fin)))
    return (
        variantes_suivies()
        .filter(stock_physique__gt=F("stock_reserve"))
        .exclude(produit__in=vendus.values("variante__produit"))
        .values("produit")
        .distinct()
        .count()
    )
