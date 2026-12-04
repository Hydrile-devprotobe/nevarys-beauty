"""Services transactionnels des demandes de réservation (LOT 02, phase C).

ORDRE GLOBAL DES VERROUS (R-34 — docs/lot02/A_INVENTAIRE_VERROUS.md), respecté par tous les chemins :
  LimiteAbus → DemandeReservation → TentativePaiement → Commande → orders.Reservation
  → DetentionDemande (variante_id croissant) → Variante (pk croissant) → Promotion → CarteCadeau.

Règles :
- aucun appel externe (réseau, e-mail, prestataire) sous verrou : les messages passent par l'outbox,
  écrite dans la même transaction et envoyée après commit par le processus de tâches ;
- chaque détention est posée et libérée exactement une fois (changement d'état conditionnel) ;
- un écart de stock n'est jamais réparé silencieusement : il lève `IncoherenceStock` ;
- aucun paiement n'est créé par une demande.
"""

import hashlib
import json
import logging
import re
import secrets
from dataclasses import dataclass, field
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import F, Q, Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from catalog.models import ComposantVariante, Marche, Nature, Prix, Statut, Variante, ZoneLivraison
from orders.models import Reservation, StatutReservation
from orders.services import CommandeRefusee, _normaliser_texte, besoins_de, telephone_e164

from . import securite
from .models import (
    ETATS_ACTIFS,
    CanalEntree,
    DemandeReservation,
    DetentionDemande,
    Etat,
    EvenementDemande,
    HistoriqueParametres,
    JetonSuivi,
    LigneDemande,
    LimiteAbus,
    Origine,
    ParametresReservation,
    StatutDetention,
)

journal = logging.getLogger("nevarys.reservations")
ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
MOTIF_CLE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
MOTIF_NOM = re.compile(r"^[^\W\d_]+(?:[ '’-][^\W\d_]+)*$")  # lettres (accents compris), espaces, apostrophes, tirets


class DemandeRefusee(Exception):
    """Refus métier compréhensible. `champs` associe un champ de formulaire à son message."""

    def __init__(self, code, message, champs=None):
        super().__init__(message)
        self.code, self.message, self.champs = code, message, champs or {}


class IncoherenceStock(Exception):
    """Écart entre détentions et stock réservé : jamais corrigé automatiquement."""


class ConversionNonAutorisee(DemandeRefusee):
    pass


@dataclass
class DonneesDemande:
    sku: str
    quantite: int
    prenom: str
    nom: str
    telephone: str
    ville: str
    quartier: str
    email: str = ""
    prix_attendu: int | None = None
    origine: str = Origine.FICHE_PRODUIT
    code_attribution: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class Resultat:
    demande: DemandeReservation
    jeton: str | None  # jeton brut, rendu une seule fois (None lors d'un rejeu sans renouvellement)
    rejoue: bool = False


# --- Validation ---------------------------------------------------------------------------------


def _texte(valeur, maximum):
    return " ".join((valeur or "").split())[:maximum]


def marche_principal():
    return Marche.objects.filter(actif=True).order_by("pk").first()


def zones_desservies(marche):
    return list(ZoneLivraison.objects.livrables(marche))


def _valider(d: DonneesDemande, marche, parametres):
    erreurs = {}
    prenom, nom = _texte(d.prenom, 60), _texte(d.nom, 60)
    if not prenom or not MOTIF_NOM.match(prenom):
        erreurs["prenom"] = _("Indiquez votre prénom (lettres uniquement).")
    if not nom or not MOTIF_NOM.match(nom):
        erreurs["nom"] = _("Indiquez votre nom (lettres uniquement).")
    telephone = telephone_e164(d.telephone, marche.code)
    if not telephone:
        erreurs["telephone"] = _("Numéro camerounais invalide. Exemple : 6 99 00 00 00.")
    ville_saisie = _texte(d.ville, 80)
    zone = None
    if ville_saisie:
        cible = _normaliser_texte(ville_saisie)
        for z in zones_desservies(marche):
            if cible in (_normaliser_texte(z.libelle), _normaliser_texte(z.slug)):
                zone = z
                break
    if len(ville_saisie) < 2:
        erreurs["ville"] = _("Indiquez votre ville.")
    quartier = _texte(d.quartier, 80)
    if len(quartier) < 2:
        erreurs["quartier"] = _("Indiquez votre quartier.")
    email = (d.email or "").strip().lower()
    if email:
        try:
            validate_email(email)
        except ValidationError:
            erreurs["email"] = _("Adresse e-mail invalide. Vous pouvez aussi laisser ce champ vide.")
        if len(email) > 120:
            erreurs["email"] = _("Adresse e-mail trop longue.")
    if not isinstance(d.quantite, int) or not 1 <= d.quantite <= parametres.quantite_max:
        erreurs["quantite"] = _("Quantité entre 1 et %(n)d.") % {"n": parametres.quantite_max}
    if d.origine not in Origine.values:
        erreurs["origine"] = _("Origine inconnue.")
    if erreurs:
        raise DemandeRefusee("saisie", _("Vérifiez les champs signalés."), erreurs)
    return {
        "prenom": prenom,
        "nom": nom,
        "telephone": telephone,
        "zone": zone,
        "ville": zone.libelle if zone else ville_saisie,
        "quartier": quartier,
        "email": email,
        "sku": (d.sku or "").strip().upper(),
        "quantite": d.quantite,
        "origine": d.origine,
        "code_attribution": _texte(d.code_attribution, 40),
    }


def empreinte_requete(propres):
    canon = {k: (v.pk if hasattr(v, "pk") else v) for k, v in propres.items()}
    return hashlib.sha256(json.dumps(canon, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _variante_vendable(variante, marche, parametres):
    produit = variante.produit
    if not variante.actif or produit.statut != Statut.PUBLIE:
        raise DemandeRefusee("indisponible", _("Cet article n'est plus proposé."))
    if produit.nature == Nature.BOX:
        raise DemandeRefusee("indisponible", _("Les Box personnalisées ne se réservent pas : passez par la boutique."))
    if produit.nature == Nature.COFFRET and not parametres.coffrets_reservables:
        raise DemandeRefusee("indisponible", _("Ce coffret ne se réserve pas encore : passez par la boutique."))
    prix = Prix.objects.filter(variante=variante, marche=marche).values_list("montant", flat=True).first()
    if not prix:
        raise DemandeRefusee("indisponible", _("Cet article n'est plus proposé."))
    return prix


def reservable(variante, parametres=None, marche=None):
    """Lecture seule, sans exception : le bouton « Réserver » est-il proposé pour cette variante ?

    N'est jamais un contrôle de sécurité : `creer_demande` revérifie tout sous verrou.
    """
    parametres = parametres or ParametresReservation.courant()
    if not parametres.mode_actif or not securite.configuration_complete() or variante is None:
        return False
    marche = marche or marche_principal()
    try:
        _variante_vendable(variante, marche, parametres)
    except DemandeRefusee:
        return False
    return variante.disponible > 0


# --- Limiteurs persistants (LimiteAbus) -------------------------------------------------------------


def _ligne_limite(cle, portee):
    """Ligne unique créée de façon sûre puis verrouillée (première demande simultanée comprise)."""
    for _essai in range(3):
        LimiteAbus.objects.bulk_create(
            [LimiteAbus(cle=cle, portee=portee, debut=timezone.now())], ignore_conflicts=True
        )  # INSERT … ON CONFLICT DO NOTHING
        ligne = LimiteAbus.objects.select_for_update().filter(cle=cle).first()
        if ligne is not None:
            return ligne
    raise DemandeRefusee("occupe", _("Service momentanément occupé. Réessayez dans un instant."))


def compter_fenetre(portee, valeur, maximum, fenetre):
    """Compteur à fenêtre fixe, persistant et partagé. Retourne False si la limite est dépassée."""
    cle = securite.empreinte(portee, valeur)
    with transaction.atomic():
        ligne = _ligne_limite(cle, portee)
        maintenant = timezone.now()
        if maintenant - ligne.debut > fenetre:
            ligne.compteur, ligne.debut = 0, maintenant
        ligne.compteur += 1
        ligne.save(update_fields=["compteur", "debut", "maj_le"])
        return ligne.compteur <= maximum


def purger_limites(maintenant=None):
    """Supprime les compteurs échus et les lignes de verrou des numéros sans demande active."""
    maintenant = maintenant or timezone.now()
    courts = LimiteAbus.objects.exclude(portee__in=["tel", "email"])
    n, _d = courts.filter(maj_le__lt=maintenant - timedelta(hours=2)).delete()
    # Quota d'accusés : fenêtre de 24 h, conservé 25 h.
    e, _d = LimiteAbus.objects.filter(portee="email", maj_le__lt=maintenant - timedelta(hours=25)).delete()
    actifs = DemandeReservation.objects.filter(etat__in=ETATS_ACTIFS).values("telephone_hmac")
    m, _d = (
        LimiteAbus.objects.filter(portee="tel", maj_le__lt=maintenant - timedelta(days=1))
        .exclude(cle__in=actifs)
        .delete()
    )
    return n + e + m


# --- Création ----------------------------------------------------------------------------------------


def _reference():
    return "R" + "".join(secrets.choice(ALPHABET) for _ in range(9))


def _evenement(demande, type_evt, de="", vers="", acteur=None, libelle="", detail=""):
    EvenementDemande.objects.create(
        demande=demande,
        type=type_evt,
        de_etat=de,
        vers_etat=vers,
        acteur=acteur if getattr(acteur, "pk", None) else None,
        acteur_libelle=(libelle or (acteur.get_username() if getattr(acteur, "pk", None) else ""))[:40],
        detail=detail[:200],
    )


def emettre_jeton(demande):
    brut = securite.nouveau_jeton()
    JetonSuivi.objects.create(
        demande=demande, empreinte=securite.empreinte("jeton", brut), expire_le=securite.expiration_jeton(demande)
    )
    return brut


def creer_demande(
    donnees: DonneesDemande,
    *,
    canal=CanalEntree.EN_LIGNE,
    cle_idempotence=None,
    reseau="",
    secret_appareil="",
    acteur=None,
):
    """Crée une demande, retient le stock et émet un jeton de suivi. Idempotent par `cle_idempotence`.

    Portée de l'idempotence : la clé (aléatoire, émise avec le formulaire) est unique sur toute la base,
    sans expiration. Même clé et même contenu : même demande, aucun stock retenu deux fois. Même clé et
    contenu différent : refus. Un rejeu émet un nouveau jeton de suivi (l'ancien reste valide).
    """
    parametres = ParametresReservation.courant()
    if not securite.configuration_complete():
        raise DemandeRefusee("configuration", _("Les réservations sont momentanément indisponibles."))
    if not parametres.mode_actif:
        raise DemandeRefusee("desactive", _("Les réservations ne sont pas ouvertes pour le moment."))
    if cle_idempotence is not None and not MOTIF_CLE.match(cle_idempotence):
        raise DemandeRefusee("saisie", _("Formulaire expiré : rechargez la page."))
    marche = marche_principal()
    if marche is None:
        raise DemandeRefusee("configuration", _("Les réservations sont momentanément indisponibles."))
    propres = _valider(donnees, marche, parametres)
    empreinte = empreinte_requete(propres)
    tel_hmac = securite.empreinte("tel", propres["telephone"])

    deja = DemandeReservation.objects.filter(cle_idempotence=cle_idempotence).first() if cle_idempotence else None
    # Le rejeu passe aussi par le limiteur : chaque rejeu émet un jeton de suivi (table bornée par la limite).
    if reseau and canal == CanalEntree.EN_LIGNE:
        if not compter_fenetre("reseau", reseau, parametres.demandes_par_heure_reseau, timedelta(hours=1)):
            raise DemandeRefusee("limite", _("Trop de demandes depuis votre connexion. Réessayez plus tard."))
    if deja is not None:
        return _rejeu(deja, empreinte)
    # Accusé de réception : adresse non vérifiée, donc quota par adresse (la demande, elle, n'est pas refusée).
    propres["envoyer_accuse"] = bool(propres["email"]) and (
        canal != CanalEntree.EN_LIGNE
        or compter_fenetre("email", propres["email"].lower(), settings.NEVARYS_RESA_ACCUSES_PAR_JOUR, timedelta(days=1))
    )

    try:
        with transaction.atomic():
            resultat = _creer_sous_verrous(
                propres,
                empreinte,
                tel_hmac,
                marche,
                parametres,
                canal,
                cle_idempotence,
                secret_appareil,
                acteur,
                donnees.prix_attendu,
            )
    except IntegrityError:
        # Course sur la même clé d'idempotence avec un autre numéro : la clé est déjà prise.
        deja = DemandeReservation.objects.filter(cle_idempotence=cle_idempotence).first() if cle_idempotence else None
        if deja is None:
            raise
        return _rejeu(deja, empreinte)
    return resultat


def _rejeu(demande, empreinte):
    if not securite.egal(demande.empreinte_requete, empreinte):
        raise DemandeRefusee("idempotence", _("Cette demande a déjà été envoyée avec d'autres informations."))
    with transaction.atomic():
        jeton = emettre_jeton(demande) if demande.active else None
    return Resultat(demande, jeton, rejoue=True)


def _creer_sous_verrous(propres, empreinte, tel_hmac, marche, parametres, canal, cle, secret_appareil, acteur, attendu):
    # 1. Ligne de verrou du numéro (LimiteAbus), même s'il n'a jamais fait de demande.
    _ligne_limite(tel_hmac, "tel")
    if cle:
        deja = DemandeReservation.objects.filter(cle_idempotence=cle).first()
        if deja is not None:  # rejeu concurrent sérialisé par le verrou du numéro
            raise _RejeuDetecte(deja)
    # Toutes les clés acceptées : une rotation de clé HMAC ne remet pas le plafond par numéro à zéro.
    empreintes_tel = securite.empreintes_acceptees("tel", propres["telephone"])
    actives = DemandeReservation.objects.filter(telephone_hmac__in=empreintes_tel, etat__in=ETATS_ACTIFS).count()
    if actives >= parametres.max_actives_par_numero:
        raise DemandeRefusee(
            "plafond",
            _("Ce numéro a déjà %(n)d demande(s) en cours. Attendez notre appel ou annulez une demande.")
            % {"n": actives},
        )
    # 2. Variante demandée et composants, verrouillés par pk croissant.
    variante = Variante.objects.select_related("produit").filter(sku=propres["sku"]).first()
    if variante is None:
        raise DemandeRefusee("indisponible", _("Cet article n'est plus proposé."))
    composants = set(ComposantVariante.objects.filter(parent=variante).values_list("composant_id", flat=True))
    verrouillees = {
        v.pk: v
        for v in Variante.objects.select_for_update()
        .filter(pk__in={variante.pk} | composants)
        .select_related("produit")
        .order_by("pk")
    }
    variante = verrouillees[variante.pk]
    prix = _variante_vendable(variante, marche, parametres)
    if attendu is not None and attendu != prix:
        raise DemandeRefusee("prix", _("Le prix a changé : %(p)s FCFA.") % {"p": f"{prix:,}".replace(",", " ")})
    try:
        besoins = besoins_de(variante, propres["quantite"])
    except CommandeRefusee as refus:
        raise DemandeRefusee("indisponible", str(refus)) from refus
    for variante_id, unites in besoins.items():
        if verrouillees[variante_id].disponible < unites:
            raise DemandeRefusee(
                "stock", _("Stock insuffisant pour cette quantité."), {"quantite": _("Stock insuffisant.")}
            )

    maintenant = timezone.now()
    plafond = maintenant + timedelta(minutes=parametres.plafond_absolu_minutes)
    detention = min(maintenant + timedelta(minutes=parametres.detention_minutes), plafond)
    for _essai in range(5):
        reference = _reference()
        if not DemandeReservation.objects.filter(reference=reference).exists():
            break
    demande = DemandeReservation.objects.create(
        reference=reference,
        canal=canal,
        origine=propres["origine"],
        code_attribution=propres["code_attribution"],
        marche=marche,
        prenom=propres["prenom"],
        nom=propres["nom"],
        telephone=propres["telephone"],
        telephone_hmac=tel_hmac,
        zone=propres["zone"],
        ville=propres["ville"],
        quartier=propres["quartier"],
        email=propres["email"],
        cle_idempotence=cle or None,
        empreinte_requete=empreinte,
        appareil_hmac=securite.empreinte("appareil", secret_appareil) if secret_appareil else "",
        total=prix * propres["quantite"],
        detention_jusqu_a=detention,
        plafond_absolu_le=plafond,
        cree_par=acteur if getattr(acteur, "pk", None) else None,
    )
    LigneDemande.objects.create(
        demande=demande,
        variante=variante,
        sku=variante.sku,
        produit_nom=variante.produit.nom,
        variante_libelle=variante.libelle,
        quantite=propres["quantite"],
        prix_unitaire=prix,
        total=prix * propres["quantite"],
    )
    # 3. Détentions (une par variante réellement consommée) puis stock réservé, sur des lignes déjà verrouillées.
    for variante_id in sorted(besoins):
        DetentionDemande.objects.create(demande=demande, variante_id=variante_id, quantite=besoins[variante_id])
        Variante.objects.filter(pk=variante_id).update(stock_reserve=F("stock_reserve") + besoins[variante_id])
    _evenement(demande, "creee", "", Etat.RECUE, acteur=acteur, libelle="client" if acteur is None else "")
    jeton = emettre_jeton(demande)
    _notifier(demande, "resa_nouvelle", accuse=propres["envoyer_accuse"])
    return Resultat(demande, jeton)


class _RejeuDetecte(IntegrityError):
    def __init__(self, demande):
        super().__init__("rejeu")
        self.demande = demande


def _notifier(demande, type_message, accuse=True):
    """Intentions de messages dans la même transaction (outbox) : envoi après commit, reprises bornées."""
    from operations.outbox import mettre_en_file

    equipe = settings.NEVARYS_RESA_EMAIL_EQUIPE
    if equipe:
        mettre_en_file(type_message, f"{type_message}:{demande.pk}", equipe, demande=str(demande.pk))
    if demande.email and type_message == "resa_nouvelle" and accuse:
        mettre_en_file("resa_accuse", f"resa_accuse:{demande.pk}", demande.email, demande=str(demande.pk))


# --- Transitions -------------------------------------------------------------------------------------


def _verrouiller(demande_id):
    return DemandeReservation.objects.select_for_update().get(pk=demande_id)


def _liberer_detentions(demande):
    """Détentions → Variantes (ordre global). Chaque unité est rendue une seule fois."""
    detentions = list(
        demande.detentions.select_for_update().filter(statut=StatutDetention.ACTIVE).order_by("variante_id")
    )
    if not detentions:
        return 0
    list(Variante.objects.select_for_update().filter(pk__in=[d.variante_id for d in detentions]).order_by("pk"))
    maintenant = timezone.now()
    for d in detentions:
        n = Variante.objects.filter(pk=d.variante_id, stock_reserve__gte=d.quantite).update(
            stock_reserve=F("stock_reserve") - d.quantite
        )
        if n != 1:
            raise IncoherenceStock(f"variante {d.variante_id} : stock réservé inférieur à la détention {d.pk}")
        d.statut, d.terminee_le = StatutDetention.LIBEREE, maintenant
        d.save(update_fields=["statut", "terminee_le"])
    return len(detentions)


def _terminer(demande, etat, motif, acteur=None, libelle=""):
    de = demande.etat
    _liberer_detentions(demande)
    demande.etat, demande.terminee_le, demande.motif_fin = etat, timezone.now(), motif[:200]
    demande.save(update_fields=["etat", "terminee_le", "motif_fin", "maj_le"])
    JetonSuivi.objects.filter(demande=demande, revoque_le__isnull=True).update(
        expire_le=securite.expiration_jeton(demande)
    )
    _evenement(demande, etat, de, etat, acteur=acteur, libelle=libelle, detail=motif)


def annuler(demande_id, *, motif, acteur=None, par_client=False):
    """Annulation (client sur son appareil d'origine, ou équipe habilitée avec motif). Idempotente.
    Une demande dont l'échéance est passée est expirée (pas annulée) : état et statistiques restent justes."""
    with transaction.atomic():
        demande = _verrouiller(demande_id)
        if demande.etat == Etat.ANNULEE:
            return demande, False
        if not _expirer_si_echue(demande):
            if demande.etat not in ETATS_ACTIFS:
                message = _("Cette demande est déjà terminée (%(e)s).") % {"e": demande.get_etat_display()}
                raise DemandeRefusee("etat", message)
            motif = _texte(motif, 200)
            if not par_client and not motif:
                raise DemandeRefusee("motif", _("Le motif est obligatoire."), {"motif": _("Indiquez un motif.")})
            libelle = "client" if par_client else ""
            _terminer(demande, Etat.ANNULEE, motif or _("Annulée par le client"), acteur, libelle)
            return demande, True
    raise _refus_expiree()


def _echue(demande, maintenant):
    return demande.etat in ETATS_ACTIFS and demande.detention_jusqu_a <= maintenant


def expirer_une(demande_id, maintenant=None):
    """Expiration paresseuse (filet) : appelée à la lecture si l'échéance est passée."""
    maintenant = maintenant or timezone.now()
    with transaction.atomic():
        demande = DemandeReservation.objects.select_for_update(skip_locked=True).filter(pk=demande_id).first()
        if demande is None or not _echue(demande, maintenant):
            return False
        _terminer(demande, Etat.EXPIREE, _("Délai de détention écoulé"), libelle="systeme")
        return True


def expirer(maintenant=None, lot=100):
    """Passe d'expiration indépendante, idempotente et par lots (processus de tâches).

    Chaque demande est traitée dans sa propre transaction (SKIP LOCKED : une demande en cours de
    traitement par l'équipe est reprise au passage suivant). Reprise après arrêt : l'état en base suffit.
    """
    maintenant = maintenant or timezone.now()
    ids = list(
        DemandeReservation.objects.filter(etat__in=ETATS_ACTIFS, detention_jusqu_a__lte=maintenant)
        .order_by("detention_jusqu_a")
        .values_list("pk", flat=True)[:lot]
    )
    expirees = erreurs = 0
    for pk in ids:
        try:  # une demande en erreur (ex. IncoherenceStock) ne bloque jamais l'expiration des autres
            expirees += bool(expirer_une(pk, maintenant))
        except Exception:  # noqa: BLE001 — journalisée en ERROR, reprise au passage suivant, jamais corrigée en silence
            erreurs += 1
            journal.exception("expiration impossible pour la demande %s", pk)
    return {"resa_expirees": expirees, "resa_expiration_erreurs": erreurs}


def retard_expiration(maintenant=None):
    """Âge (secondes) de la plus ancienne demande active échue. 0 si la passe est à jour."""
    maintenant = maintenant or timezone.now()
    plus_ancienne = (
        DemandeReservation.objects.filter(etat__in=ETATS_ACTIFS, detention_jusqu_a__lte=maintenant)
        .order_by("detention_jusqu_a")
        .values_list("detention_jusqu_a", flat=True)
        .first()
    )
    return int((maintenant - plus_ancienne).total_seconds()) if plus_ancienne else 0


def cycle(maintenant=None):
    """Appelé à chaque passage de `nevarys_taches` : expiration, purge, alerte de retard (R-37)."""
    maintenant = maintenant or timezone.now()
    bilan = expirer(maintenant)
    bilan["resa_limites_purgees"] = purger_limites(maintenant)
    retard = retard_expiration(maintenant)
    bilan["resa_retard_s"] = retard
    if retard > settings.NEVARYS_RESA_ALERTE_RETARD_SECONDES:
        journal.error("expiration des réservations en retard de %s s", retard)
    return bilan


def _expirer_si_echue(demande):
    """Sous verrou : termine la demande si son échéance est passée. Le refus est levé APRÈS le commit,
    sinon l'exception annulerait l'expiration (et le message « stock libéré » serait faux)."""
    if not _echue(demande, timezone.now()):
        return False
    _terminer(demande, Etat.EXPIREE, _("Délai de détention écoulé"), libelle="systeme")
    return True


def _refus_expiree():
    return DemandeRefusee("expiree", _("Cette demande a expiré : le stock a été libéré."))


def noter_rappel(demande_id, *, acteur, joint, note=""):
    with transaction.atomic():
        demande = _verrouiller(demande_id)
        if not _expirer_si_echue(demande):
            if demande.etat not in (Etat.RECUE, Etat.RAPPELEE):
                raise DemandeRefusee(
                    "etat", _("Rappel impossible dans l'état « %(e)s ».") % {"e": demande.get_etat_display()}
                )
            de = demande.etat
            demande.etat, demande.rappelee_le = Etat.RAPPELEE, timezone.now()
            demande.tentatives_rappel = F("tentatives_rappel") + 1
            demande.save(update_fields=["etat", "rappelee_le", "tentatives_rappel", "maj_le"])
            demande.refresh_from_db(fields=["tentatives_rappel"])
            joignable = _("client joint") if joint else _("client injoignable")
            detail = joignable + (f" — {_texte(note, 120)}" if note else "")
            _evenement(demande, "rappel", de, Etat.RAPPELEE, acteur=acteur, detail=detail)
            return demande
    raise _refus_expiree()


def confirmer(demande_id, *, acteur):
    """Confirmation par l'équipe : le stock reste retenu jusqu'au plafond absolu, jamais au-delà."""
    with transaction.atomic():
        demande = _verrouiller(demande_id)
        if not _expirer_si_echue(demande):
            if demande.etat not in (Etat.RECUE, Etat.RAPPELEE):
                message = _("Confirmation impossible dans l'état « %(e)s ».") % {"e": demande.get_etat_display()}
                raise DemandeRefusee("etat", message)
            de = demande.etat
            demande.etat, demande.confirmee_le, demande.confirmee_par = Etat.CONFIRMEE, timezone.now(), acteur
            demande.detention_jusqu_a = demande.plafond_absolu_le
            demande.save(update_fields=["etat", "confirmee_le", "confirmee_par", "detention_jusqu_a", "maj_le"])
            _evenement(demande, "confirmee", de, Etat.CONFIRMEE, acteur=acteur)
            return demande
    raise _refus_expiree()


def convertir_en_commande(demande_id, *, acteur):
    """Conversion demande → commande : désactivée tant que DEC-274 (AlterField orders.Commande) et la règle
    de libération du stock après conversion ne sont pas approuvées par écrit
    (docs/lot02/A_DOSSIER_ALTERFIELD_DEC274.md).
    """
    raise ConversionNonAutorisee(
        "dec274", _("Conversion en commande non autorisée : décision DEC-274 en attente d'approbation écrite.")
    )


# --- Suivi privé -------------------------------------------------------------------------------------


def jeton_valide(jeton):
    """JetonSuivi actif (non révoqué, non expiré) correspondant au jeton brut, ou None."""
    if not securite.configuration_complete() or not securite.jeton_bien_forme(jeton):
        return None
    return (
        JetonSuivi.objects.filter(empreinte__in=securite.empreintes_acceptees("jeton", jeton))
        .filter(revoque_le__isnull=True, expire_le__gt=timezone.now())
        .first()
    )


def demande_par_jeton(jeton):
    """Lecture seule. Jeton inconnu, révoqué ou expiré : None (réponse neutre côté vue)."""
    trouve = jeton_valide(jeton)
    return _demande_du_jeton(trouve.pk) if trouve else None


def _demande_du_jeton(jeton_id):
    """Demande d'un JetonSuivi encore actif, par sa clé (la session ne garde que cette clé, jamais le jeton)."""
    if not securite.configuration_complete() or not isinstance(jeton_id, int):
        return None
    maintenant = timezone.now()
    trouve = (
        JetonSuivi.objects.select_related("demande")
        .filter(pk=jeton_id, revoque_le__isnull=True, expire_le__gt=maintenant)
        .first()
    )
    if trouve is None:
        return None
    JetonSuivi.objects.filter(pk=trouve.pk).update(dernier_usage_le=maintenant)
    demande = trouve.demande
    if _echue(demande, maintenant) and expirer_une(demande.pk, maintenant):
        demande.refresh_from_db()
    return demande


def demande_par_jeton_id(jeton_id):
    return _demande_du_jeton(jeton_id)


def appareil_d_origine(demande, secret_appareil):
    if not demande.appareil_hmac or not secret_appareil:
        return False
    return any(
        securite.egal(demande.appareil_hmac, e) for e in securite.empreintes_acceptees("appareil", secret_appareil)
    )


@transaction.atomic
def renouveler_jeton(demande_id, *, acteur):
    """Rotation : révoque les jetons en cours et en émet un nouveau (lien perdu ou divulgué)."""
    demande = _verrouiller(demande_id)
    JetonSuivi.objects.filter(demande=demande, revoque_le__isnull=True).update(revoque_le=timezone.now())
    jeton = emettre_jeton(demande)
    _evenement(demande, "jeton_renouvele", demande.etat, demande.etat, acteur=acteur)
    return jeton


# --- Invariants ---------------------------------------------------------------------------------------


def verifier_invariants(variantes=None):
    """Retourne les écarts (sans rien corriger) : stock_reserve = réservations de commande actives
    + détentions de demande actives, et 0 <= stock_reserve <= stock_physique."""
    qs = Variante.objects.all() if variantes is None else Variante.objects.filter(pk__in=variantes)
    commandes = dict(
        Reservation.objects.filter(statut=StatutReservation.ACTIVE)
        .values("variante_id")
        .annotate(n=Sum("quantite"))
        .values_list("variante_id", "n")
    )
    demandes = dict(
        DetentionDemande.objects.filter(statut=StatutDetention.ACTIVE)
        .values("variante_id")
        .annotate(n=Sum("quantite"))
        .values_list("variante_id", "n")
    )
    ecarts = []
    for v in qs.filter(Q(stock_reserve__gt=0) | Q(pk__in=list(commandes) + list(demandes))).only(
        "pk", "sku", "stock_reserve", "stock_physique"
    ):
        attendu = commandes.get(v.pk, 0) + demandes.get(v.pk, 0)
        if v.stock_reserve != attendu or not 0 <= v.stock_reserve <= v.stock_physique:
            ecarts.append({"variante": v.pk, "sku": v.sku, "reserve": v.stock_reserve, "attendu": attendu})
    return ecarts


CHAMPS_PARAMETRES = (
    "mode_actif",
    "coffrets_reservables",
    "detention_minutes",
    "plafond_absolu_minutes",
    "max_actives_par_numero",
    "objectif_rappel_minutes",
    "quantite_max",
    "demandes_par_heure_reseau",
    "telephone_contact",
    "whatsapp_contact",
    "message_horaires",
)


def _instantane(parametres):
    return {c: getattr(parametres, c) for c in CHAMPS_PARAMETRES}


@transaction.atomic
def modifier_parametres(valeurs, *, acteur):
    """Modifie les paramètres sous verrou et historise avant/après. Les contraintes en base restent l'arbitre."""
    inconnus = set(valeurs) - set(CHAMPS_PARAMETRES)
    if inconnus:
        raise ValueError(f"paramètres inconnus : {sorted(inconnus)}")
    ParametresReservation.courant()
    parametres = ParametresReservation.objects.select_for_update().get(pk=1)
    avant = _instantane(parametres)
    for champ, valeur in valeurs.items():
        setattr(parametres, champ, valeur)
    apres = _instantane(parametres)
    if apres == avant:
        return parametres, False
    parametres.modifie_par = acteur
    parametres.full_clean()
    parametres.save()
    HistoriqueParametres.objects.create(avant=avant, apres=apres, auteur=acteur)
    journal.info("paramètres de réservation modifiés : %s", sorted(k for k in apres if apres[k] != avant[k]))
    return parametres, True


def etat_retour_arriere():
    return {
        "mode_actif": ParametresReservation.courant().mode_actif,
        "demandes_actives": DemandeReservation.objects.filter(etat__in=ETATS_ACTIFS).count(),
        "detentions_actives": DetentionDemande.objects.filter(statut=StatutDetention.ACTIVE).count(),
        "ecarts": verifier_invariants(),
    }


def retour_arriere(*, acteur=None, motif="Retour arrière technique du parcours de réservation"):
    """Désactive le parcours puis rend tout le stock détenu, demande par demande (une transaction chacune).

    Préalable obligatoire à `migrate demandes_resa zero` : sans lui, les unités détenues resteraient comptées
    dans `stock_reserve` après suppression des tables. Les demandes et leur historique sont conservés.
    """
    modifier_parametres({"mode_actif": False}, acteur=acteur)
    terminees = 0
    for pk in DemandeReservation.objects.filter(etat__in=ETATS_ACTIFS).values_list("pk", flat=True).iterator():
        with transaction.atomic():
            demande = _verrouiller(pk)
            if demande.etat in ETATS_ACTIFS:
                _terminer(demande, Etat.ANNULEE, motif, acteur, "retour arrière")
                terminees += 1
    etat = etat_retour_arriere()
    etat["terminees"] = terminees
    return etat
