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
from collections import Counter
from dataclasses import dataclass
from datetime import timedelta

import phonenumbers
from django.conf import settings
from django.db import connection, transaction
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext as _

from catalog.models import ClasseFiscale, ComposantVariante, Prix, Statut, Variante, ZoneLivraison
from catalog.templatetags.catalogue import fcfa
from inventory.models import MouvementStock, TypeMouvement

from .models import (
    Canal,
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
    selection: tuple = ()  # Box configurable : SKU choisis
    personnalisation: dict | None = None  # cadeau : message, destinataire


def nettoyer_personnalisation(donnees):
    """Message cadeau et destinataire : texte brut borné, jamais interprété comme du HTML."""
    donnees = donnees or {}
    message = " ".join(str(donnees.get("message", "")).split())[:200]
    destinataire = " ".join(str(donnees.get("destinataire", "")).split())[:60]
    return {k: v for k, v in (("message", message), ("destinataire", destinataire)) if v}


def besoins_de(variante, quantite, selection=()):
    """Unités de stock nécessaires par variante pour une ligne (Counter). Valide la sélection d'une Box configurable.

    Un article simple consomme son propre stock ; un coffret ou une Box consomme celui de ses composants.
    """
    liens = list(variante.composants.select_related("composant"))
    choisis = list(dict.fromkeys(selection or ()))
    if not liens:
        if choisis:
            raise CommandeRefusee("coordonnees", _("Cet article ne propose pas de sélection."), {"lignes": "selection"})
        return Counter({variante.pk: quantite})
    n = variante.produit.nb_choix
    options = {lien.composant.sku: lien for lien in liens if lien.optionnel}
    if options and not n:
        raise CommandeRefusee("stock", _("%(p)s n'est pas disponible.") % {"p": variante.produit.nom})
    besoins = Counter()
    for lien in liens:
        if not lien.optionnel:
            besoins[lien.composant_id] += lien.quantite * quantite
    if n:
        if len(choisis) != n or any(sku not in options for sku in choisis):
            raise CommandeRefusee(
                "coordonnees",
                _("Choisissez exactement %(n)d articles pour %(p)s.") % {"n": n, "p": variante.produit.nom},
                {"lignes": "selection"},
            )
        if quantite != 1:
            raise CommandeRefusee(
                "coordonnees", _("Une Box personnalisée se commande à l'unité."), {"lignes": "quantite"}
            )
        for sku in choisis:
            besoins[options[sku].composant_id] += options[sku].quantite
    elif choisis:
        raise CommandeRefusee("coordonnees", _("Cet article ne propose pas de sélection."), {"lignes": "selection"})
    return besoins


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


def ajouter_au_panier(panier, variante, quantite=1, selection=None, personnalisation=None):
    quantite = max(1, min(QUANTITE_MAX, quantite))
    selection = list(dict.fromkeys(selection or ()))
    perso = nettoyer_personnalisation(personnalisation)
    ligne, cree = LignePanier.objects.get_or_create(
        panier=panier,
        variante=variante,
        defaults={"quantite": quantite, "selection": selection, "personnalisation": perso},
    )
    if not cree:
        ligne.quantite = 1 if selection else min(QUANTITE_MAX, ligne.quantite + quantite)
        if selection:
            ligne.selection = selection  # une Box configurée remplace la précédente
        if perso:
            ligne.personnalisation = perso
        ligne.save(update_fields=["quantite", "selection", "personnalisation"])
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
                "selection": ligne.selection,
                "personnalisation": ligne.personnalisation,
            }
        )
    return resultat


def etapes_livraison(commande):
    """Quatre étapes lisibles d'une commande payée : [(libellé, "fait" | "actuel" | "")]. Vide si elle n'avance pas."""
    if commande.statut_paiement != StatutPaiement.PAYE or commande.annulee_le or commande.numerique:
        return []
    rang = {"aucune": 1, "a_preparer": 1, "en_preparation": 1, "expediee": 2, "livree": 4}.get(
        commande.statut_logistique
    )
    if rang is None:  # bloquée ou retournée : le statut exact est affiché à la place des étapes
        return []
    libelles = (_("Confirmée"), _("Préparation"), _("En livraison"), _("Livrée"))
    return [(nom, "fait" if i < rang else "actuel" if i == rang else "") for i, nom in enumerate(libelles)]


def restaurer_panier(session, commande):
    """Après un refus ou une expiration : le panier reprend les lignes figées."""
    panier = panier_de_session(session, creer=True)
    panier.lignes.all().delete()
    for ligne in commande.lignes.all():
        LignePanier.objects.create(
            panier=panier,
            variante=ligne.variante,
            quantite=ligne.quantite,
            selection=ligne.selection,
            personnalisation=ligne.personnalisation,
        )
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


def _plafonner_impayees(telephone, email):
    """R-114 : nombre maximal de commandes retenant du stock sans être payées, par téléphone ou adresse e-mail.

    Inactif tant que NEVARYS_COMMANDES_IMPAYEES_MAX vaut 0 (valeur commerciale non arbitrée). Un verrou consultatif
    par contact sérialise les créations simultanées, même quand elles ne portent sur aucune référence commune.
    Ne protège pas contre un abus qui change de coordonnées à chaque commande (limites d'adresse et de session)."""
    maximum = settings.NEVARYS_COMMANDES_IMPAYEES_MAX
    if maximum <= 0:
        return
    cles = [f"tel:{telephone}"] + ([f"mail:{email.lower()}"] if email else [])
    with connection.cursor() as curseur:
        for cle in sorted(cles):
            curseur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [f"nevarys:impayees:{cle}"])
    contact = Q(telephone=telephone)
    if email:
        contact |= Q(email__iexact=email)
    retenues = Commande.objects.filter(contact, reservations__statut=StatutReservation.ACTIVE)
    if retenues.values("pk").distinct().count() >= maximum:
        message = _(
            "Des commandes attendent déjà leur paiement avec ces coordonnées. Réglez-les, ou patientez jusqu'à leur "
            "expiration, avant d'en créer une autre."
        )
        raise CommandeRefusee("plafond", message, {"commande": message})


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
    code_promo="",
    code_carte="",
):
    """Crée la commande, réserve le stock et persiste la tentative (sans réseau).

    Une carte cadeau (D09) règle tout ou partie du total ; le solde est débité sous verrou dans cette transaction."""
    from payments.models import TentativePaiement

    if operateur not in marche.operateurs:
        raise CommandeRefusee("coordonnees", _("Choisissez MTN MoMo ou Orange Money."), {"operateur": "invalide"})
    zone, quartier, telephone, nom, email = valider_coordonnees(marche, coordonnees)
    _plafonner_impayees(telephone, email)  # avant les verrous de stock : ordre constant, sans interblocage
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

    # Verrous ordonnés par clé primaire (lignes ET composants) : deux paniers ne s'interbloquent pas.
    lues = list(Variante.objects.filter(sku__in=demandes).select_related("produit__categorie"))
    if len(lues) != len(demandes):
        raise CommandeRefusee("stock", _("Un article n'est plus au catalogue."))
    composants_ids = set(ComposantVariante.objects.filter(parent__in=lues).values_list("composant_id", flat=True))
    verrouillees = {
        v.pk: v
        for v in Variante.objects.select_for_update()
        .filter(pk__in={v.pk for v in lues} | composants_ids)
        .select_related("produit__categorie")
        .order_by("pk")
    }
    variantes = sorted((verrouillees[v.pk] for v in lues), key=lambda v: v.pk)
    prix = dict(Prix.objects.filter(variante__in=variantes, marche=marche).values_list("variante_id", "montant"))
    taux = dict(ClasseFiscale.objects.filter(marche=marche).values_list("code", "taux_pb"))
    lignes_commande, sous_total, taxes = [], 0, 0
    besoins_total = Counter()
    for v in variantes:
        demande = demandes[v.sku]
        produit = v.produit
        if not v.actif or produit.statut != Statut.PUBLIE or v.pk not in prix:
            raise CommandeRefusee("stock", _("%(p)s n'est plus en vente.") % {"p": produit.nom})
        if demande.prix_attendu is not None and demande.prix_attendu != prix[v.pk]:
            raise CommandeRefusee(
                "prix", _("Le prix de %(p)s a changé : %(n)s.") % {"p": produit.nom, "n": fcfa(prix[v.pk])}
            )
        besoins = besoins_de(v, demande.quantite, demande.selection)
        for composant_id, unites in besoins.items():
            if verrouillees[composant_id].disponible < besoins_total[composant_id] + unites:
                raise CommandeRefusee(
                    "stock", _("Stock insuffisant pour %(p)s %(v)s.") % {"p": produit.nom, "v": v.libelle}
                )
        besoins_total.update(besoins)
        # Transport : le produit vendu et chacun de ses composants doivent être livrables dans la zone.
        a_verifier = [produit] + [verrouillees[c].produit for c in besoins if c != v.pk]
        for concerne in a_verifier:
            autorisees = list(concerne.zones_autorisees.values_list("pk", flat=True))
            if autorisees and zone.pk not in autorisees:
                raise CommandeRefusee(
                    "coordonnees",
                    _("%(p)s ne peut pas être livré à %(z)s.") % {"p": concerne.nom, "z": zone.libelle},
                    {"zone": "non_autorisee"},
                )
        total_ligne = prix[v.pk] * demande.quantite
        taux_pb = taux.get(produit.code_fiscal, 0)
        taxe = round(total_ligne * taux_pb / (10000 + taux_pb))
        sous_total += total_ligne
        taxes += taxe
        lignes_commande.append((v, demande, prix[v.pk], taux_pb, taxe, total_ligne))
    # Promotions (D06) : évaluées sous verrou, remise répartie par ligne pour recalculer les taxes sur le net.
    from promotions import services as promos

    evaluation = promos.evaluer(
        [{"variante": v, "total": total_ligne} for v, _d, _p, _t, _x, total_ligne in lignes_commande],
        code_promo,
        email,
        verrou=True,
    )
    if code_promo and evaluation.erreur_code and not evaluation.appliquees:
        raise CommandeRefusee("promo", evaluation.erreur_code, {"code_promo": evaluation.erreur_code})
    remise = evaluation.remise
    if remise:
        taxes, nouvelles = 0, []
        for v, demande, prix_unitaire, taux_pb, _taxe, total_ligne in lignes_commande:
            net = total_ligne - evaluation.repartition.get(v.pk, 0)
            taxe = round(net * taux_pb / (10000 + taux_pb))
            taxes += taxe
            nouvelles.append((v, demande, prix_unitaire, taux_pb, taxe, total_ligne))
        lignes_commande = nouvelles
    total = sous_total - remise + zone.frais
    carte, carte_montant = None, 0
    if code_carte:
        from giftcards import services as cartes

        try:
            carte, carte_montant = cartes.reserver(code_carte, total)
        except cartes.CarteRefusee as refus:
            raise CommandeRefusee("carte", str(refus), {"code_carte": str(refus)}) from refus
        total -= carte_montant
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
        remise=remise,
        code_promo=evaluation.code[:30] if evaluation.code_applique else "",  # jamais un code non appliqué
        frais_livraison=zone.frais,
        taxes_incluses=taxes,
        carte_cadeau=carte_montant,
        total=total,
        cle_idempotence=cle_idempotence,
        empreinte_requete=empreinte_requete,
        cgv_acceptees_le=timezone.now() if cgv else None,
        politique_version=politique_version(marche),
        reservation_expire_le=timezone.now() + timedelta(minutes=settings.NEVARYS_RESERVATION_MINUTES),
    )
    commande.jeton_empreinte = empreinte_jeton(jeton_de(commande))
    commande.save()
    for v, demande, prix_unitaire, taux_pb, taxe, total_ligne in lignes_commande:
        LigneCommande.objects.create(
            commande=commande,
            variante=v,
            sku=v.sku,
            produit_nom=v.produit.nom,
            variante_libelle=v.libelle,
            quantite=demande.quantite,
            prix_unitaire=prix_unitaire,
            taux_taxe_pb=taux_pb,
            taxe_incluse=taxe,
            total=total_ligne,
            selection=list(dict.fromkeys(demande.selection or ())),
            personnalisation=nettoyer_personnalisation(demande.personnalisation),
        )
    promos.enregistrer(commande, evaluation)
    # Une réservation par variante réellement consommée (articles simples ou composants), quantités agrégées.
    for variante_id in sorted(besoins_total):
        Reservation.objects.create(commande=commande, variante_id=variante_id, quantite=besoins_total[variante_id])
        Variante.objects.filter(pk=variante_id).update(stock_reserve=F("stock_reserve") + besoins_total[variante_id])
    if carte_montant:
        from giftcards import services as cartes

        cartes.debiter(carte, carte_montant, commande)
    if total > 0:
        TentativePaiement.objects.create(
            commande=commande,
            reference_marchande=f"{commande.reference}-P1",
            fournisseur=fournisseur,
            operateur=operateur,
            montant=total,
        )
        evenement(commande, "commande_creee", _("Commande créée, stock réservé"))
    else:  # intégralement réglée par carte cadeau : aucun paiement Mobile Money à lancer
        consommer_reservations(commande)
        commande.statut_paiement = StatutPaiement.PAYE
        commande.statut_logistique = StatutLogistique.A_PREPARER
        commande.paye_le = timezone.now()
        commande.save()
        evenement(commande, "commande_creee", _("Commande réglée par carte cadeau, stock vendu"))
        from operations.outbox import mettre_en_file

        mettre_en_file("recu", f"recu:{commande.pk}", commande.email, commande=str(commande.pk))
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
    if commande.carte_cadeau:
        from giftcards import services as cartes

        cartes.restituer(commande)  # la part réglée par carte cadeau revient sur la carte
    return bool(reservations)


@transaction.atomic
def reaffecter_stock(commande, acteur):
    """Succès tardif : reprendre le stock disponible pour honorer la commande (réservations libérées)."""
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    if commande.annulee_le:
        raise CommandeRefusee("annulee", _("Commande annulée : le stock ne peut pas être réaffecté."))
    if commande.canal == Canal.RESA:  # aucun paiement à reprendre : ce n'est jamais un succès tardif
        raise CommandeRefusee("canal", _("Commande issue d'une réservation : aucun paiement à réaffecter."))
    if commande.statut_paiement == StatutPaiement.PAYE:
        raise CommandeRefusee("etat", _("Commande déjà payée : rien à réaffecter."))
    from payments.models import StatutTentative

    if not commande.paye_le or not commande.tentatives.filter(statut=StatutTentative.REUSSIE).exists():
        # La réaffectation honore un succès tardif : sans paiement vérifié, rien ne devient payé.
        raise CommandeRefusee("etat", _("Aucun paiement vérifié : la commande ne peut pas être marquée payée."))
    # Seules les réservations libérées sont reprises ; une réservation encore active est déjà comptée.
    reservations = list(
        commande.reservations.select_for_update().filter(statut=StatutReservation.LIBEREE).order_by("variante_id")
    )
    variantes = {
        v.pk: v
        for v in Variante.objects.select_for_update()
        .filter(pk__in=[r.variante_id for r in reservations])
        .order_by("pk")
    }
    for r in reservations:
        if variantes[r.variante_id].disponible < r.quantite:
            raise CommandeRefusee(
                "stock", _("Stock disponible insuffisant pour %(s)s.") % {"s": variantes[r.variante_id].sku}
            )
    for r in reservations:
        r.statut = StatutReservation.ACTIVE
        r.save(update_fields=["statut", "maj_le"])
        Variante.objects.filter(pk=r.variante_id).update(stock_reserve=F("stock_reserve") + r.quantite)
    consommer_reservations(commande)
    commande.statut_paiement = StatutPaiement.PAYE
    commande.statut_logistique = StatutLogistique.A_PREPARER
    commande.anomalie = ""
    commande.save()
    evenement(commande, "anomalie_resolue", _("Stock réaffecté après succès tardif"), acteur.get_username())
    return commande
