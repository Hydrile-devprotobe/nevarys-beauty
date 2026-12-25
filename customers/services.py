"""Services des comptes clients (D01) : inscription, OTP e-mail, connexion, sessions, données personnelles.

Principes : aucune réponse ne révèle si une adresse existe ; les codes ne sont jamais stockés en clair (empreinte
HMAC) ; les essais sont bornés par code et par fenêtre ; chaque changement de mot de passe invalide les sessions.
"""

import hashlib
import hmac
import logging
import math
import re
import secrets
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.db.models import F
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext as _

from core.journal import empreinte, evenement
from operations.models import AuditEvent, journaliser
from operations.outbox import mettre_en_file
from orders.models import Commande

from .models import (
    AdresseClient,
    Client,
    CodeVerification,
    ConsentementClient,
    Favori,
    JetonApi,
    LimiteClient,
    ObjetCode,
    TypeConsentement,
    normaliser_email,
)

journal = logging.getLogger("nevarys.limitation")

CLE_SESSION = "client_id"
CLE_VERSION = "client_version"
CLE_ACTIVITE = "client_activite"
VERSION_CGV = "recette-2026-11"
VERSION_CONFIDENTIALITE = "recette-2026-11"
# Hachage fictif (même coût que les vrais) pour égaliser le temps de réponse d'un e-mail inconnu.
_FAUX_HACHAGE = make_password("nevarys-hachage-factice")


# --- Limitation (fenêtre fixe, en base) ---------------------------------------------
#
# Invariants (E02-A A02 V02, COR-01) :
# I1. Une identité a au plus trois lignes : courante (seule écrite), précédente (rotation), héritée (transition).
# I2. La décision porte sur la SOMME des compteurs non échus de ces lignes, jamais sur la seule courante.
# I3. Un lot est atomique : si une demande est refusée, rien n'est écrit ; sinon toutes les demandes marquées
#     « consommer » sont incrémentées ensemble.
# I4. Les lignes verrouillées le sont dans un ordre total (clé croissante) : pas d'interblocage entre lots.
# I5. Une ligne échue (début + fenêtre dépassés) vaut 0 ; une ligne plus ancienne que CONSERVATION_LIMITES est inerte.
# I6. Toutes les fenêtres utilisées sont ≤ FENETRE_MAXIMALE_LIMITES (contrôlé par test).
# I7. Le délai de verrou est local à la transaction : la valeur précédente est restaurée avant la fin du bloc, pour
#     ne pas modifier le délai des transactions métier qui englobent ce lot.
# E02-A A02 : empreintes HMAC-SHA-256 à clé dédiée (pseudonymisation, jamais d'IP en clair). Une empreinte reste une
# donnée personnelle à protéger.

CONTEXTE_CLE_LIMITES = b"nevarys/limites/v1"
DELAI_VERROU_LIMITES = "2s"  # au-delà, la décision est indisponible (503), jamais accordée par défaut
FENETRE_MAXIMALE_LIMITES = timedelta(hours=1)  # plus grande fenêtre d'un appelant de LimiteClient
CONSERVATION_LIMITES = 2 * FENETRE_MAXIMALE_LIMITES  # au-delà, une ligne est inerte pour toute fenêtre


class LimiteIndisponible(Exception):
    """Compteurs inaccessibles (délai de verrou dépassé ou erreur de base) : aucune décision n'est prise."""


class BudgetAtteint(LimiteIndisponible):
    """Budget global de lignes d'identités atteint : aucune nouvelle identité n'est admise (503, V03-02)."""


class ConfigurationIncompatible(LimiteIndisponible):
    """Configuration de limitation divergente entre processus ou non concordante : refus sûr (503, V03-01)."""


# Lignes réservées (préfixe cfg-) : jamais lues comme compteurs d'identité, jamais purgées par le cycle normal.
CLE_EPOQUE = "cfg-epoque"  # compteur = époque active ; debut = dernière activation (fenêtre de rotation)
CLE_BUDGET = "cfg-budget"  # compteur = nombre d'identités comptées (exact, maintenu dans chaque transaction)
PREFIXE_CONFIG = "cfg-"
PREFIXE_EMPREINTE_CONFIG = "cfg-fp:"  # une ligne par empreinte de configuration admise pour l'époque
PREFIXE_PRECEDENTE = "cfg-prec:"  # empreinte de la clé précédente exigée pendant la fenêtre qui suit une rotation


@dataclass(frozen=True)
class DecisionLimite:
    autorise: bool
    compteur: int
    reessai_s: int
    reservation: tuple | None = None  # (cle, debut) de la ligne incrémentée : permet de la libérer (V03-04)


@dataclass(frozen=True)
class Demande:
    """Une demande de limitation. consommer=False : vérification seule, sans incrément."""

    portee: str
    valeur: str
    maximum: int | None  # None : incrément seul (compatibilité de compter)
    fenetre: timedelta
    consommer: bool = True


def _cle_courante_limites():
    saisie = settings.NEVARYS_CLE_LIMITES
    if saisie:
        return saisie.encode()
    # Repli hors production : clé dérivée de SECRET_KEY avec un contexte propre (séparation des usages).
    return hmac.new(settings.SECRET_KEY.encode(), CONTEXTE_CLE_LIMITES, hashlib.sha256).digest()


def _heritage_actif():
    jusqu = parse_datetime(settings.NEVARYS_LIMITES_HERITAGE_JUSQU or "")
    return jusqu is not None and timezone.now() < jusqu


def _cles_de_lecture(portee, valeur):
    """Clés de lignes d'une identité. La première est la courante (seule écrite) ; les suivantes sont lues seulement :
    clé précédente pendant une rotation, empreinte SHA-256 héritée pendant la transition (fenêtre bornée)."""
    message = f"{portee}:{valeur}".encode()
    cles = [hmac.new(_cle_courante_limites(), message, hashlib.sha256).hexdigest()[:64]]
    if settings.NEVARYS_CLE_LIMITES_PRECEDENTE:
        cles.append(
            hmac.new(settings.NEVARYS_CLE_LIMITES_PRECEDENTE.encode(), message, hashlib.sha256).hexdigest()[:64]
        )
    if _heritage_actif():
        cles.append(hashlib.sha256(message).hexdigest()[:40])
    return cles


def _echue(ligne, maintenant, fenetre):
    return maintenant - ligne.debut > fenetre


def _reessai(ligne, maintenant, fenetre):
    restant = (ligne.debut + fenetre - maintenant).total_seconds()
    return max(1, math.ceil(restant))


def _bilan(demandes, cles_par, lignes, maintenant):
    """Décisions à partir d'un état de lignes (verrouillé ou non). Ne modifie rien."""
    decisions = []
    for demande, cles in zip(demandes, cles_par, strict=True):
        total, reessai = 0, 0
        for cle in cles:
            ligne = lignes.get(cle)
            if ligne is None or _echue(ligne, maintenant, demande.fenetre):
                continue
            total += ligne.compteur
            if ligne.compteur:
                reessai = max(reessai, _reessai(ligne, maintenant, demande.fenetre))
        refus = demande.maximum is not None and total >= demande.maximum
        decisions.append(DecisionLimite(not refus, total, max(1, reessai) if refus else 0))
    return decisions


_DELAI_VALIDE = re.compile(r"[0-9A-Za-z .]{1,20}")


def _lire_delai_verrou():
    with connection.cursor() as curseur:
        curseur.execute("SHOW lock_timeout")
        return curseur.fetchone()[0]


def _fixer_delai_verrou(valeur):
    if not _DELAI_VALIDE.fullmatch(valeur):  # valeur issue de SHOW ou de la constante : jamais de saisie
        raise ValueError("délai de verrou invalide")
    with connection.cursor() as curseur:
        curseur.execute(f"SET LOCAL lock_timeout = '{valeur}'")


def _ecrire(demandes, cles_par, lignes, decisions, maintenant):
    """Lot entièrement accepté : incrémente la courante de chaque demande « consommer » (I3)."""
    resultat = []
    for demande, cles, decision in zip(demandes, cles_par, decisions, strict=True):
        if not demande.consommer:
            resultat.append(decision)
            continue
        ligne = lignes[cles[0]]
        if _echue(ligne, maintenant, demande.fenetre):
            ligne.compteur, ligne.debut = 0, maintenant
        ligne.compteur += 1
        ligne.save(update_fields=["compteur", "debut"])
        resultat.append(DecisionLimite(True, decision.compteur + 1, 0, reservation=(ligne.cle, ligne.debut)))
    return resultat


class _LotRefuse(Exception):
    """Interne : un lot refusé après verrouillage annule ses écritures (rollback du bloc atomique)."""

    def __init__(self, decisions):
        super().__init__()
        self.decisions = decisions


# --- Barrière de configuration (V03-01) et budget global (V03-02) ----------------------------------------------
#
# Empreinte de configuration : HMAC-SHA-256 à clé courante, liée à l'époque. Deux processus de même époque mais de
# clés différentes produisent deux empreintes : le second est refusé (503) au lieu d'écrire des compteurs divergents.
# Les lignes cfg- sont dans la même table : elles ne sont jamais lues comme compteurs et jamais purgées.


def _empreinte_configuration(epoque, cle=None):
    cle = cle.encode() if cle else _cle_courante_limites()
    message = f"nevarys/limites/configuration/v1|{epoque}".encode()
    return hmac.new(cle, message, hashlib.sha256).hexdigest()[:32]


def _verifier_configuration(maintenant):
    """Lève ConfigurationIncompatible si ce processus n'est pas dans la configuration admise (lecture sans verrou).

    Trois contrôles : même époque, même clé courante, et — pendant la fenêtre maximale qui suit une rotation — même clé
    PRÉCÉDENTE : sans elle, un processus ignorerait les compteurs antérieurs à la rotation (perte silencieuse).
    """
    epoque = settings.NEVARYS_EPOQUE_LIMITES
    lignes = _lignes_configuration()
    if CLE_EPOQUE not in lignes:  # premier démarrage : l'époque configurée devient l'époque active
        LimiteClient.objects.bulk_create(
            [LimiteClient(cle=CLE_EPOQUE, debut=maintenant, compteur=epoque)], ignore_conflicts=True
        )
        lignes = _lignes_configuration()
    active = lignes.get(CLE_EPOQUE)
    if active is None or active.compteur != epoque:
        raise ConfigurationIncompatible("époque")
    attendue = PREFIXE_EMPREINTE_CONFIG + _empreinte_configuration(epoque)
    enregistrees = {cle for cle in lignes if cle.startswith(PREFIXE_EMPREINTE_CONFIG)}
    if not enregistrees:  # aucune configuration enregistrée pour l'époque : celle-ci est admise
        LimiteClient.objects.bulk_create([LimiteClient(cle=attendue, debut=maintenant)], ignore_conflicts=True)
    elif enregistrees != {attendue}:
        raise ConfigurationIncompatible("empreinte")  # autre configuration, ou divergence entre processus
    exigees = {cle for cle in lignes if cle.startswith(PREFIXE_PRECEDENTE)}
    if exigees and maintenant - active.debut <= FENETRE_MAXIMALE_LIMITES:
        precedente = settings.NEVARYS_CLE_LIMITES_PRECEDENTE
        if not precedente or exigees != {PREFIXE_PRECEDENTE + _empreinte_configuration(epoque - 1, precedente)}:
            raise ConfigurationIncompatible("clé précédente absente ou différente pendant la fenêtre de rotation")


def _lignes_configuration():
    return {ligne.cle: ligne for ligne in LimiteClient.objects.filter(cle__startswith=PREFIXE_CONFIG)}


def _garantir_budget(maintenant):
    """Crée la ligne de budget si elle manque (la migration la crée normalement). Comptage exact à la création."""
    if not LimiteClient.objects.filter(cle=CLE_BUDGET).exists():
        compte = LimiteClient.objects.exclude(cle__startswith=PREFIXE_CONFIG).count()
        LimiteClient.objects.bulk_create(
            [LimiteClient(cle=CLE_BUDGET, debut=maintenant, compteur=compte)], ignore_conflicts=True
        )


def _verrouiller_budget():
    return LimiteClient.objects.select_for_update().get(cle=CLE_BUDGET)


def _ajuster_budget(ligne_budget, delta):
    """Ajuste le compteur d'identités (ligne déjà verrouillée par l'appelant). Refus si budget atteint."""
    nouveau = ligne_budget.compteur + delta
    maximum = settings.NEVARYS_LIMITES_BUDGET_LIGNES
    if delta > 0 and maximum > 0 and nouveau > maximum:
        raise BudgetAtteint("budget de lignes d'identités atteint")
    ligne_budget.compteur = max(0, nouveau)
    ligne_budget.save(update_fields=["compteur"])


class _IdentitePurgee(Exception):
    """Interne : une identité lue dans l'aperçu a disparu (purge) avant d'être verrouillée."""


def consommer_lot(demandes):
    """Décide un lot de demandes de façon atomique (I1 à I7). Retourne une décision par demande, dans l'ordre.

    Un refus d'une demande quelconque n'écrit rien (V03-04 : aucune réservation). Lève LimiteIndisponible (503) si le
    stockage ne répond pas, si la configuration est incompatible (V03-01) ou si le budget d'identités est atteint
    (V03-02). Lecture préalable sans verrou : un refus fondé sur des compteurs déjà atteints n'écrit ni ne crée
    aucune ligne, ce qui borne le coût des abus.
    """
    demandes = list(demandes)
    maintenant = timezone.now()
    cles_par = [_cles_de_lecture(d.portee, d.valeur) for d in demandes]
    courantes = [cles[0] for demande, cles in zip(demandes, cles_par, strict=True) if demande.consommer]
    if len(set(courantes)) != len(courantes):
        raise ValueError("une même clé courante figure deux fois dans un lot")
    tous = sorted({cle for cles in cles_par for cle in cles})
    try:
        if settings.NEVARYS_VERIFIER_CONFIGURATION_LIMITES:
            _verifier_configuration(maintenant)
        lues = {ligne.cle: ligne for ligne in LimiteClient.objects.filter(cle__in=tous)}
        apercu = _bilan(demandes, cles_par, lues, maintenant)
        if not all(decision.autorise for decision in apercu):
            return _tracer(demandes, apercu)
        # Le verrou global du budget n'est pris que pour CRÉER une identité : une identité connue n'attend que sa ligne.
        manquantes = [cle for cle in courantes if cle not in lues]
        try:
            return _tracer(demandes, _decider_sous_verrous(demandes, cles_par, courantes, manquantes, tous, maintenant))
        except _IdentitePurgee:  # purgée entre l'aperçu et le verrou : reprise unique, budget verrouillé d'abord
            return _tracer(demandes, _decider_sous_verrous(demandes, cles_par, courantes, courantes, tous, maintenant))
    except DatabaseError as exc:
        raise LimiteIndisponible("lot") from exc


def _tracer(demandes, decisions):
    """Refus de limite tracés pour la supervision : la portée seulement, jamais la valeur comptée."""
    refusees = sorted({d.portee for d, decision in zip(demandes, decisions, strict=True) if not decision.autorise})
    if refusees:
        journal.warning("essais épuisés ; portée=%s", ",".join(refusees))
    return decisions


def _decider_sous_verrous(demandes, cles_par, courantes, a_creer, tous, maintenant):
    """Partie verrouillée de consommer_lot. Ordre des verrous : budget (si création), puis identités par clé."""
    try:
        with transaction.atomic():
            ancien = _lire_delai_verrou()
            try:
                _fixer_delai_verrou(DELAI_VERROU_LIMITES)
                ligne_budget = None
                if a_creer:
                    _garantir_budget(maintenant)
                    ligne_budget = _verrouiller_budget()
                    LimiteClient.objects.bulk_create(
                        [LimiteClient(cle=cle, debut=maintenant) for cle in a_creer], ignore_conflicts=True
                    )
                lignes = {
                    ligne.cle: ligne
                    for ligne in LimiteClient.objects.select_for_update().filter(cle__in=tous).order_by("cle")
                }
                if any(cle not in lignes for cle in courantes):
                    raise _IdentitePurgee
                if ligne_budget is not None:
                    # Seules les lignes créées par cette transaction portent l'horodatage de l'appel : pas de double
                    # comptage avec une identité déjà existante ou créée par une autre transaction.
                    nouvelles = sum(1 for cle in a_creer if lignes[cle].debut == maintenant)
                    if nouvelles:
                        _ajuster_budget(ligne_budget, nouvelles)  # BudgetAtteint : annule aussi les insertions
                decisions = _bilan(demandes, cles_par, lignes, maintenant)
                if not all(decision.autorise for decision in decisions):
                    raise _LotRefuse(decisions)  # annule aussi les lignes créées et le budget ci-dessus
                return _ecrire(demandes, cles_par, lignes, decisions, maintenant)
            finally:
                _fixer_delai_verrou(ancien)  # I7 : restauré avant la sortie du bloc
    except _LotRefuse as refus:
        return refus.decisions


def consommer(portee, valeur, maximum, fenetre):
    """Vérifie puis incrémente une seule demande (voir consommer_lot)."""
    return consommer_lot([Demande(portee, valeur, maximum, fenetre)])[0]


def limite_atteinte(portee, valeur, maximum, fenetre):
    maintenant = timezone.now()
    lignes = LimiteClient.objects.filter(cle__in=_cles_de_lecture(portee, valeur))
    total = sum(ligne.compteur for ligne in lignes if not _echue(ligne, maintenant, fenetre))
    return total >= maximum


def compter(portee, valeur, fenetre):
    """Incrémente la demande (sans plafond) et retourne le compteur effectif. Lève LimiteIndisponible."""
    try:
        return consommer_lot([Demande(portee, valeur, None, fenetre)])[0].compteur
    except DatabaseError as exc:
        raise LimiteIndisponible(portee) from exc


def liberer_reservation(reservation):
    """Annule l'incrément d'une réservation métier si la fenêtre est toujours la même (V03-04). Retourne 0 ou 1.

    Une ligne réouverte entre-temps (autre debut) ou purgée n'est pas touchée (aucune autre fenêtre décrémentée).
    """
    cle, debut = reservation
    return LimiteClient.objects.filter(cle=cle, debut=debut, compteur__gt=0).update(compteur=F("compteur") - 1)


def reinitialiser_limite(portee, valeur):
    """Supprime les identités d'une demande et décrémente le budget du nombre réellement supprimé (exact)."""
    maintenant = timezone.now()
    with transaction.atomic():
        _garantir_budget(maintenant)
        ligne_budget = _verrouiller_budget()
        supprimees = (
            LimiteClient.objects.filter(cle__in=_cles_de_lecture(portee, valeur))
            .exclude(cle__startswith=PREFIXE_CONFIG)
            .delete()[0]
        )
        if supprimees:
            ligne_budget.compteur = max(0, ligne_budget.compteur - supprimees)
            ligne_budget.save(update_fields=["compteur"])


def purger_limites(maintenant, taille_lot=5000):
    """Supprime les lignes inertes (plus anciennes que CONSERVATION_LIMITES), par lots bornés. Retourne le nombre.

    Les lignes cfg- ne sont jamais purgées. Le budget est décrémenté du nombre réellement supprimé. La suppression
    répète la condition d'inertie sous verrou : une ligne réactivée entre la sélection et la suppression est conservée.
    """
    limite = maintenant - CONSERVATION_LIMITES
    supprimees = 0
    while True:
        identifiants = list(
            LimiteClient.objects.filter(debut__lt=limite)
            .exclude(cle__startswith=PREFIXE_CONFIG)
            .values_list("pk", flat=True)[:taille_lot]
        )
        if not identifiants:
            return supprimees
        with transaction.atomic():
            _garantir_budget(maintenant)
            ligne_budget = _verrouiller_budget()
            effacees = LimiteClient.objects.filter(pk__in=identifiants, debut__lt=limite).delete()[0]
            if effacees:
                ligne_budget.compteur = max(0, ligne_budget.compteur - effacees)
                ligne_budget.save(update_fields=["compteur"])
        supprimees += effacees


# --- Époques de configuration : préparation et activation (V03-01) --------------------------------------------


def _epoque_active():
    ligne = LimiteClient.objects.filter(cle=CLE_EPOQUE).first()
    return None if ligne is None else ligne.compteur


def etat_configuration():
    """État sans aucune valeur secrète ni empreinte (pour l'exploitation)."""
    budget = LimiteClient.objects.filter(cle=CLE_BUDGET).first()
    ligne_epoque = LimiteClient.objects.filter(cle=CLE_EPOQUE).first()
    return {
        "epoque_active": None if ligne_epoque is None else ligne_epoque.compteur,
        "epoque_configuree": settings.NEVARYS_EPOQUE_LIMITES,
        "empreintes_enregistrees": LimiteClient.objects.filter(cle__startswith=PREFIXE_EMPREINTE_CONFIG).count(),
        "identites_comptees": None if budget is None else budget.compteur,
        "budget_maximum": settings.NEVARYS_LIMITES_BUDGET_LIGNES,
        "verification_active": settings.NEVARYS_VERIFIER_CONFIGURATION_LIMITES,
    }


def preparer_epoque():
    """Enregistre l'empreinte de la configuration NOUVELLE pour l'époque suivante (rotation de NEVARYS_CLE_LIMITES).

    Preuves exigées : NEVARYS_CLE_LIMITES_PRECEDENTE fournie et concordante avec l'empreinte enregistrée (la chaîne
    de clés est prouvée) ; époque configurée = époque active + 1 ; une rotation précédente a plus d'une fenêtre
    (FENETRE_MAXIMALE_LIMITES). Pendant la préparation, deux empreintes coexistent : tous les processus sont refusés
    (503) jusqu'à l'activation. C'est un arrêt contrôlé, documenté dans la procédure.
    """
    precedente = settings.NEVARYS_CLE_LIMITES_PRECEDENTE
    if not precedente or not settings.NEVARYS_CLE_LIMITES:
        raise ConfigurationIncompatible("rotation sans clé courante et clé précédente")
    maintenant = timezone.now()
    with transaction.atomic():
        ligne = LimiteClient.objects.select_for_update().filter(cle=CLE_EPOQUE).first()
        if ligne is None:
            raise ConfigurationIncompatible("époque non initialisée")
        if settings.NEVARYS_EPOQUE_LIMITES != ligne.compteur + 1:
            raise ConfigurationIncompatible("l'époque configurée doit être l'époque active + 1")
        if maintenant - ligne.debut < FENETRE_MAXIMALE_LIMITES:
            raise ConfigurationIncompatible("rotation trop proche de la précédente")
        attendue = PREFIXE_EMPREINTE_CONFIG + _empreinte_configuration(ligne.compteur, precedente)
        enregistrees = set(
            LimiteClient.objects.filter(cle__startswith=PREFIXE_EMPREINTE_CONFIG).values_list("cle", flat=True)
        )
        if enregistrees != {attendue}:
            raise ConfigurationIncompatible("chaîne de clés non concordante")
        LimiteClient.objects.bulk_create(
            [
                LimiteClient(
                    cle=PREFIXE_EMPREINTE_CONFIG + _empreinte_configuration(settings.NEVARYS_EPOQUE_LIMITES),
                    debut=maintenant,
                )
            ],
            ignore_conflicts=True,
        )
    return etat_configuration()


def activer_epoque():
    """Active l'époque configurée : retire les empreintes anciennes, avance l'époque. Refus sans préparation."""
    maintenant = timezone.now()
    epoque = settings.NEVARYS_EPOQUE_LIMITES
    nouvelle = PREFIXE_EMPREINTE_CONFIG + _empreinte_configuration(epoque)
    with transaction.atomic():
        ligne = LimiteClient.objects.select_for_update().filter(cle=CLE_EPOQUE).first()
        if ligne is None:
            raise ConfigurationIncompatible("époque non initialisée")
        anciennes = LimiteClient.objects.filter(cle__startswith=PREFIXE_EMPREINTE_CONFIG).exclude(cle=nouvelle)
        if ligne.compteur == epoque:  # déjà active : seules les empreintes obsolètes sont retirées
            anciennes.delete()
            return etat_configuration()
        if ligne.compteur != epoque - 1:
            raise ConfigurationIncompatible("activation hors séquence")
        if not LimiteClient.objects.filter(cle=nouvelle).exists():
            raise ConfigurationIncompatible("préparation absente")
        # La clé précédente est celle de l'époque quittée : elle sera exigée de chaque processus pendant la fenêtre.
        precedente = settings.NEVARYS_CLE_LIMITES_PRECEDENTE
        quittee = _empreinte_configuration(epoque - 1, precedente) if precedente else None
        if quittee is None or not anciennes.filter(cle=PREFIXE_EMPREINTE_CONFIG + quittee).exists():
            raise ConfigurationIncompatible("clé précédente absente ou non concordante")
        anciennes.delete()
        LimiteClient.objects.filter(cle__startswith=PREFIXE_PRECEDENTE).delete()
        LimiteClient.objects.create(cle=PREFIXE_PRECEDENTE + quittee, debut=maintenant)
        ligne.compteur = epoque
        ligne.debut = maintenant
        ligne.save(update_fields=["compteur", "debut"])
    return etat_configuration()


def _fenetre_connexion():
    return timedelta(minutes=settings.NEVARYS_CLIENT_CONNEXION_FENETRE_MIN)


# --- Codes OTP ------------------------------------------------------------------------


def _empreinte(client, objet, code):
    message = f"{client.pk}:{objet}:{code}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def envoyer_code(client, objet):
    """Génère un code à 6 chiffres, invalide les précédents et le met en file (e-mail). Retourne False si bridé."""
    fenetre = timedelta(minutes=10)
    if not consommer("envoi", f"{client.pk}:{objet}", 5, fenetre).autorise:
        return False
    code = f"{secrets.randbelow(10**6):06d}"
    with transaction.atomic():
        CodeVerification.objects.filter(client=client, objet=objet, utilise_le__isnull=True).update(
            utilise_le=timezone.now()
        )
        enregistrement = CodeVerification.objects.create(
            client=client,
            objet=objet,
            empreinte=_empreinte(client, objet, code),
            expire_le=timezone.now() + timedelta(minutes=settings.NEVARYS_CLIENT_OTP_MINUTES),
        )
        mettre_en_file(
            "code_verification",
            f"code-{enregistrement.pk}",
            client.email,
            client=client.pk,
            objet=objet,
            code=code,
            minutes=settings.NEVARYS_CLIENT_OTP_MINUTES,
        )
    return True


RESULTAT_OK, RESULTAT_INVALIDE, RESULTAT_EXPIRE, RESULTAT_BLOQUE = "ok", "invalide", "expire", "bloque"


def verifier_code(client, objet, saisie):
    """Contrôle un code. Le code est verrouillé après NEVARYS_CLIENT_OTP_ESSAIS saisies fausses."""
    saisie = "".join(ch for ch in (saisie or "") if ch.isdigit())
    with transaction.atomic():
        code = (
            CodeVerification.objects.select_for_update()
            .filter(client=client, objet=objet, utilise_le__isnull=True)
            .order_by("-cree_le")
            .first()
        )
        if code is None or code.expire_le <= timezone.now():
            return RESULTAT_EXPIRE
        if code.essais >= settings.NEVARYS_CLIENT_OTP_ESSAIS:
            return RESULTAT_BLOQUE
        code.essais += 1
        if len(saisie) == 6 and hmac.compare_digest(code.empreinte, _empreinte(client, objet, saisie)):
            code.utilise_le = timezone.now()
            code.save(update_fields=["essais", "utilise_le"])
            return RESULTAT_OK
        code.save(update_fields=["essais"])
        return RESULTAT_BLOQUE if code.essais >= settings.NEVARYS_CLIENT_OTP_ESSAIS else RESULTAT_INVALIDE


def essais_restants(client, objet):
    code = (
        CodeVerification.objects.filter(client=client, objet=objet, utilise_le__isnull=True)
        .order_by("-cree_le")
        .first()
    )
    if code is None:
        return 0
    return max(0, settings.NEVARYS_CLIENT_OTP_ESSAIS - code.essais)


# --- Inscription ------------------------------------------------------------------------


class InscriptionRefusee(Exception):
    def __init__(self, erreurs):
        self.erreurs = erreurs


def valider_mot_de_passe(mot_de_passe, client=None):
    try:
        validate_password(mot_de_passe, user=client)
    except ValidationError as exc:
        return list(exc.messages)
    return []


def consigner(client, type_consentement, accorde, version=""):
    return ConsentementClient.objects.create(client=client, type=type_consentement, accorde=accorde, version=version)


def etat_consentement(client, type_consentement):
    ligne = client.consentements.filter(type=type_consentement).first()
    return bool(ligne and ligne.accorde)


def inscrire(email, mot_de_passe, prenom="", nom="", telephone="", actualites=False):
    """Crée un compte non vérifié et envoie un code. Retourne (client|None, cree).

    Si l'adresse existe déjà, aucune information n'est divulguée à l'écran : le titulaire reçoit un e-mail
    l'invitant à se connecter, et le visiteur voit la même page « saisissez le code ».
    """
    email = normaliser_email(email)
    existant = Client.objects.filter(email=email).first()
    if existant is not None and existant.actif:
        make_password(mot_de_passe)  # égalise le temps de traitement
        if existant.verifie:
            mettre_en_file(
                "compte_existant", f"existant-{existant.pk}-{timezone.now():%Y%m%d%H}", email, client=existant.pk
            )
        else:
            envoyer_code(existant, ObjetCode.INSCRIPTION)  # inscription jamais confirmée : nouveau code
        return existant, False
    erreurs = valider_mot_de_passe(mot_de_passe)
    if erreurs:
        raise InscriptionRefusee({"mot_de_passe": erreurs})
    with transaction.atomic():
        client = Client(email=email, prenom=prenom.strip(), nom=nom.strip(), telephone=telephone)
        client.definir_mot_de_passe(mot_de_passe)
        try:
            client.save()
        except IntegrityError:
            return Client.objects.filter(email=email).first(), False
        consigner(client, TypeConsentement.CGV, True, VERSION_CGV)
        consigner(client, TypeConsentement.CONFIDENTIALITE, True, VERSION_CONFIDENTIALITE)
        consigner(client, TypeConsentement.ACTUALITES, bool(actualites), "")
        journaliser(AuditEvent.Action.CLIENT_INSCRIT, acteur_libelle="client", cible=client)
    envoyer_code(client, ObjetCode.INSCRIPTION)
    return client, True


def confirmer_email(client):
    """Marque l'e-mail vérifié et rattache les commandes invitées passées avec cette adresse."""
    with transaction.atomic():
        if client.email_verifie_le is None:
            client.email_verifie_le = timezone.now()
            client.save(update_fields=["email_verifie_le", "maj_le"])
            journaliser(AuditEvent.Action.CLIENT_VERIFIE, acteur_libelle="client", cible=client)
        rattachees = rattacher_commandes_invitees(client)
    return rattachees


def rattacher_commandes_invitees(client):
    """Rattache uniquement des commandes dont l'e-mail correspond à l'adresse vérifiée du compte."""
    if not client.verifie:
        return 0
    return Commande.objects.filter(client__isnull=True, email__iexact=client.email).update(client=client)


# --- Connexion et session ----------------------------------------------------------------

ESSAIS_MOT_DE_PASSE = 5
FENETRE_MOT_DE_PASSE = timedelta(minutes=15)


def essai_mot_de_passe(client, saisie):
    """Mot de passe actuel d'un client déjà connecté (web et application, même compteur). Retourne (statut, attente_s),
    statut ∈ {ok, faux, bride}. L'essai est compté avant la vérification (R-124) et rendu s'il réussit. Lève
    LimiteIndisponible (503) sans avoir vérifié le secret."""
    decision = consommer("mdp", client.pk, ESSAIS_MOT_DE_PASSE, FENETRE_MOT_DE_PASSE)
    if not decision.autorise:
        return "bride", decision.reessai_s
    if not client.verifier_mot_de_passe(saisie):
        return "faux", 0
    liberer_reservation(decision.reservation)
    return "ok", 0


def authentifier(email, mot_de_passe, ip):
    """Retourne (client, motif). motif ∈ {ok, invalide, bride, non_verifie}. Temps de réponse égalisé."""
    email = normaliser_email(email)
    fenetre = _fenetre_connexion()
    maximum = settings.NEVARYS_CLIENT_CONNEXION_ECHECS_MAX
    # R-124 : l'essai est compté AVANT la vérification, dans un seul lot verrouillé ; des requêtes parallèles ne
    # dépassent jamais le maximum. Une réussite rend l'essai.
    par_compte, par_adresse = consommer_lot(
        [Demande("connexion", email, maximum, fenetre), Demande("connexion-ip", ip, maximum * 6, fenetre)]
    )
    if not (par_compte.autorise and par_adresse.autorise):
        evenement("auth.blocage_client", compte=empreinte(email), origine=empreinte(ip))
        return None, "bride"
    client = Client.objects.filter(email=email, supprime_le__isnull=True).first()
    if client is None:
        from django.contrib.auth.hashers import check_password

        check_password(mot_de_passe, _FAUX_HACHAGE)
        valide = False
    else:
        valide = client.verifier_mot_de_passe(mot_de_passe)
    if not valide:
        journal.warning("connexion client refusée ; compte=%s origine=%s", empreinte(email), empreinte(ip))
        return None, "invalide"
    reinitialiser_limite("connexion", email)
    liberer_reservation(par_adresse.reservation)
    if not client.verifie:
        return client, "non_verifie"
    return client, "ok"


def ouvrir_session(request, client):
    """Nouvelle session (anti-fixation) en conservant le panier et les commandes de l'appareil."""
    conserve = {cle: request.session.get(cle) for cle in ("panier", "commandes") if request.session.get(cle)}
    request.session.cycle_key()
    request.session.update(conserve)
    request.session[CLE_SESSION] = client.pk
    request.session[CLE_VERSION] = client.version_session
    request.session[CLE_ACTIVITE] = int(timezone.now().timestamp())
    Client.objects.filter(pk=client.pk).update(derniere_connexion=timezone.now())
    request.client = client


def fermer_session(request):
    for cle in (CLE_SESSION, CLE_VERSION, CLE_ACTIVITE):
        request.session.pop(cle, None)
    request.client = None


def invalider_sessions(client):
    Client.objects.filter(pk=client.pk).update(version_session=client.version_session + 1)
    client.version_session += 1


def changer_mot_de_passe(client, nouveau):
    client.definir_mot_de_passe(nouveau)
    client.version_session += 1
    client.save(update_fields=["mot_de_passe", "version_session", "maj_le"])
    journaliser(AuditEvent.Action.CLIENT_MDP_MODIFIE, acteur_libelle="client", cible=client)
    mettre_en_file("mot_de_passe_modifie", f"mdp-{client.pk}-{client.version_session}", client.email, client=client.pk)


# --- Suppression et anonymisation ---------------------------------------------------------


def supprimer_compte(client):
    """Anonymise le client. Les commandes restent (obligations comptables et fiscales) mais sont détachées des
    données de contact directes lorsque la durée de conservation configurée est dépassée (voir commande de purge)."""
    ancien_email = client.email
    with transaction.atomic():
        from . import crm

        crm.clore_profil(ancien_email)
        client.adresses.all().delete()
        client.favoris.all().delete()
        client.jetons.all().delete()
        client.appareils_push.all().delete()  # jetons push : jamais conservés après la suppression
        client.codes.all().delete()
        client.consentements.all().delete()
        Commande.objects.filter(client=client).update(client=None)
        client.email = f"supprime-{client.pk}@anonyme.invalide"
        client.mot_de_passe = ""
        client.prenom = client.nom = client.telephone = ""
        client.supprime_le = timezone.now()
        client.version_session += 1
        client.save()
        journaliser(AuditEvent.Action.CLIENT_SUPPRIME, acteur_libelle="client", cible=client)
    mettre_en_file("compte_supprime", f"suppression-{client.pk}", ancien_email, client=client.pk, adresse=ancien_email)


# --- Adresses --------------------------------------------------------------------------------


def enregistrer_adresse(client, adresse, par_defaut):
    with transaction.atomic():
        existantes = Client.objects.select_for_update().get(pk=client.pk).adresses.count()
        if adresse.pk is None and existantes >= AdresseClient.MAXIMUM:
            raise ValidationError(
                _("Vous pouvez enregistrer %(n)d adresses au maximum.") % {"n": AdresseClient.MAXIMUM}
            )
        adresse.client = client
        adresse.par_defaut = par_defaut or existantes == 0
        if adresse.par_defaut:
            client.adresses.exclude(pk=adresse.pk).update(par_defaut=False)
        adresse.save()
    return adresse


def supprimer_adresse(client, adresse):
    with transaction.atomic():
        etait_defaut = adresse.par_defaut
        adresse.delete()
        if etait_defaut:
            suivante = client.adresses.first()
            if suivante:
                suivante.par_defaut = True
                suivante.save(update_fields=["par_defaut"])


# --- Export des données -------------------------------------------------------------------------


def exporter_donnees(client):
    return {
        "client": {
            "email": client.email,
            "prenom": client.prenom,
            "nom": client.nom,
            "telephone": client.telephone,
            "cree_le": client.cree_le.isoformat(),
            "email_verifie_le": client.email_verifie_le.isoformat() if client.email_verifie_le else None,
        },
        "adresses": [
            {
                "libelle": a.libelle,
                "nom_complet": a.nom_complet,
                "telephone": a.telephone,
                "zone": a.zone.libelle,
                "quartier": a.quartier,
                "repere": a.repere,
                "par_defaut": a.par_defaut,
            }
            for a in client.adresses.select_related("zone")
        ],
        "consentements": [
            {"type": c.type, "accorde": c.accorde, "version": c.version, "date": c.cree_le.isoformat()}
            for c in client.consentements.all()
        ],
        "favoris": [f.produit.slug for f in client.favoris.select_related("produit")],
        "commandes": [
            {
                "reference": c.reference,
                "date": c.cree_le.isoformat(),
                "total_fcfa": c.total,
                "statut_paiement": c.statut_paiement,
                "statut_livraison": c.statut_logistique,
            }
            for c in client.commandes.all()
        ],
    }


# --- Favoris (D04) --------------------------------------------------------------------------------


def ids_favoris(client):
    return set(client.favoris.values_list("produit_id", flat=True)) if client is not None else set()


def basculer_favori(client, produit):
    """Ajoute ou retire le favori. Retourne True si le produit est désormais favori. Idempotent sous concurrence."""
    with transaction.atomic():
        supprimes = Favori.objects.filter(client=client, produit=produit).delete()[0]
        if supprimes:
            return False
        try:
            with transaction.atomic():
                Favori.objects.create(client=client, produit=produit)
        except IntegrityError:
            pass  # créé en parallèle : l'état souhaité est atteint
        return True


def definir_favori(client, produit, voulu):
    """Variante idempotente pour l'API : PUT/DELETE aboutissent toujours à l'état demandé."""
    if voulu:
        Favori.objects.get_or_create(client=client, produit=produit)
    else:
        Favori.objects.filter(client=client, produit=produit).delete()


# --- Jetons d'accès de l'application ----------------------------------------------------------------


def _empreinte_jeton(brut):
    return hashlib.sha256(brut.encode()).hexdigest()


def creer_jeton(client, appareil=""):
    brut = secrets.token_urlsafe(32)
    JetonApi.objects.create(
        client=client,
        empreinte=_empreinte_jeton(brut),
        appareil=" ".join(appareil.split())[:60],
        expire_le=timezone.now() + timedelta(days=settings.NEVARYS_CLIENT_JETON_JOURS),
        version_session=client.version_session,
    )
    return brut


def client_par_jeton(brut):
    """Client du jeton, ou None : inconnu, expiré, révoqué, mot de passe changé depuis, compte supprimé."""
    if not brut or len(brut) > 100:
        return None
    jeton = JetonApi.objects.select_related("client").filter(empreinte=_empreinte_jeton(brut)).first()
    if jeton is None or jeton.revoque_le or jeton.expire_le <= timezone.now():
        return None
    client = jeton.client
    if client.supprime_le or not client.verifie or jeton.version_session != client.version_session:
        return None
    return client


def revoquer_jeton(brut):
    return JetonApi.objects.filter(empreinte=_empreinte_jeton(brut), revoque_le__isnull=True).update(
        revoque_le=timezone.now()
    )
