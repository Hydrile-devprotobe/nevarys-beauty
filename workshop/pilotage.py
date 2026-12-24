"""Lecture seule des écrans W03 à W08 : filtres d'adresse et panneaux, calculés sur les données réelles.

Les droits sont vérifiés par la vue appelante ; ce module n'écrit rien et ne journalise rien."""

from datetime import timedelta
from urllib.parse import urlencode

from django.db.models import Count, F, Q
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from .indicateurs import indicateur, jours


def adresse(request, conserver, **changements):
    """« ?a=…&b=… » : paramètres conservés de l'adresse courante, avec les changements (None retire le paramètre)."""
    valeurs = {c: request.GET.get(c, "") for c in conserver} | changements
    return "?" + urlencode({c: v for c, v in valeurs.items() if v not in ("", None)})


def filtre(request, conserver, cle, libelle, symbole, choix, tous):
    """Filtre à liste de liens : `choix` [(valeur, titre)], `tous` titre sans filtre. Aucun script nécessaire."""
    courant = request.GET.get(cle, "")
    options = [{"titre": tous, "url": adresse(request, conserver, **{cle: None}), "actif": not courant}]
    valeur = tous
    for v, titre in choix:
        actif = str(v) == courant
        valeur = titre if actif else valeur
        options.append({"titre": titre, "url": adresse(request, conserver, **{cle: v}), "actif": actif})
    return {"libelle": libelle, "valeur": valeur, "symbole": symbole, "choix": options}


def cumul(qs, champ, nombre=30):
    """Total cumulé en fin de journée sur `nombre` jours, d'après une date de l'objet (petite courbe d'indicateur)."""
    fin = timezone.localdate()
    bornes = (fin - timedelta(days=nombre - 1), fin)
    dates = sorted(timezone.localdate(d) for d in qs.values_list(champ, flat=True) if d)
    sortie, n = [], 0
    for j in jours(bornes):
        while n < len(dates) and dates[n] <= j:
            n += 1
        sortie.append(n)
    return sortie


def recents(qs, champ, nombre=30):
    return qs.filter(**{f"{champ}__gte": timezone.now() - timedelta(days=nombre)}).count()


def _plus(n, phrase):
    return phrase % {"n": n} if n else ""


# --- W03 Product Atelier ------------------------------------------------------------------------------------------

STATUTS_PRODUIT = {"publie": ("ok", "i-ok"), "brouillon": ("info", "i-crayon"), "archive": ("neutre", "i-boite")}
VARIANTE_SUIVIE = Q(actif=True, produit__nature="simple")
STOCK = {
    "rupture": Q(stock_physique__lte=F("stock_reserve")),
    "bas": Q(stock_physique__gt=F("stock_reserve"), stock_physique__lte=F("stock_reserve") + F("seuil_alerte")),
}


def produits_en_alerte(etat):
    """Identifiants des produits publiés dont une variante en vente est en rupture ou sous son seuil."""
    from catalog.models import Variante

    etats = STOCK["rupture"] | STOCK["bas"] if etat == "faible" else STOCK[etat]
    return Variante.objects.filter(VARIANTE_SUIVIE, etats, produit__statut="publie").values("produit")


def atelier_kpis():
    from catalog.models import Collection, Produit

    publies, brouillons = Produit.objects.filter(statut="publie"), Produit.objects.filter(statut="brouillon")
    collections = Collection.objects.filter(statut="publie")
    faibles = Produit.objects.filter(pk__in=produits_en_alerte("faible")).count()
    return [
        indicateur(
            _("Produits publiés"),
            publies.count(),
            "w-cube",
            "or",
            url="?statut=publie",
            serie=cumul(publies, "publie_le"),
            note=_plus(recents(publies, "publie_le"), _("+%(n)d en 30 jours")) or _("visibles sur BEAUTY"),
        ),
        indicateur(
            _("Brouillons"),
            brouillons.count(),
            "e-document",
            "violet",
            url="?statut=brouillon",
            serie=cumul(brouillons, "cree_le"),
            note=_plus(recents(brouillons, "cree_le"), _("+%(n)d en 30 jours")) or _("à compléter"),
        ),
        indicateur(
            _("Collections"),
            collections.count(),
            "e-calque",
            "violet",
            url=reverse("workshop:collections"),
            note=_("publiées"),
        ),
        indicateur(
            _("Stock faible"),
            faibles,
            "i-alerte",
            "rouge" if faibles else "vert",
            url="?stock=faible",
            note=_("produits à réassortir") if faibles else _("rien à réassortir"),
        ),
    ]


def collections_en_vitrine(nombre=3):
    from catalog.models import Collection

    qs = Collection.objects.filter(statut="publie").select_related("visuel").annotate(nb=Count("produits"))
    sortie = []
    for c in qs.order_by("-mise_en_avant", "nom")[:nombre]:
        premier = None
        if not c.visuel_id:
            for p in c.produits.prefetch_related("images__media")[:1]:
                premier = next(iter(p.images.all()), None)
        sortie.append({"collection": c, "media": c.visuel or (premier.media if premier else None)})
    return sortie


def sante_catalogue(incompletes, sans_image, faibles):
    """Trois contrôles du catalogue ; chaque ligne ouvre la liste filtrée correspondante."""
    return [
        {
            "symbole": "i-alerte",
            "ton": "rouge" if incompletes else "vert",
            "titre": ngettext("%(n)d fiche incomplète", "%(n)d fiches incomplètes", incompletes) % {"n": incompletes}
            if incompletes
            else _("Toutes les fiches sont complètes"),
            "note": _("Informations exigées avant publication."),
            "url": "?statut=incomplet" if incompletes else "",
        },
        {
            "symbole": "i-image",
            "ton": "rouge" if sans_image else "vert",
            "titre": ngettext("%(n)d produit sans image", "%(n)d produits sans image", sans_image) % {"n": sans_image}
            if sans_image
            else _("Tous les produits ont une image"),
            "note": _("Une image principale est nécessaire."),
            "url": "?statut=sans_image" if sans_image else "",
        },
        {
            "symbole": "w-cube",
            "ton": "or" if faibles else "vert",
            "titre": ngettext("%(n)d produit en stock faible", "%(n)d produits en stock faible", faibles)
            % {"n": faibles}
            if faibles
            else _("Aucun stock faible"),
            "note": _("Disponible au plus égal au seuil d’alerte."),
            "url": "?stock=faible" if faibles else "",
        },
    ]


def fiche_apercu(produit, marche):
    """Panneau « Fiche produit » : contenu réel de la fiche, en lecture ; l'édition reste sur sa propre page."""
    variantes = list(produit.variantes.all())
    prix = {p.variante_id: p.montant for v in variantes for p in v.prix.all() if marche and p.marche_id == marche.pk}
    actives = [v for v in variantes if v.actif]
    montants = [prix[v.pk] for v in actives if v.pk in prix]
    disponible = sum(v.disponible for v in actives) if produit.nature == "simple" else None
    seuil = sum(v.seuil_alerte for v in actives)
    etat, symbole = STATUTS_PRODUIT[produit.statut]
    details = [
        (_("Marque"), produit.marque.nom if produit.marque_id else ""),
        (_("Famille"), produit.famille_olfactive.nom if produit.famille_olfactive_id else ""),
        (_("Format"), produit.concentration),
        (_("Nature"), produit.get_nature_display() if produit.nature != "simple" else ""),
    ]
    publie = produit.statut == "publie"
    campagnes = produit.campagnes.count()
    return {
        "produit": produit,
        "etat": etat,
        "symbole": symbole,
        "variantes": variantes,
        "images": list(produit.images.all()),
        "collections": list(produit.collections.all()),
        "prix": min(montants) if montants else None,
        "plusieurs_prix": len(set(montants)) > 1,
        "details": [(nom, v) for nom, v in details if v],
        "canaux": [
            {"nom": _("Boutique en ligne"), "actif": publie, "symbole": "i-boutique"},
            {"nom": _("Application mobile"), "actif": publie, "symbole": "i-telephone"},
            {"nom": _("Collections"), "actif": bool(produit.collections.all()), "symbole": "e-calque"},
            {"nom": _("Campagnes"), "actif": bool(campagnes), "symbole": "i-campagne"},
        ],
        "disponible": disponible,
        "seuil": seuil,
        # Repère : la jauge est pleine à quatre fois le seuil d'alerte.
        "niveau": min(100, round(100 * disponible / (4 * seuil))) if disponible is not None and seuil else None,
    }
