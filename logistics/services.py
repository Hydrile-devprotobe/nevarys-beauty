"""Logistique avancée (D15). Aucune écriture directe du stock : tout passe par `inventory.services.ajuster` (mouvements
motivés). Aucune commande fournisseur automatique."""

import csv
import io
import math
import re
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from catalog.models import Categorie, Prix, Produit, Statut, Variante, marche_actif
from inventory import services as stock
from inventory.models import TypeMouvement
from operations.models import AuditEvent, journaliser
from orders.models import LigneCommande, StatutPaiement

from .models import (
    ITEMS_CHECKLIST,
    ChecklistPreparation,
    DemandeReappro,
    ImportProduits,
    Inventaire,
    LigneInventaire,
    ParametresLogistique,
    StatutDemande,
    StatutInventaire,
)


class LogistiqueRefusee(Exception):
    pass


# --- Checklist de préparation (W051) -------------------------------------------------------------------------------


def checklist_de(commande):
    checklist, _cree = ChecklistPreparation.objects.get_or_create(commande=commande)
    return checklist


def progression(commande):
    items = checklist_de(commande).items
    faits = sum(1 for cle, _l in ITEMS_CHECKLIST if items.get(cle, {}).get("fait"))
    return faits, len(ITEMS_CHECKLIST)


def complete(commande):
    faits, total = progression(commande)
    return faits == total


@transaction.atomic
def cocher(commande, cle, fait, utilisateur):
    if cle not in dict(ITEMS_CHECKLIST):
        raise LogistiqueRefusee(_("Point de contrôle inconnu."))
    checklist = ChecklistPreparation.objects.select_for_update().get_or_create(commande=commande)[0]
    checklist.items[cle] = (
        {"fait": True, "par": utilisateur.get_username(), "le": timezone.now().isoformat()} if fait else {"fait": False}
    )
    checklist.save()
    journaliser(
        AuditEvent.Action.LOGISTIQUE,
        acteur=utilisateur,
        cible=commande,
        evenement="checklist",
        point=cle,
        fait=bool(fait),
    )


def verifier_expedition(commande):
    """Lève LogistiqueRefusee si la Direction a rendu la checklist obligatoire et qu'elle est incomplète."""
    if ParametresLogistique.charger().checklist_obligatoire and not complete(commande):
        raise LogistiqueRefusee(_("La checklist de préparation doit être complète avant l'expédition."))


# --- Inventaire physique (W044) ------------------------------------------------------------------------------------


def variantes_inventoriables():
    return Variante.objects.filter(actif=True, produit__nature="simple").select_related("produit").order_by("sku")


@transaction.atomic
def ouvrir_inventaire(utilisateur, note=""):
    if Inventaire.objects.filter(statut=StatutInventaire.OUVERT).exists():
        raise LogistiqueRefusee(_("Un inventaire est déjà en cours : clôturez-le d'abord."))
    inventaire = Inventaire.objects.create(cree_par=utilisateur, note=note[:200])
    LigneInventaire.objects.bulk_create(
        [
            LigneInventaire(inventaire=inventaire, variante=v, theorique=v.stock_physique)
            for v in variantes_inventoriables()
        ]
    )
    journaliser(AuditEvent.Action.LOGISTIQUE, acteur=utilisateur, cible=inventaire, evenement="inventaire_ouvert")
    return inventaire


@transaction.atomic
def saisir(inventaire, comptes, motifs, utilisateur):
    """Enregistre les quantités comptées (`comptes` : {ligne_id: texte}) et les motifs. Rien ne touche au stock."""
    inventaire = Inventaire.objects.select_for_update().get(pk=inventaire.pk)
    if inventaire.statut != StatutInventaire.OUVERT:
        raise LogistiqueRefusee(_("Cet inventaire est clos."))
    for ligne in inventaire.lignes.select_for_update():
        brut = (comptes.get(str(ligne.pk)) or "").strip()
        if brut != "":
            try:
                valeur = int(brut)
            except ValueError as exc:
                raise LogistiqueRefusee(_("Quantité invalide pour %(s)s.") % {"s": ligne.variante.sku}) from exc
            if valeur < 0:
                raise LogistiqueRefusee(_("Quantité négative pour %(s)s.") % {"s": ligne.variante.sku})
            ligne.compte = valeur
        elif str(ligne.pk) in comptes:
            ligne.compte = None
        ligne.motif = (motifs.get(str(ligne.pk)) or ligne.motif or "")[:200]
        ligne.save(update_fields=["compte", "motif"])


@transaction.atomic
def clore(inventaire, utilisateur):
    """Applique les écarts par mouvements motivés. Écart sans motif refusé ; écart au-delà du seuil réservé à la
    Direction ; tout ou rien. L'écart se calcule sur le théorique à l'ouverture : les ventes survenues entre-temps
    ne sont ni perdues ni comptées deux fois."""
    inventaire = Inventaire.objects.select_for_update().get(pk=inventaire.pk)
    if inventaire.statut != StatutInventaire.OUVERT:
        raise LogistiqueRefusee(_("Cet inventaire est déjà clos."))
    seuil = ParametresLogistique.charger().seuil_ecart_validation
    peut_valider = utilisateur.has_perm("accounts.valider_inventaire")
    a_appliquer = []
    for ligne in inventaire.lignes.select_related("variante"):
        if ligne.compte is None or ligne.ecart == 0:
            continue
        if not ligne.motif.strip():
            raise LogistiqueRefusee(_("Motif obligatoire pour l'écart de %(s)s.") % {"s": ligne.variante.sku})
        if abs(ligne.ecart) > seuil and not peut_valider:
            raise LogistiqueRefusee(
                _("L'écart de %(s)s (%(e)+d) dépasse %(n)d unités : la Direction doit clore cet inventaire.")
                % {"s": ligne.variante.sku, "e": ligne.ecart, "n": seuil}
            )
        a_appliquer.append(ligne)
    for ligne in a_appliquer:
        try:
            stock.ajuster(
                ligne.variante_id,
                ligne.ecart,
                TypeMouvement.CORRECTION,
                f"Inventaire #{inventaire.pk} : {ligne.motif}",
                auteur=utilisateur,
            )
        except ValidationError as exc:
            raise LogistiqueRefusee(f"{ligne.variante.sku} : {'; '.join(exc.messages)}") from exc
    inventaire.statut, inventaire.clos_par, inventaire.clos_le = StatutInventaire.CLOS, utilisateur, timezone.now()
    inventaire.save()
    journaliser(
        AuditEvent.Action.LOGISTIQUE,
        acteur=utilisateur,
        cible=inventaire,
        evenement="inventaire_clos",
        ecarts=len(a_appliquer),
    )
    return len(a_appliquer)


# --- Réapprovisionnement (W046) ------------------------------------------------------------------------------------


def suggestions(maintenant=None):
    """Variantes à réapprovisionner, de la plus urgente à la moins urgente. Simple et vérifiable :
    vitesse = ventes payées des 30 derniers jours / 30 ; cible = vitesse × jours de couverture + seuil d'alerte."""
    maintenant = maintenant or timezone.now()
    parametres = ParametresLogistique.charger()
    vendus = dict(
        LigneCommande.objects.filter(
            commande__statut_paiement=StatutPaiement.PAYE,
            commande__annulee_le__isnull=True,
            commande__paye_le__gte=maintenant - timedelta(days=30),
        )
        .values_list("variante_id")
        .annotate(q=Sum("quantite"))
    )
    en_cours = dict(
        DemandeReappro.objects.filter(statut__in=[StatutDemande.PROPOSEE, StatutDemande.COMMANDEE])
        .values_list("variante_id")
        .annotate(q=Sum("quantite"))
    )
    lignes = []
    for v in variantes_inventoriables().filter(produit__statut=Statut.PUBLIE):
        dispo = max(0, v.stock_physique - v.stock_reserve)
        vitesse = vendus.get(v.pk, 0) / 30
        cible = math.ceil(vitesse * parametres.jours_couverture) + v.seuil_alerte
        deja = en_cours.get(v.pk, 0)
        manque = cible - dispo - deja
        jours_restants = None if vitesse == 0 else round(dispo / vitesse, 1)
        urgent = dispo <= v.seuil_alerte or (jours_restants is not None and jours_restants < 14)
        if urgent and manque > 0:
            lignes.append(
                {
                    "variante": v,
                    "dispo": dispo,
                    "vitesse": round(vitesse, 2),
                    "jours_restants": jours_restants,
                    "cible": cible,
                    "deja": deja,
                    "suggere": manque,
                }
            )
    lignes.sort(key=lambda x: (x["jours_restants"] if x["jours_restants"] is not None else 10**6, x["dispo"]))
    return lignes


@transaction.atomic
def creer_demande(variante_id, quantite, utilisateur, note=""):
    if quantite < 1 or quantite > 100000:
        raise LogistiqueRefusee(_("Quantité invalide."))
    variante = Variante.objects.get(pk=variante_id)
    demande = DemandeReappro.objects.create(variante=variante, quantite=quantite, note=note[:200], cree_par=utilisateur)
    journaliser(
        AuditEvent.Action.LOGISTIQUE, acteur=utilisateur, cible=demande, evenement="reappro_proposee", sku=variante.sku
    )
    return demande


TRANSITIONS = {
    StatutDemande.PROPOSEE: (StatutDemande.COMMANDEE, StatutDemande.ANNULEE),
    StatutDemande.COMMANDEE: (StatutDemande.RECUE, StatutDemande.ANNULEE),
}


@transaction.atomic
def changer_demande(demande, statut, utilisateur):
    demande = DemandeReappro.objects.select_for_update().get(pk=demande.pk)
    if statut not in TRANSITIONS.get(demande.statut, ()):
        raise LogistiqueRefusee(_("Changement d'état impossible."))
    demande.statut = statut
    demande.save(update_fields=["statut", "maj_le"])
    journaliser(AuditEvent.Action.LOGISTIQUE, acteur=utilisateur, cible=demande, evenement=f"reappro_{statut}")
    return demande


def suggestions_csv():
    flux = io.StringIO()
    flux.write("﻿")
    w = csv.writer(flux, delimiter=";")
    w.writerow(
        [
            "SKU",
            "Produit",
            "Disponible",
            "Ventes/jour (30 j)",
            "Jours restants",
            "Cible",
            "Déjà en cours",
            "Quantité suggérée",
        ]
    )
    for s in suggestions():
        v = s["variante"]
        w.writerow(
            [
                v.sku,
                v.produit.nom,
                s["dispo"],
                s["vitesse"],
                s["jours_restants"] if s["jours_restants"] is not None else "",
                s["cible"],
                s["deja"],
                s["suggere"],
            ]
        )
    return flux.getvalue().encode()


# --- Import produits contrôlé (W025) ---------------------------------------------------------------------------------

COLONNES = ("slug", "nom", "categorie", "accroche", "sku", "contenance", "prix")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SKU = re.compile(r"^[A-Z0-9][A-Z0-9-]{1,38}$")
MAX_LIGNES, MAX_OCTETS = 500, 2 * 1024 * 1024


def analyser(fichier, utilisateur):
    """Étape 1 : lecture et validation complètes, aucune écriture catalogue. Retourne le journal d'import."""
    if fichier.size > MAX_OCTETS:
        raise LogistiqueRefusee(_("Fichier trop lourd : 2 Mo au maximum."))
    try:
        texte = fichier.read().decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise LogistiqueRefusee(_("Le fichier doit être encodé en UTF-8.")) from exc
    delimiteur = ";" if texte.split("\n", 1)[0].count(";") >= texte.split("\n", 1)[0].count(",") else ","
    lecteur = csv.DictReader(io.StringIO(texte), delimiter=delimiteur)
    if lecteur.fieldnames is None or [c.strip().lower() for c in lecteur.fieldnames] != list(COLONNES):
        raise LogistiqueRefusee(_("Colonnes attendues, dans cet ordre : %(c)s.") % {"c": ", ".join(COLONNES)})
    categories = {c.slug for c in Categorie.objects.all()}
    slugs_existants = set(Produit.objects.values_list("slug", flat=True))
    skus_existants = set(Variante.objects.values_list("sku", flat=True))
    lignes, erreurs, vus_sku, noms_par_slug = [], [], set(), {}
    for numero, brut in enumerate(lecteur, start=2):
        if len(lignes) + len(erreurs) >= MAX_LIGNES:
            erreurs.append(
                {"ligne": numero, "erreur": _("Plus de %(n)d lignes : découpez le fichier.") % {"n": MAX_LIGNES}}
            )
            break
        ligne = {k.strip().lower(): (v or "").strip() for k, v in brut.items() if k}
        problemes = []
        if not SLUG.match(ligne.get("slug", "")):
            problemes.append(_("identifiant (slug) invalide"))
        elif ligne["slug"] in slugs_existants:
            problemes.append(_("ce produit existe déjà : l'import ne modifie jamais un produit existant"))
        if not ligne.get("nom") or len(ligne["nom"]) > 120:
            problemes.append(_("nom manquant ou trop long"))
        if ligne.get("categorie") not in categories:
            problemes.append(_("catégorie inconnue"))
        if len(ligne.get("accroche", "")) > 200:
            problemes.append(_("description courte trop longue"))
        sku = ligne.get("sku", "").upper()
        if not SKU.match(sku):
            problemes.append(_("SKU invalide"))
        elif sku in skus_existants or sku in vus_sku:
            problemes.append(_("SKU déjà utilisé"))
        if not ligne.get("prix", "").isdigit() or int(ligne["prix"]) < 1:
            problemes.append(_("prix invalide (entier en FCFA, au moins 1)"))
        if ligne.get("slug") in noms_par_slug and noms_par_slug[ligne["slug"]] != ligne.get("nom"):
            problemes.append(_("le nom diffère d'une ligne précédente du même produit"))
        if problemes:
            erreurs.append({"ligne": numero, "erreur": "; ".join(str(p) for p in problemes)})
            continue
        vus_sku.add(sku)
        noms_par_slug[ligne["slug"]] = ligne["nom"]
        lignes.append({**ligne, "sku": sku, "prix": int(ligne["prix"])})
    if not lignes and not erreurs:
        raise LogistiqueRefusee(_("Le fichier ne contient aucune ligne."))
    return ImportProduits.objects.create(
        nom_fichier=(fichier.name or "import.csv")[:120], lignes=lignes, erreurs=erreurs, par=utilisateur
    )


@transaction.atomic
def appliquer(import_, utilisateur):
    """Étape 2 : tout ou rien. Refusée s'il reste des erreurs ; ne publie jamais (tout reste en brouillon)."""
    import_ = ImportProduits.objects.select_for_update().get(pk=import_.pk)
    if import_.statut != "analyse":
        raise LogistiqueRefusee(_("Cet import a déjà été traité."))
    if import_.erreurs:
        raise LogistiqueRefusee(
            _("Corrigez les erreurs du fichier puis relancez l'analyse : rien n'est importé partiellement.")
        )
    marche = marche_actif()
    produits, variantes = {}, 0
    for ligne in import_.lignes:
        if Produit.objects.filter(slug=ligne["slug"]).exists() and ligne["slug"] not in produits:
            raise LogistiqueRefusee(
                _("Le produit %(s)s existe maintenant : relancez l'analyse.") % {"s": ligne["slug"]}
            )
        if ligne["slug"] not in produits:
            produits[ligne["slug"]] = Produit.objects.create(
                slug=ligne["slug"],
                nom=ligne["nom"],
                accroche=ligne["accroche"],
                categorie=Categorie.objects.get(slug=ligne["categorie"]),
                statut=Statut.BROUILLON,
            )
        variante = Variante.objects.create(
            produit=produits[ligne["slug"]], sku=ligne["sku"], contenance=ligne["contenance"]
        )
        Prix.objects.create(variante=variante, marche=marche, montant=ligne["prix"])
        variantes += 1
    import_.statut, import_.produits_crees, import_.variantes_creees, import_.applique_le = (
        "applique",
        len(produits),
        variantes,
        timezone.now(),
    )
    import_.save()
    journaliser(
        AuditEvent.Action.LOGISTIQUE,
        acteur=utilisateur,
        cible=import_,
        evenement="import_applique",
        produits=len(produits),
        variantes=variantes,
    )
    return import_
