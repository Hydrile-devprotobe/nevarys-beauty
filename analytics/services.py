"""Moteur d'indicateurs (D12). Chaque indicateur a une définition écrite (`DEFINITIONS`) et se réconcilie avec les
données financières : le total encaissé des commandes payées doit égaler la somme des paiements vérifiés.

Conventions : période en dates locales (Africa/Douala), bornes incluses ; « commande payée » = paiement vérifié, non
annulée ; les cartes cadeaux vendues (commandes numériques) sont comptées à part, jamais dans le chiffre d'affaires
des marchandises (elles ne deviennent des ventes qu'à l'utilisation)."""

import csv
import io
import uuid
from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.translation import gettext as _

from orders.models import Commande, LigneCommande, Panier, StatutPaiement
from payments.models import Remboursement, StatutRemboursement, StatutTentative, TentativePaiement

DEFINITIONS = {
    "ca_brut": "Somme (sous-total + frais de livraison) des commandes payées de marchandises, avant remises.",
    "remises": "Somme des remises promotionnelles accordées sur ces commandes.",
    "rembourse": "Remboursements enregistrés (hors échoués) sur ces commandes.",
    "ca_net": "CA brut − remises − remboursements.",
    "encaisse": "Somme des paiements Mobile Money vérifiés (total après carte cadeau).",
    "carte": "Part réglée par carte cadeau (consommation d'un solde déjà encaissé à l'achat de la carte).",
    "panier_moyen": "CA brut − remises, divisé par le nombre de commandes payées (hors livraison).",
    "cartes_vendues": "Commandes numériques de cartes cadeaux payées (passif, pas du chiffre d'affaires).",
}


def periode(du=None, au=None, defaut_jours=30):
    """(début, fin) en dates locales ; valeurs invalides ou inversées ramenées à la période par défaut."""
    aujourdhui = timezone.localdate()

    def lire(valeur, repli):
        try:
            return date.fromisoformat(valeur) if valeur else repli
        except ValueError:
            return repli

    fin = min(lire(au, aujourdhui), aujourdhui)
    debut = lire(du, fin - timedelta(days=defaut_jours - 1))
    if debut > fin or (fin - debut).days > 730:
        debut = fin - timedelta(days=defaut_jours - 1)
    return debut, fin


def _bornes(p):
    tz = timezone.get_current_timezone()
    return (
        datetime.combine(p[0], time.min, tzinfo=tz),
        datetime.combine(p[1] + timedelta(days=1), time.min, tzinfo=tz),
    )


def payees(p, numerique=False):
    debut, fin = _bornes(p)
    return Commande.objects.filter(
        statut_paiement=StatutPaiement.PAYE,
        annulee_le__isnull=True,
        paye_le__gte=debut,
        paye_le__lt=fin,
        numerique=numerique,
    )


def _somme(qs, champ):
    return qs.aggregate(t=Sum(champ))["t"] or 0


def finances(p):
    qs = payees(p)
    brut = _somme(qs, F("sous_total") + F("frais_livraison"))
    remises = _somme(qs, "remise")
    rembourse = (
        Remboursement.objects.filter(commande__in=qs)
        .exclude(statut=StatutRemboursement.ECHOUE)
        .aggregate(t=Sum("montant"))["t"]
        or 0
    )
    n = qs.count()
    return {
        "commandes": n,
        "brut": brut,
        "remises": remises,
        "rembourse": rembourse,
        "net": brut - remises - rembourse,
        "encaisse": _somme(qs, "total"),
        "carte": _somme(qs, "carte_cadeau"),
        "panier_moyen": round((_somme(qs, F("sous_total") - F("remise"))) / n) if n else 0,
        "cartes_vendues": _somme(payees(p, numerique=True), "total"),
    }


def reconciliation(p):
    """Écart entre les totaux des commandes payées (toutes natures) et les paiements vérifiés de la période."""
    debut, fin = _bornes(p)
    commandes = Commande.objects.filter(
        statut_paiement=StatutPaiement.PAYE, annulee_le__isnull=True, paye_le__gte=debut, paye_le__lt=fin, total__gt=0
    )
    attendu = _somme(commandes, "total")
    verifie = _somme(
        TentativePaiement.objects.filter(commande__in=commandes, statut=StatutTentative.REUSSIE), "montant"
    )
    return {"attendu": attendu, "verifie": verifie, "ecart": attendu - verifie}


def _serie_ca(p):
    jours = (p[1] - p[0]).days + 1
    par_jour = {
        r["j"]: r["v"]
        for r in payees(p)
        .annotate(j=TruncDate("paye_le"))
        .values("j")
        .annotate(v=Sum(F("sous_total") - F("remise") + F("frais_livraison")))
        .order_by("j")
    }
    jours_liste = [p[0] + timedelta(days=i) for i in range(jours)]
    return [j.strftime("%d/%m") for j in jours_liste], [par_jour.get(j, 0) for j in jours_liste]


# --- Vues d'indicateurs (dictionnaire uniforme) ---


def _vue(titre, kpis, colonnes=(), lignes=(), serie=None, note=""):
    return {
        "titre": titre,
        "kpis": kpis,
        "colonnes": list(colonnes),
        "lignes": [list(x) for x in lignes],
        "serie": serie,
        "note": note,
    }


def apercu(p):
    f, r = finances(p), reconciliation(p)
    labels, valeurs = _serie_ca(p)
    return _vue(
        _("Vue d'ensemble"),
        [
            (_("Commandes payées"), f["commandes"], ""),
            (_("CA brut (FCFA)"), f["brut"], DEFINITIONS["ca_brut"]),
            (_("Remises (FCFA)"), f["remises"], DEFINITIONS["remises"]),
            (_("Remboursements (FCFA)"), f["rembourse"], DEFINITIONS["rembourse"]),
            (_("CA net (FCFA)"), f["net"], DEFINITIONS["ca_net"]),
            (_("Encaissé Mobile Money (FCFA)"), f["encaisse"], DEFINITIONS["encaisse"]),
            (_("Réglé par carte cadeau (FCFA)"), f["carte"], DEFINITIONS["carte"]),
            (_("Panier moyen (FCFA)"), f["panier_moyen"], DEFINITIONS["panier_moyen"]),
            (_("Cartes cadeaux vendues (FCFA)"), f["cartes_vendues"], DEFINITIONS["cartes_vendues"]),
            (
                _("Écart de réconciliation (FCFA)"),
                r["ecart"],
                _("Total des commandes payées moins paiements vérifiés : doit être 0."),
            ),
        ],
        ["Indicateur", "Valeur (FCFA)", "Définition"],
        [
            (_k, v, d)
            for _k, v, d in [
                (_("CA brut"), f["brut"], DEFINITIONS["ca_brut"]),
                (_("Remises"), f["remises"], DEFINITIONS["remises"]),
                (_("Remboursements"), f["rembourse"], DEFINITIONS["rembourse"]),
                (_("CA net"), f["net"], DEFINITIONS["ca_net"]),
                (_("Encaissé"), f["encaisse"], DEFINITIONS["encaisse"]),
                (_("Écart de réconciliation"), r["ecart"], "attendu − vérifié"),
            ]
        ],
        (labels, valeurs, "FCFA", _("CA du jour (produits après remise + livraison)")),
    )


def ventes(p):
    labels, valeurs = _serie_ca(p)
    jours_liste = [p[0] + timedelta(days=i) for i in range((p[1] - p[0]).days + 1)]
    n_par_jour = {
        r["j"]: r["n"] for r in payees(p).annotate(j=TruncDate("paye_le")).values("j").annotate(n=Count("id"))
    }
    return _vue(
        _("Ventes"),
        [
            (_("CA brut (FCFA)"), finances(p)["brut"], DEFINITIONS["ca_brut"]),
            (_("CA net (FCFA)"), finances(p)["net"], DEFINITIONS["ca_net"]),
        ],
        ["Jour", "Commandes payées", "CA du jour (FCFA)"],
        [(j.isoformat(), n_par_jour.get(j, 0), v) for j, v in zip(jours_liste, valeurs, strict=True)],
        (labels, valeurs, "FCFA", _("CA du jour")),
    )


def commandes(p):
    debut, fin = _bornes(p)
    qs = Commande.objects.filter(cree_le__gte=debut, cree_le__lt=fin, numerique=False)
    par_statut = list(qs.values_list("statut_paiement").annotate(n=Count("id")).order_by("-n"))
    livrees = qs.filter(livree_le__isnull=False, paye_le__isnull=False)
    delais = [(c.livree_le - c.paye_le).total_seconds() / 86400 for c in livrees]
    return _vue(
        _("Commandes"),
        [
            (_("Commandes créées"), qs.count(), ""),
            (_("Annulées"), qs.filter(annulee_le__isnull=False).count(), ""),
            (_("Délai moyen paiement → livraison (jours)"), round(sum(delais) / len(delais), 1) if delais else 0, ""),
        ],
        ["Statut de paiement", "Commandes"],
        [(dict(StatutPaiement.choices).get(s, s), n) for s, n in par_statut],
        (
            [dict(StatutPaiement.choices).get(s, s) for s, _n in par_statut],
            [n for _s, n in par_statut],
            "",
            _("Commandes par statut de paiement"),
        ),
    )


def produits(p):
    debut, fin = _bornes(p)
    lignes = (
        LigneCommande.objects.filter(
            commande__statut_paiement=StatutPaiement.PAYE,
            commande__annulee_le__isnull=True,
            commande__paye_le__gte=debut,
            commande__paye_le__lt=fin,
        )
        .values("produit_nom", "variante_libelle", "sku")
        .annotate(q=Sum("quantite"), ca=Sum("total"))
        .order_by("-ca")[:20]
    )
    top = list(lignes)
    return _vue(
        _("Produits"),
        [(_("Références vendues"), len(top), _("20 premières par chiffre d'affaires de ligne"))],
        ["Produit", "Variante", "SKU", "Quantité", "CA ligne (FCFA)"],
        [(x["produit_nom"], x["variante_libelle"], x["sku"], x["q"], x["ca"]) for x in top],
        (
            [x["sku"] for x in top[:10]],
            [x["ca"] for x in top[:10]],
            "FCFA",
            _("CA de ligne par référence (10 premières)"),
        ),
    )


def clients(p):
    from customers.models import Client

    debut, fin = _bornes(p)
    emails = list(payees(p).values_list("email", flat=True).distinct())
    emails_min = {e.lower() for e in emails}
    recurrents = 0
    for e in emails_min:
        if Commande.objects.filter(
            email__iexact=e, statut_paiement=StatutPaiement.PAYE, paye_le__lt=debut, numerique=False
        ).exists():
            recurrents += 1
    nouveaux = len(emails_min) - recurrents
    return _vue(
        _("Clients"),
        [
            (_("Acheteurs distincts"), len(emails_min), ""),
            (_("Nouveaux acheteurs"), nouveaux, _("Première commande payée dans la période")),
            (_("Acheteurs récurrents"), recurrents, _("Déjà acheteurs avant la période")),
            (
                _("Comptes créés"),
                Client.objects.filter(cree_le__gte=debut, cree_le__lt=fin, supprime_le__isnull=True).count(),
                "",
            ),
        ],
        ["Type d'acheteur", "Clients"],
        [("Nouveaux", nouveaux), ("Récurrents", recurrents)],
        (["Nouveaux", "Récurrents"], [nouveaux, recurrents], "", _("Acheteurs de la période")),
    )


def geographie(p):
    par_zone = list(
        payees(p)
        .values("zone_libelle")
        .annotate(n=Count("id"), ca=Sum(F("sous_total") - F("remise") + F("frais_livraison")))
        .order_by("-ca")
    )
    par_quartier = list(
        payees(p).values("zone_libelle", "quartier").annotate(n=Count("id"), ca=Sum("total")).order_by("-n")[:15]
    )
    return _vue(
        _("Géographie"),
        [(_("Villes servies"), len(par_zone), ""), (_("Quartiers (15 premiers)"), len(par_quartier), "")],
        ["Ville", "Quartier", "Commandes", "Encaissé (FCFA)"],
        [(x["zone_libelle"], x["quartier"], x["n"], x["ca"]) for x in par_quartier],
        ([x["zone_libelle"] for x in par_zone], [x["ca"] for x in par_zone], "FCFA", _("CA par ville")),
    )


def stocks(p):
    from catalog.models import Statut, Variante

    qs = Variante.objects.filter(actif=True, produit__statut=Statut.PUBLIE, produit__nature="simple")
    ruptures = qs.filter(stock_physique__lte=F("stock_reserve"))
    bas = qs.filter(stock_physique__gt=F("stock_reserve"), stock_physique__lte=F("seuil_alerte") + F("stock_reserve"))
    return _vue(
        _("Stocks"),
        [
            (_("Références actives"), qs.count(), ""),
            (_("En rupture"), ruptures.count(), _("Disponible nul")),
            (_("Stock bas"), bas.count(), _("Disponible ≤ seuil d'alerte")),
        ],
        ["SKU", "Produit", "Physique", "Réservé", "Seuil d'alerte"],
        [
            (v.sku, v.produit.nom, v.stock_physique, v.stock_reserve, v.seuil_alerte)
            for v in list(ruptures.select_related("produit")[:30]) + list(bas.select_related("produit")[:30])
        ],
        None,
        _("Instantané du jour : la période choisie ne s'applique pas au stock."),
    )


def paiements(p):
    debut, fin = _bornes(p)
    t = TentativePaiement.objects.filter(cree_le__gte=debut, cree_le__lt=fin)
    total = t.count()
    reussies = t.filter(statut=StatutTentative.REUSSIE).count()
    par_op = list(
        t.values("operateur").annotate(
            n=Count("id"),
            ok=Count("id", filter=Q(statut=StatutTentative.REUSSIE)),
            montant=Sum("montant", filter=Q(statut=StatutTentative.REUSSIE)),
        )
    )
    rec = reconciliation(p)
    return _vue(
        _("Paiements"),
        [
            (_("Tentatives"), total, ""),
            (_("Taux de réussite (%)"), round(reussies * 100 / total) if total else 0, ""),
            (
                _("À rapprocher"),
                t.filter(statut__in=[StatutTentative.INDETERMINEE, StatutTentative.INCOHERENTE]).count(),
                "",
            ),
            (_("Écart de réconciliation (FCFA)"), rec["ecart"], _("Doit être 0")),
        ],
        ["Opérateur", "Tentatives", "Réussies", "Encaissé (FCFA)"],
        [(x["operateur"], x["n"], x["ok"], x["montant"] or 0) for x in par_op],
        ([x["operateur"] for x in par_op], [x["montant"] or 0 for x in par_op], "FCFA", _("Encaissé par opérateur")),
    )


def fidelite(p):
    from giftcards.models import CarteCadeau, StatutCarte
    from loyalty import services as points
    from loyalty.models import Parrainage, StatutParrainage

    ind = points.indicateurs()
    debut, fin = _bornes(p)
    par = Parrainage.objects.filter(cree_le__gte=debut, cree_le__lt=fin)
    vivantes = CarteCadeau.objects.filter(statut=StatutCarte.ACTIVE)
    return _vue(
        _("Fidélité"),
        [
            (_("Points en circulation"), ind["en_circulation"], _("Instantané")),
            (_("Passif de points (FCFA)"), ind["passif_fcfa"], _("Points × valeur du point")),
            (_("Parrainages créés"), par.count(), ""),
            (_("Parrainages convertis"), par.filter(statut=StatutParrainage.CONVERTI).count(), ""),
            (_("Cartes cadeaux actives"), vivantes.count(), ""),
            (_("Solde des cartes actives (FCFA)"), _somme(vivantes, "solde"), _("Passif")),
        ],
        ["Indicateur", "Valeur"],
        [
            (_("Points gagnés (30 j)"), ind["gagnes_30j"]),
            (_("Points utilisés (30 j)"), ind["utilises_30j"]),
            (_("Points expirés (30 j)"), ind["expires_30j"]),
            (_("Points retirés (30 j)"), ind["retires_30j"]),
        ],
        None,
        _("Le programme et le parrainage peuvent être fermés : les chiffres reflètent ce qui a réellement eu lieu."),
    )


def conversions(p):
    debut, fin = _bornes(p)
    paniers = Panier.objects.filter(cree_le__gte=debut, cree_le__lt=fin).count()
    creees = Commande.objects.filter(cree_le__gte=debut, cree_le__lt=fin, numerique=False).count()
    payees_n = payees(p).count()
    return _vue(
        _("Conversions"),
        [
            (_("Paniers créés"), paniers, ""),
            (_("Commandes créées"), creees, ""),
            (_("Commandes payées"), payees_n, ""),
            (_("Panier → commande (%)"), round(creees * 100 / paniers) if paniers else 0, ""),
            (_("Commande → paiement (%)"), round(payees_n * 100 / creees) if creees else 0, ""),
        ],
        ["Étape", "Volume"],
        [(_("Paniers créés"), paniers), (_("Commandes créées"), creees), (_("Commandes payées"), payees_n)],
        ([_("Paniers"), _("Commandes"), _("Payées")], [paniers, creees, payees_n], "", _("Entonnoir de conversion")),
        _("Mesure côté serveur : les visites de pages ne sont pas suivies (aucun traceur)."),
    )


def campagnes(p):
    from campaigns.models import Campagne
    from promotions.models import Promotion, UtilisationPromotion

    debut, fin = _bornes(p)
    usages = list(
        UtilisationPromotion.objects.filter(cree_le__gte=debut, cree_le__lt=fin)
        .exclude(commande__statut_paiement__in=["echoue", "expire"])
        .values("promotion__nom", "promotion__type")
        .annotate(n=Count("id"), remise=Sum("montant"), ca=Sum("commande__total"))
        .order_by("-n")
    )
    camps = Campagne.objects.filter(debut__lt=fin, fin__gte=debut).count()
    return _vue(
        _("Performance des campagnes"),
        [
            (_("Campagnes éditoriales actives sur la période"), camps, ""),
            (_("Promotions utilisées"), len(usages), ""),
            (_("Promotions actives"), Promotion.objects.filter(statut="active").count(), ""),
        ],
        ["Promotion", "Type", "Utilisations", "Remises accordées (FCFA)", "Encaissé (FCFA)"],
        [(x["promotion__nom"], x["promotion__type"], x["n"], x["remise"], x["ca"]) for x in usages],
        None,
        _("Attribution par code promotionnel uniquement : le suivi UTM n'est pas relié aux commandes (aucun traceur)."),
    )


VUES = {
    "apercu": apercu,
    "ventes": ventes,
    "commandes": commandes,
    "produits": produits,
    "clients": clients,
    "geographie": geographie,
    "stocks": stocks,
    "paiements": paiements,
    "fidelite": fidelite,
    "conversions": conversions,
    "campagnes": campagnes,
}
LIBELLES = {
    "apercu": "Vue d'ensemble",
    "ventes": "Ventes",
    "commandes": "Commandes",
    "produits": "Produits",
    "clients": "Clients",
    "geographie": "Géographie",
    "stocks": "Stocks",
    "paiements": "Paiements",
    "fidelite": "Fidélité",
    "conversions": "Conversions",
    "campagnes": "Campagnes",
}


# --- Exports (CSV, PDF) -----------------------------------------------------------------------------------------------


def _cellule(valeur):
    """Neutralise l'injection de formules à l'ouverture dans un tableur."""
    texte = "" if valeur is None else str(valeur)
    return "'" + texte if texte[:1] in ("=", "+", "-", "@", "\t", "\r") else texte


def en_csv(cle, p):
    donnees = VUES[cle](p)
    flux = io.StringIO()
    flux.write("﻿")
    w = csv.writer(flux, delimiter=";")
    w.writerow([f"NÉVARYS — {donnees['titre']}", f"du {p[0]} au {p[1]}"])
    for libelle, valeur, _def in donnees["kpis"]:
        w.writerow([_cellule(libelle), valeur])
    w.writerow([])
    w.writerow([_cellule(c) for c in donnees["colonnes"]])
    for ligne in donnees["lignes"]:
        w.writerow([_cellule(c) for c in ligne])
    return flux.getvalue().encode("utf-8"), len(donnees["lignes"])


def en_pdf(cle, p):
    from orders import pdf

    donnees = VUES[cle](p)
    pages = [pdf._Page()]
    y = [pdf.HAUTEUR - pdf.MARGE]

    def ligne(texte, taille=10, gras=False, saut=15):
        if y[0] < pdf.MARGE + 20:
            pages.append(pdf._Page())
            y[0] = pdf.HAUTEUR - pdf.MARGE
        pages[-1].texte(pdf.MARGE, y[0], texte, taille, gras)
        y[0] -= saut

    ligne(f"NÉVARYS — {donnees['titre']}", 16, True, 24)
    ligne(f"Période : du {p[0]} au {p[1]} (heure de Douala) — document interne, indicateurs de gestion", 9, False, 20)
    for libelle, valeur, _def in donnees["kpis"]:
        ligne(f"{libelle} : {valeur}", 10, True)
    ligne("", saut=8)
    if donnees["colonnes"]:
        ligne(" | ".join(str(c) for c in donnees["colonnes"]), 9, True)
    for ligne_donnees in donnees["lignes"][:300]:
        for morceau in pdf._decouper(" | ".join(str(c) for c in ligne_donnees), 95) or [""]:
            ligne(morceau, 9, False, 12)
    return pdf._assembler(pages), len(donnees["lignes"])


def generer(cle, p, format_, utilisateur=None, planifie=None):
    from .models import ExportRapport

    if cle not in VUES:
        raise KeyError(cle)
    octets, lignes = en_csv(cle, p) if format_ == "csv" else en_pdf(cle, p)
    racine = settings.NEVARYS_RAPPORTS_ROOT
    racine.mkdir(parents=True, exist_ok=True)
    nom = uuid.uuid4().hex
    (racine / nom).write_bytes(octets)
    return ExportRapport.objects.create(
        vue=cle,
        format=format_,
        debut=p[0],
        fin=p[1],
        cle=nom,
        lignes=lignes,
        taille=len(octets),
        genere_par=utilisateur,
        planifie=planifie,
    )


def cycle(maintenant=None):
    """Tâche planifiée : génère les rapports échus puis reprogramme. Idempotente par prochain_le."""
    from loyalty.services import ajouter_mois

    from .models import Frequence, RapportPlanifie

    maintenant = maintenant or timezone.now()
    faits = 0
    for r in RapportPlanifie.objects.filter(actif=True, prochain_le__lte=maintenant):
        fin = timezone.localdate(maintenant) - timedelta(days=1)
        generer(r.vue, (fin - timedelta(days=r.jours - 1), fin), r.format, planifie=r)
        r.dernier_le = maintenant
        r.prochain_le = (
            ajouter_mois(r.prochain_le, 1) if r.frequence == Frequence.MENSUELLE else r.prochain_le + timedelta(days=7)
        )
        while r.prochain_le <= maintenant:  # rattrapage après une longue interruption : un seul rapport, pas une rafale
            r.prochain_le = (
                ajouter_mois(r.prochain_le, 1)
                if r.frequence == Frequence.MENSUELLE
                else r.prochain_le + timedelta(days=7)
            )
        r.save(update_fields=["dernier_le", "prochain_le"])
        faits += 1
    return {"rapports_generes": faits}
