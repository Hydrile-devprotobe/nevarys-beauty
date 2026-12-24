"""Lecture seule de l'écran W05 (Order & Care Center) : indicateurs, commande ouverte, suivi, SAV et priorités.

Les droits sont vérifiés par la vue. Aucun téléphone, courriel ni adresse n'est lu ici : les coordonnées restent sur la
fiche de la commande, pour les seuls rôles qui les voyaient déjà."""

from django.db.models import Count, Q
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.utils.translation import ngettext

from analytics import services as analyses
from orders.models import Commande, DemandeSAV, StatutLogistique, StatutSAV

from .indicateurs import CA, evolution, indicateur, par_jour

SAV_CLOS = (StatutSAV.CLOTUREE, StatutSAV.REFUSEE)
EN_ROUTE = Q(statut_logistique=StatutLogistique.EXPEDIEE, annulee_le__isnull=True)
INCIDENT = Q(statut_logistique=StatutLogistique.BLOQUEE, annulee_le__isnull=True)
SYMBOLES_SAV = {"retours": "i-boite", "echanges": "w-boucle", "remboursements": "e-pieces", "reclamations": "i-alerte"}


def commandes_kpis(p, montants, files, sav_ouverts):
    """`p` : période « jour » (évolution contre la veille, sept jours en toile de fond) ; `files` : nombre par file."""
    recues = par_jour(Commande.objects.filter(cree_le__date__range=p.trace), "cree_le", p.trace)
    veille, jour = p.avant[1], p.bornes[1]
    kpis = [
        indicateur(
            _("Commandes du jour"),
            recues[jour],
            "w-cube",
            "or",
            unite=ngettext("commande", "commandes", recues[jour]),
            url="?file=toutes",
            serie=list(recues.values()),
            evolution=evolution(recues[jour], recues[veille], _("vs hier")),
            note="" if recues[veille] else _("aucune hier"),
        )
    ]
    if montants:
        ca = par_jour(analyses.payees(p.trace), "paye_le", p.trace, CA)
        kpis.append(
            indicateur(
                _("CA du jour"),
                ca[jour],
                "i-panier",
                "violet",
                unite="FCFA",
                url="?file=payees",
                serie=list(ca.values()),
                evolution=evolution(ca[jour], ca[veille], _("vs hier")),
                note="" if ca[veille] else _("aucune vente hier"),
            )
        )
    else:
        n = files["apreparer"]
        kpis.append(
            indicateur(_("À préparer"), n, "w-cube", "violet", url="?file=apreparer", note=_("payées, à emballer"))
        )
    colis = files["enroute"]
    kpis.append(
        indicateur(
            _("Expéditions en cours"),
            colis,
            "i-camion",
            "violet",
            unite=_("colis"),
            url="?file=enroute",
            note=_("remis au transporteur") if colis else _("aucun colis en route"),
        )
    )
    kpis.append(
        indicateur(
            _("Tickets SAV ouverts"),
            sav_ouverts,
            "e-casque",
            "rouge" if sav_ouverts else "vert",
            unite=ngettext("ticket", "tickets", sav_ouverts),
            url=reverse("workshop:sav_liste"),
            note=_("à traiter") if sav_ouverts else _("aucun en attente"),
        )
    )
    return kpis


def sav_par_file(files_sav):
    """[{cle, libelle, nombre ouvert, symbole, url}] à partir des files existantes du SAV."""
    ouverts = dict(
        DemandeSAV.objects.exclude(statut__in=SAV_CLOS).order_by().values_list("type").annotate(n=Count("pk"))
    )
    return [
        {
            "cle": cle,
            "libelle": libelle,
            "nombre": sum(ouverts.get(t, 0) for t in types),
            "symbole": SYMBOLES_SAV[cle],
            "url": f"{reverse('workshop:sav_liste')}?file={cle}",
        }
        for cle, (libelle, types) in files_sav.items()
    ]


def priorites(files, sav):
    """Quatre priorités, dans l'ordre de gravité ; une ligne à zéro reste affichée, sans lien."""
    par_cle = {s["cle"]: s for s in sav}
    bloquees, a_verifier = files["bloquees"], files["averifier"]
    n = bloquees + a_verifier
    lignes = [
        (
            n,
            "i-alerte",
            "rouge",
            ngettext("%(n)d commande en incident", "%(n)d commandes en incident", n),
            _("Aucun incident"),
            "?file=bloquees" if bloquees else "?file=averifier",
        )
    ]
    for cle, un, plusieurs, vide in (
        (
            "remboursements",
            _l("%(n)d remboursement demandé"),
            _l("%(n)d remboursements demandés"),
            _l("Aucun remboursement demandé"),
        ),
        (
            "reclamations",
            _l("%(n)d réclamation à traiter"),
            _l("%(n)d réclamations à traiter"),
            _l("Aucune réclamation"),
        ),
        ("retours", _l("%(n)d retour à valider"), _l("%(n)d retours à valider"), _l("Aucun retour à valider")),
    ):
        s = par_cle[cle]
        lignes.append((s["nombre"], s["symbole"], "or", un if s["nombre"] == 1 else plusieurs, vide, s["url"]))
    return [
        {
            "symbole": symbole if n else "i-ok",
            "ton": ton if n else "vert",
            "titre": str(phrase) % {"n": n} if n else vide,
            "url": url if n else "",
        }
        for n, symbole, ton, phrase, vide, url in lignes
    ]


def suivi(c):
    """Cinq étapes d'une commande, d'après ses dates enregistrées : (libellé, symbole, date, état, note)."""
    prepare = next((e.cree_le for e in c.evenements.all() if e.type == "logistique_en_preparation"), None)
    partie = c.statut_logistique in (StatutLogistique.EXPEDIEE, StatutLogistique.LIVREE)
    etapes = [
        {"libelle": _("Commande reçue"), "symbole": "e-sac", "date": c.cree_le, "fait": True},
        {"libelle": _("Paiement confirmé"), "symbole": "w-carte", "date": c.paye_le, "fait": bool(c.paye_le)},
        {"libelle": _("Préparation"), "symbole": "w-cube", "date": prepare, "fait": partie},
        {"libelle": _("Expédition"), "symbole": "i-camion", "date": c.expediee_le, "fait": partie},
        {
            "libelle": _("Livraison"),
            "symbole": "i-suivi",
            "date": c.livree_le,
            "fait": c.statut_logistique == StatutLogistique.LIVREE,
        },
    ]
    courante = next((e for e in etapes if not e["fait"]), None)
    for e in etapes:
        e["courante"] = e is courante and not c.annulee_le
        if e["fait"]:
            e["note"] = "" if e["date"] else _("Faite")
        elif c.annulee_le:
            e["note"] = _("Sans objet : commande annulée")
        elif e["courante"] and c.statut_logistique == StatutLogistique.BLOQUEE:
            e["note"] = _("Bloquée : à rapprocher")
        elif e["courante"] and c.statut_logistique == StatutLogistique.EN_PREPARATION:
            e["note"] = _("En cours")
        else:
            e["note"] = _("À faire") if e["courante"] else _("En attente")
    return etapes
