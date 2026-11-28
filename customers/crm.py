"""CRM (D02) : contacts, agrégats et segmentation calculés depuis les commandes payées.

Aucun chiffre n'est dupliqué en base. Les commandes non payées n'entrent jamais dans les montants ni la fréquence.
Calcul à la volée : suffisant pour la recette ; à matérialiser au-delà de quelques dizaines de milliers de contacts.

Segments (précédence dans cet ordre) :
- prospect : compte client sans aucune commande payée ;
- vip : montant payé sur 12 mois ≥ NEVARYS_CRM_SEUIL_VIP (indicateur d'analyse, pas un avantage commercial) ;
- à réactiver : dernière commande payée il y a plus de NEVARYS_CRM_INACTIF_JOURS jours ;
- nouveau : une seule commande payée, de moins de NEVARYS_CRM_NOUVEAU_JOURS jours ;
- fidèle : au moins NEVARYS_CRM_FIDELE_COMMANDES commandes payées ;
- occasionnel : tous les autres.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Max, Min, Q, Sum
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from orders.models import Commande, DemandeSAV, LigneCommande

from .models import Client, Contact, NoteContact, TypeConsentement

SEGMENTS = {
    "vip": _("VIP"),
    "fidele": _("Fidèles"),
    "nouveau": _("Nouveaux"),
    "a_reactiver": _("À réactiver"),
    "occasionnel": _("Occasionnels"),
    "prospect": _("Prospects (compte sans achat)"),
}


def definitions_segments():
    return {
        "vip": _("Au moins %(n)s FCFA payés sur les 12 derniers mois.")
        % {"n": f"{settings.NEVARYS_CRM_SEUIL_VIP:,}".replace(",", " ")},
        "fidele": _("Au moins %(n)d commandes payées.") % {"n": settings.NEVARYS_CRM_FIDELE_COMMANDES},
        "nouveau": _("Une seule commande payée, il y a moins de %(j)d jours.")
        % {"j": settings.NEVARYS_CRM_NOUVEAU_JOURS},
        "a_reactiver": _("Dernière commande payée il y a plus de %(j)d jours.")
        % {"j": settings.NEVARYS_CRM_INACTIF_JOURS},
        "occasionnel": _("Les autres clients ayant payé au moins une commande."),
        "prospect": _("Compte client vérifié sans commande payée."),
    }


@dataclass
class Ligne:
    contact: Contact
    nom: str
    zone: str
    nb: int
    total: int
    total_12m: int
    premiere: object
    derniere: object
    segment: str
    compte: bool
    actualites: bool

    @property
    def panier_moyen(self):
        return round(self.total / self.nb) if self.nb else 0

    @property
    def jours(self):
        return (timezone.now() - self.derniere).days if self.derniere else None


def synchroniser():
    """Crée les contacts manquants (e-mails ayant payé, comptes vérifiés) et relie les comptes. Idempotent."""
    existants = set(Contact.objects.values_list("email", flat=True))
    emails = set(
        Commande.objects.filter(statut_paiement="paye")
        .annotate(cle=Lower("email"))
        .values_list("cle", flat=True)
        .distinct()
    )
    comptes = {c.email: c for c in Client.objects.filter(supprime_le__isnull=True, email_verifie_le__isnull=False)}
    Contact.objects.bulk_create(
        [Contact(email=e, client=comptes.get(e)) for e in (emails | set(comptes)) - existants], ignore_conflicts=True
    )
    for contact in Contact.objects.filter(client__isnull=True, email__in=list(comptes)):
        contact.client = comptes[contact.email]
        contact.save(update_fields=["client"])


def _agregats():
    an = timezone.now() - timedelta(days=365)
    lignes = (
        Commande.objects.filter(statut_paiement="paye")
        .annotate(cle=Lower("email"))
        .values("cle")
        .annotate(
            nb=Count("id"),
            montant=Sum("total"),
            montant_12m=Sum("total", filter=Q(paye_le__gte=an)),
            premiere=Min("paye_le"),
            derniere=Max("paye_le"),
        )
    )
    derniere = (
        Commande.objects.filter(statut_paiement="paye")
        .annotate(cle=Lower("email"))
        .order_by("cle", "-paye_le")
        .distinct("cle")
        .values_list("cle", "nom", "zone_libelle")
    )
    identite = {cle: (nom, zone) for cle, nom, zone in derniere}
    return {r["cle"]: {**r, "nom": identite[r["cle"]][0], "zone": identite[r["cle"]][1]} for r in lignes}


def segment_de(nb, total_12m, derniere, a_compte):
    if not nb:
        return "prospect"
    jours = (timezone.now() - derniere).days if derniere else 0
    if (total_12m or 0) >= settings.NEVARYS_CRM_SEUIL_VIP:
        return "vip"
    if jours > settings.NEVARYS_CRM_INACTIF_JOURS:
        return "a_reactiver"
    if nb == 1 and jours <= settings.NEVARYS_CRM_NOUVEAU_JOURS:
        return "nouveau"
    if nb >= settings.NEVARYS_CRM_FIDELE_COMMANDES:
        return "fidele"
    return "occasionnel"


def lignes():
    """Toutes les lignes CRM (hors profils clos), calculées maintenant."""
    synchroniser()
    agregats = _agregats()
    optin = {}
    for cid, accorde in (
        Client.objects.filter(consentements__type=TypeConsentement.ACTUALITES)
        .order_by("id", "-consentements__cree_le")
        .distinct("id")
        .values_list("id", "consentements__accorde")
    ):
        optin[cid] = accorde
    resultat = []
    for contact in Contact.objects.filter(profil_clos=False).select_related("client"):
        a = agregats.get(contact.email)
        nb = a["nb"] if a else 0
        derniere = a["derniere"] if a else None
        total_12m = (a["montant_12m"] or 0) if a else 0
        nom = a["nom"] if a else (contact.client.nom_affiche if contact.client else contact.email.split("@")[0])
        if contact.client and (contact.client.prenom or contact.client.nom):
            nom = contact.client.nom_affiche
        resultat.append(
            Ligne(
                contact=contact,
                nom=nom,
                zone=a["zone"] if a else "",
                nb=nb,
                total=(a["montant"] or 0) if a else 0,
                total_12m=total_12m,
                premiere=a["premiere"] if a else None,
                derniere=derniere,
                segment=segment_de(nb, total_12m, derniere, contact.client_id is not None),
                compte=contact.client_id is not None,
                actualites=bool(contact.client_id and optin.get(contact.client_id)),
            )
        )
    return resultat


def filtrer(toutes, *, segment="", zone="", compte="", actualites="", montant_min=None, recherche=""):
    sortie = toutes
    if segment in SEGMENTS:
        sortie = [x for x in sortie if x.segment == segment]
    if zone:
        sortie = [x for x in sortie if x.zone == zone]
    if compte == "oui":
        sortie = [x for x in sortie if x.compte]
    elif compte == "non":
        sortie = [x for x in sortie if not x.compte]
    if actualites == "oui":
        sortie = [x for x in sortie if x.actualites]
    if montant_min:
        sortie = [x for x in sortie if x.total_12m >= montant_min]
    if recherche:
        q = recherche.lower()
        sortie = [x for x in sortie if q in x.nom.lower() or q in x.contact.email]
    return sorted(sortie, key=lambda x: (-(x.derniere.timestamp() if x.derniere else 0), x.contact.pk))


def agregats_segments(toutes=None):
    """Effectifs et montants par segment : aucune donnée nominative (consultable par Catalogue et Communication)."""
    toutes = lignes() if toutes is None else toutes
    sortie = []
    for cle, libelle in SEGMENTS.items():
        membres = [x for x in toutes if x.segment == cle]
        total = sum(x.total for x in membres)
        sortie.append(
            {
                "cle": cle,
                "libelle": libelle,
                "definition": definitions_segments()[cle],
                "effectif": len(membres),
                "total": total,
                "panier_moyen": round(total / sum(x.nb for x in membres)) if sum(x.nb for x in membres) else 0,
                "avec_compte": sum(1 for x in membres if x.compte),
                "actualites": sum(1 for x in membres if x.actualites),
            }
        )
    return sortie


def zones_connues(toutes):
    return sorted({x.zone for x in toutes if x.zone})


# --- Fiche -----------------------------------------------------------------------------------------------


def commandes_du_contact(contact):
    return Commande.objects.filter(email__iexact=contact.email).prefetch_related("lignes").order_by("-cree_le")


def preferences(contact):
    """Affinités déduites des achats payés et des favoris : catégories, marques, familles olfactives, produits."""
    lignes_payees = LigneCommande.objects.filter(
        commande__email__iexact=contact.email, commande__statut_paiement="paye"
    ).select_related(
        "variante__produit__categorie", "variante__produit__marque", "variante__produit__famille_olfactive"
    )
    categories, marques, familles, produits = Counter(), Counter(), Counter(), Counter()
    for ligne in lignes_payees:
        p = ligne.variante.produit
        categories[p.categorie.nom] += ligne.quantite
        if p.marque_id:
            marques[p.marque.nom] += ligne.quantite
        if p.famille_olfactive_id:
            familles[p.famille_olfactive.nom] += ligne.quantite
        produits[p.nom] += ligne.quantite
    return {
        "categories": categories.most_common(3),
        "marques": marques.most_common(3),
        "familles": familles.most_common(3),
        "produits": produits.most_common(5),
        "favoris": contact.client.favoris.count() if contact.client else 0,
    }


def preferences_agregees(toutes):
    """Préférences cumulées de tous les contacts profilés : aucune donnée nominative."""
    emails = [x.contact.email for x in toutes if x.nb]
    lignes_payees = (
        LigneCommande.objects.annotate(cle=Lower("commande__email"))
        .filter(commande__statut_paiement="paye", cle__in=emails)
        .select_related(
            "variante__produit__categorie", "variante__produit__marque", "variante__produit__famille_olfactive"
        )
    )
    categories, marques, familles = Counter(), Counter(), Counter()
    for ligne in lignes_payees:
        p = ligne.variante.produit
        categories[p.categorie.nom] += ligne.quantite
        if p.marque_id:
            marques[p.marque.nom] += ligne.quantite
        if p.famille_olfactive_id:
            familles[p.famille_olfactive.nom] += ligne.quantite
    comptes = [x for x in toutes if x.compte]
    return {
        "categories": categories.most_common(8),
        "marques": marques.most_common(8),
        "familles": familles.most_common(8),
        "nb_comptes": len(comptes),
        "nb_actualites": sum(1 for x in comptes if x.actualites),
    }


def interactions(contact):
    """Chronologie des échanges : commandes, paiements, SAV, avis, notes, compte. Du plus récent au plus ancien."""
    from reviews.models import Avis

    evenements = []
    for c in commandes_du_contact(contact):
        evenements.append((c.cree_le, "commande", f"Commande {c.reference} créée ({c.total} FCFA)"))
        if c.paye_le:
            evenements.append((c.paye_le, "paiement", f"Paiement confirmé · {c.reference}"))
    for d in DemandeSAV.objects.filter(commande__email__iexact=contact.email):
        evenements.append((d.cree_le, "sav", f"Demande SAV {d.numero} ({d.get_type_display()})"))
    for a in Avis.objects.filter(ligne__commande__email__iexact=contact.email):
        evenements.append((a.cree_le, "avis", f"Avis {a.note}/5 déposé ({a.get_statut_display()})"))
    for n in contact.notes.all():
        evenements.append((n.cree_le, "note", "Note interne ajoutée"))
    if contact.client:
        evenements.append((contact.client.cree_le, "compte", "Compte client créé"))
        if contact.client.email_verifie_le:
            evenements.append((contact.client.email_verifie_le, "compte", "E-mail vérifié"))
    return sorted(evenements, key=lambda e: e[0], reverse=True)


def clore_profil(email):
    """Suppression du compte : le contact n'est plus profilé et ses notes internes sont effacées."""
    contact, _cree = Contact.objects.get_or_create(email=email)
    NoteContact.objects.filter(contact=contact).delete()
    contact.profil_clos, contact.client = True, None
    contact.save(update_fields=["profil_clos", "client"])
