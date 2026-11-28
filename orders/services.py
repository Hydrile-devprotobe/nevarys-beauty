"""Services de commande communs à BEAUTY web et à l'API mobile.

Création : transaction courte, variantes verrouillées dans l'ordre des clés
primaires (pas d'interblocage entre deux paniers), réservation du stock,
montants figés et référence marchande persistée AVANT tout appel réseau.
"""

import base64
import hashlib
import hmac
import secrets
import unicodedata
from dataclasses import dataclass
from datetime import timedelta

import phonenumbers
from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.translation import gettext as _

from catalog.models import ClasseFiscale, Prix, Statut, Variante, ZoneLivraison
from catalog.templatetags.catalogue import fcfa
from inventory.models import MouvementStock, TypeMouvement

from .models import (
    Commande,
    EvenementCommande,
    LigneCommande,
    LignePanier,
    Panier,
    Politique,
    Reservation,
    StatutLogistique,
    StatutPaiement,
    StatutReservation,
    TypePolitique,
)

ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
QUANTITE_MAX = 10


class CommandeRefusee(Exception):
    """Refus sans opération financière. code : prix, stock ou coordonnees."""

    def __init__(self, code, message, champs=None):
        super().__init__(message)
        self.code, self.message, self.champs = code, message, champs or {}


@dataclass
class Coordonnees:
    nom: str
    telephone: str
    email: str
    zone: str
    quartier: str
    repere: str = ""


@dataclass
class LigneDemandee:
    sku: str
    quantite: int
    prix_attendu: int | None = None


# --- Jetons de suivi --------------------------------------------------------


def jeton_de(commande):
    """Jeton opaque, dérivé du secret serveur et d'un sel propre à la commande.

    Seule son empreinte est stockée : la base seule ne permet pas de suivre
    une commande. Le même jeton est rendu lors d'un rejeu idempotent.
    """
    brut = hmac.new(
        settings.SECRET_KEY.encode(), f"nevarys-suivi:{commande.id}:{commande.jeton_sel}".encode(), hashlib.sha256
    ).digest()
    return base64.urlsafe_b64encode(brut).decode().rstrip("=")


def empreinte_jeton(jeton):
    return hashlib.sha256(jeton.encode()).hexdigest()


def commande_par_jeton(jeton):
    if not jeton or len(jeton) > 64:
        return None
    commande = Commande.objects.filter(jeton_empreinte=empreinte_jeton(jeton)).first()
    if commande is None or not hmac.compare_digest(jeton_de(commande), jeton):
        return None
    return commande


# --- Coordonnées ---------------------------------------------------------------


def _normaliser_texte(valeur):
    sans_accents = unicodedata.normalize("NFKD", valeur).encode("ascii", "ignore").decode()
    return " ".join(sans_accents.lower().replace("-", " ").split())


def telephone_e164(valeur, region="CM"):
    """Numéro camerounais valide (libphonenumber), au format E.164 (+237…)."""
    try:
        numero = phonenumbers.parse((valeur or "").strip(), region)
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_valid_number(numero) or phonenumbers.region_code_for_number(numero) != region:
        return None
    return phonenumbers.format_number(numero, phonenumbers.PhoneNumberFormat.E164)


def valider_coordonnees(marche, c: Coordonnees):
    erreurs = {}
    zone = ZoneLivraison.objects.livrables(marche).filter(slug=c.zone).first()
    if zone is None:
        erreurs["zone"] = _("Choisissez une ville de livraison desservie.")
    quartier = None
    if zone is not None:
        connus = {_normaliser_texte(q): q for q in zone.quartiers}
        quartier = connus.get(_normaliser_texte(c.quartier or "")) if connus else (c.quartier or "").strip() or None
        if not quartier:
            erreurs["quartier"] = _("Nous ne livrons pas encore ce quartier. Quartiers desservis : %(q)s.") % {
                "q": ", ".join(zone.quartiers)
            }
    telephone = telephone_e164(c.telephone, marche.code)
    if not telephone:
        erreurs["telephone"] = _("Saisissez un numéro camerounais valide, par exemple 6 99 00 00 00.")
    nom = " ".join((c.nom or "").split())
    if len(nom) < 2:
        erreurs["nom"] = _("Indiquez votre nom complet.")
    email = (c.email or "").strip().lower()
    if "@" not in email or "." not in email.split("@")[-1] or len(email) > 120:
        erreurs["email"] = _("Saisissez une adresse e-mail valide pour recevoir le reçu.")
    if erreurs:
        raise CommandeRefusee("coordonnees", _("Vérifiez vos coordonnées."), erreurs)
    return zone, quartier, telephone, nom, email


# --- Panier serveur -----------------------------------------------------------


def panier_de_session(session, creer=False):
    cle = session.get("panier")
    panier = Panier.objects.filter(cle=cle).first() if cle else None
    if panier is None and creer:
        panier = Panier.objects.create()
        session["panier"] = str(panier.cle)
    return panier


def ajouter_au_panier(panier, variante, quantite=1):
    quantite = max(1, min(QUANTITE_MAX, quantite))
    ligne, cree = LignePanier.objects.get_or_create(panier=panier, variante=variante, defaults={"quantite": quantite})
    if not cree:
        ligne.quantite = min(QUANTITE_MAX, ligne.quantite + quantite)
        ligne.save(update_fields=["quantite"])
    return ligne


def lignes_du_panier(panier, marche):
    """Lignes enrichies : prix du marché, disponibilité, éligibilité."""
    if panier is None:
        return []
    resultat = []
    for ligne in panier.lignes.select_related("variante__produit__categorie"):
        v = ligne.variante
        prix = Prix.objects.filter(variante=v, marche=marche).values_list("montant", flat=True).first()
        vendable = v.actif and v.produit.statut == Statut.PUBLIE and prix is not None
        resultat.append(
            {
                "ligne": ligne,
                "variante": v,
                "produit": v.produit,
                "quantite": ligne.quantite,
                "prix": prix,
                "total": (prix or 0) * ligne.quantite,
                "vendable": vendable,
                "disponible": v.disponible,
            }
        )
    return resultat


def restaurer_panier(session, commande):
    """Après un refus ou une expiration : le panier reprend les lignes figées."""
    panier = panier_de_session(session, creer=True)
    panier.lignes.all().delete()
    for ligne in commande.lignes.all():
        LignePanier.objects.create(panier=panier, variante=ligne.variante, quantite=ligne.quantite)
    return panier


# --- Création de commande -------------------------------------------------------


def _nouvelle_reference():
    while True:
        reference = "NV-" + "".join(secrets.choice(ALPHABET) for _ in range(6))
        if not Commande.objects.filter(reference=reference).exists():
            return reference


def politique_version(marche):
    politique = Politique.objects.filter(marche=marche, type=TypePolitique.CGV).first()
    return politique.version if politique else ""


@transaction.atomic
def creer_commande(
    marche,
    lignes,
    coordonnees,
    operateur,
    canal,
    *,
    fournisseur,
    total_attendu=None,
    cle_idempotence=None,
    empreinte_requete="",
    cgv=False,
):
    """Crée la commande, réserve le stock et persiste la tentative (sans réseau)."""
    from payments.models import TentativePaiement

    if operateur not in marche.operateurs:
        raise CommandeRefusee("coordonnees", _("Choisissez MTN MoMo ou Orange Money."), {"operateur": "invalide"})
    zone, quartier, telephone, nom, email = valider_coordonnees(marche, coordonnees)
    demandes = {}
    for ligne in lignes:
        sku = (ligne.sku or "").strip().upper()
        if not sku or not isinstance(ligne.quantite, int) or not 1 <= ligne.quantite <= QUANTITE_MAX:
            raise CommandeRefusee("coordonnees", _("Panier invalide."), {"lignes": "quantite"})
        if sku in demandes:
            raise CommandeRefusee("coordonnees", _("Article en double dans le panier."), {"lignes": sku})
        demandes[sku] = ligne
    if not demandes:
        raise CommandeRefusee("coordonnees", _("Votre panier est vide."), {"lignes": "vide"})

    # Verrous ordonnés par clé primaire : deux paniers ne s'interbloquent pas.
    variantes = list(
        Variante.objects.select_for_update()
        .filter(sku__in=demandes)
        .select_related("produit__categorie")
        .order_by("pk")
    )
    if len(variantes) != len(demandes):
        raise CommandeRefusee("stock", _("Un article n'est plus au catalogue."))
    prix = dict(Prix.objects.filter(variante__in=variantes, marche=marche).values_list("variante_id", "montant"))
    taux = dict(ClasseFiscale.objects.filter(marche=marche).values_list("code", "taux_pb"))
    lignes_commande, sous_total, taxes = [], 0, 0
    for v in variantes:
        demande = demandes[v.sku]
        produit = v.produit
        if not v.actif or produit.statut != Statut.PUBLIE or v.pk not in prix:
            raise CommandeRefusee("stock", _("%(p)s n'est plus en vente.") % {"p": produit.nom})
        if demande.prix_attendu is not None and demande.prix_attendu != prix[v.pk]:
            raise CommandeRefusee(
                "prix", _("Le prix de %(p)s a changé : %(n)s.") % {"p": produit.nom, "n": fcfa(prix[v.pk])}
            )
        if v.disponible < demande.quantite:
            raise CommandeRefusee(
                "stock", _("Stock insuffisant pour %(p)s %(v)s.") % {"p": produit.nom, "v": v.libelle}
            )
        autorisees = list(produit.zones_autorisees.values_list("pk", flat=True))
        if autorisees and zone.pk not in autorisees:
            raise CommandeRefusee(
                "coordonnees",
                _("%(p)s ne peut pas être livré à %(z)s.") % {"p": produit.nom, "z": zone.libelle},
                {"zone": "non_autorisee"},
            )
        total_ligne = prix[v.pk] * demande.quantite
        taux_pb = taux.get(produit.code_fiscal, 0)
        taxe = round(total_ligne * taux_pb / (10000 + taux_pb))
        sous_total += total_ligne
        taxes += taxe
        lignes_commande.append((v, demande.quantite, prix[v.pk], taux_pb, taxe, total_ligne))
    total = sous_total + zone.frais
    if total_attendu is not None and total_attendu != total:
        raise CommandeRefusee("prix", _("Le total a changé : %(t)s.") % {"t": fcfa(total)})

    commande = Commande(
        reference=_nouvelle_reference(),
        jeton_sel=secrets.token_hex(12),
        canal=canal,
        marche=marche,
        pays=marche.code,
        devise=marche.devise,
        nom=nom,
        telephone=telephone,
        email=email,
        zone=zone,
        zone_libelle=zone.libelle,
        quartier=quartier,
        repere=" ".join((coordonnees.repere or "").split())[:96],
        operateur=operateur,
        sous_total=sous_total,
        frais_livraison=zone.frais,
        taxes_incluses=taxes,
        total=total,
        cle_idempotence=cle_idempotence,
        empreinte_requete=empreinte_requete,
        cgv_acceptees_le=timezone.now() if cgv else None,
        politique_version=politique_version(marche),
        reservation_expire_le=timezone.now() + timedelta(minutes=settings.NEVARYS_RESERVATION_MINUTES),
    )
    commande.jeton_empreinte = empreinte_jeton(jeton_de(commande))
    commande.save()
    for v, quantite, prix_unitaire, taux_pb, taxe, total_ligne in lignes_commande:
        LigneCommande.objects.create(
            commande=commande,
            variante=v,
            sku=v.sku,
            produit_nom=v.produit.nom,
            variante_libelle=v.libelle,
            quantite=quantite,
            prix_unitaire=prix_unitaire,
            taux_taxe_pb=taux_pb,
            taxe_incluse=taxe,
            total=total_ligne,
        )
        Reservation.objects.create(commande=commande, variante=v, quantite=quantite)
        Variante.objects.filter(pk=v.pk).update(stock_reserve=F("stock_reserve") + quantite)
    TentativePaiement.objects.create(
        commande=commande,
        reference_marchande=f"{commande.reference}-P1",
        fournisseur=fournisseur,
        operateur=operateur,
        montant=total,
    )
    evenement(commande, "commande_creee", _("Commande créée, stock réservé"))
    return commande


def evenement(commande, type_evenement, libelle, acteur_libelle=""):
    return EvenementCommande.objects.create(
        commande=commande, type=type_evenement, libelle=libelle, acteur_libelle=acteur_libelle
    )


# --- Stock réservé : conversion et libération (appelées sous verrou) ------------


def consommer_reservations(commande):
    """Paiement confirmé : réservé → vendu, en une passe ordonnée."""
    reservations = list(
        commande.reservations.select_for_update().filter(statut=StatutReservation.ACTIVE).order_by("variante_id")
    )
    for r in reservations:
        variante = Variante.objects.select_for_update().get(pk=r.variante_id)
        variante.stock_physique -= r.quantite
        variante.stock_reserve -= r.quantite
        variante.save(update_fields=["stock_physique", "stock_reserve"])
        MouvementStock.objects.create(
            variante=variante,
            type=TypeMouvement.VENTE,
            quantite=-r.quantite,
            stock_apres=variante.stock_physique,
            motif=f"Commande {commande.reference}",
            auteur_libelle="paiement vérifié",
        )
        r.statut = StatutReservation.CONVERTIE
        r.save(update_fields=["statut", "maj_le"])
    return bool(reservations)


def liberer_reservations(commande):
    """État terminal impayé confirmé : le stock réservé redevient disponible."""
    reservations = list(
        commande.reservations.select_for_update().filter(statut=StatutReservation.ACTIVE).order_by("variante_id")
    )
    for r in reservations:
        Variante.objects.filter(pk=r.variante_id).update(stock_reserve=F("stock_reserve") - r.quantite)
        r.statut = StatutReservation.LIBEREE
        r.save(update_fields=["statut", "maj_le"])
    return bool(reservations)


@transaction.atomic
def reaffecter_stock(commande, acteur):
    """Succès tardif : reprendre le stock disponible pour honorer la commande."""
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    if commande.annulee_le:
        raise CommandeRefusee("annulee", _("Commande annulée : le stock ne peut pas être réaffecté."))
    lignes = list(commande.lignes.order_by("variante_id"))
    variantes = {
        v.pk: v
        for v in Variante.objects.select_for_update()
        .filter(pk__in=[ligne.variante_id for ligne in lignes])
        .order_by("pk")
    }
    for ligne in lignes:
        if variantes[ligne.variante_id].disponible < ligne.quantite:
            raise CommandeRefusee("stock", _("Stock disponible insuffisant pour %(s)s.") % {"s": ligne.sku})
    for ligne in lignes:
        reservation = commande.reservations.get(variante_id=ligne.variante_id)
        reservation.statut = StatutReservation.ACTIVE
        reservation.save(update_fields=["statut", "maj_le"])
        Variante.objects.filter(pk=ligne.variante_id).update(stock_reserve=F("stock_reserve") + ligne.quantite)
    consommer_reservations(commande)
    commande.statut_paiement = StatutPaiement.PAYE
    commande.statut_logistique = StatutLogistique.A_PREPARER
    commande.anomalie = ""
    commande.save()
    evenement(commande, "anomalie_resolue", _("Stock réaffecté après succès tardif"), acteur.get_username())
    return commande
