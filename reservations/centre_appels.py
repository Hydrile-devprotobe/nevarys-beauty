"""Centre d'appels (LOT 03, phase D) : file priorisée, prise en charge exclusive, tentatives, horaires, fiche client.

Règles :
- prise en charge par un seul agent à la fois (verrou de ligne, SKIP LOCKED pour « prendre la suivante ») ;
  une prise abandonnée redevient disponible après PRISE_MINUTES ;
- chaque tentative est horodatée et passe par reservations.services.noter_rappel (mêmes contrôles d'état) ;
- prochain rappel ramené dans les horaires d'ouverture (Africa/Douala, jours fermés exclus), jamais au-delà de
  l'échéance de détention : le rappel ne prolonge jamais la détention du stock ;
- WhatsApp : usage manuel seulement (aucun envoi automatique, aucune API) ;
- recherche client par numéro COMPLET uniquement, jamais par les quatre derniers chiffres ; aucune fusion automatique.
Ordre des verrous : DemandeReservation seule ici. L'expiration d'une demande échue est déléguée à
reservations.services.noter_rappel, dans SA propre transaction (ordre global des verrous du LOT 02).
"""

from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import Case, IntegerField, Q, Value, When
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser

from . import services as rs
from .models import (
    AppelDemande,
    CanalAppel,
    DemandeReservation,
    Etat,
    JourFerme,
    PlageHoraire,
    ResultatAppel,
)

PRISE_MINUTES = 15  # hypothèse pilote : au-delà, une prise sans action est considérée comme abandonnée
ETATS_A_APPELER = (Etat.RECUE, Etat.RAPPELEE)
CHIFFRES_MIN = 9  # numéro camerounais national complet (9 chiffres) ; jamais une recherche partielle


class AppelRefuse(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


# --- Horaires ----------------------------------------------------------------------------------------------


def _plages():
    return list(PlageHoraire.objects.order_by("jour", "ouverture"))


def est_ouvert(instant=None, plages=None, fermes=None):
    instant = timezone.localtime(instant or timezone.now())
    plages = _plages() if plages is None else plages
    fermes = set(JourFerme.objects.values_list("date", flat=True)) if fermes is None else fermes
    if instant.date() in fermes:
        return False
    return any(p.jour == instant.weekday() and p.ouverture <= instant.time() < p.fermeture for p in plages)


def prochaine_ouverture(instant=None, jours_max=14):
    """Premier instant ouvert à partir de `instant` (inclus). None si aucune plage n'est configurée."""
    instant = timezone.localtime(instant or timezone.now())
    plages = _plages()
    if not plages:
        return None
    fermes = set(JourFerme.objects.filter(date__gte=instant.date()).values_list("date", flat=True))
    if est_ouvert(instant, plages, fermes):
        return instant
    tz = instant.tzinfo
    for decalage in range(jours_max + 1):
        jour = (instant + timedelta(days=decalage)).date()
        if jour in fermes:
            continue
        for p in plages:
            if p.jour != jour.weekday():
                continue
            debut = datetime.combine(jour, p.ouverture, tzinfo=tz)
            if debut >= instant:
                return debut
    return None


def minutes_ouvrees_ecoulees(depuis, jusqu_a=None, plages=None, fermes=None):
    """Minutes écoulées pendant les heures d'ouverture seulement (objectif de rappel mesuré en heures ouvrées).

    `plages` et `fermes` peuvent être préchargés par l'appelant (liste de la file : aucune requête par ligne)."""
    jusqu_a = jusqu_a or timezone.now()
    if jusqu_a <= depuis:
        return 0
    plages = _plages() if plages is None else plages
    fermes = set(JourFerme.objects.values_list("date", flat=True)) if fermes is None else fermes
    total = 0
    debut, fin = timezone.localtime(depuis), timezone.localtime(jusqu_a)
    jour = debut.date()
    while jour <= fin.date():
        if jour not in fermes:
            for p in plages:
                if p.jour != jour.weekday():
                    continue
                a = max(debut, datetime.combine(jour, p.ouverture, tzinfo=debut.tzinfo))
                b = min(fin, datetime.combine(jour, p.fermeture, tzinfo=debut.tzinfo))
                if b > a:
                    total += (b - a).total_seconds() / 60
        jour += timedelta(days=1)
    return int(total)


# --- File ----------------------------------------------------------------------------------------------------


def _expiree(maintenant):
    return maintenant - timedelta(minutes=PRISE_MINUTES)


def file_priorisee(maintenant=None):
    """Demandes à appeler, dans l'ordre de traitement :
    1. rappel programmé échu (le plus ancien d'abord) ; 2. sans rappel programmé, jamais appelée d'abord ;
    3. rappel programmé futur, en fin de file ; puis échéance de détention la plus proche et ancienneté."""
    maintenant = maintenant or timezone.now()
    qs = DemandeReservation.objects.filter(etat__in=ETATS_A_APPELER, detention_jusqu_a__gt=maintenant)
    rang = Case(
        When(prochain_rappel_le__lte=maintenant, then=Value(0)),
        When(prochain_rappel_le__isnull=True, then=Value(1)),
        default=Value(2),
        output_field=IntegerField(),
    )
    return (
        qs.annotate(rang_file=rang)
        .order_by("rang_file", "prochain_rappel_le", "tentatives_rappel", "detention_jusqu_a", "cree_le")
        .select_related("agent")
    )


def disponible_pour(agent, maintenant=None):
    maintenant = maintenant or timezone.now()
    return (Q(agent__isnull=True) | Q(agent=agent) | Q(prise_le__lt=_expiree(maintenant))) & (
        Q(prochain_rappel_le__isnull=True) | Q(prochain_rappel_le__lte=maintenant)
    )


def _journal(demande, agent, operation, **details):
    journaliser(AuditEvent.Action.CENTRE_APPELS, acteur=agent, cible=demande, operation=operation, **details)


def prendre_suivante(agent, maintenant=None):
    """Prend la première demande disponible ; deux agents simultanés n'obtiennent jamais la même (SKIP LOCKED)."""
    if not agent.has_perm(rs.PERM_TRAITER):
        raise AppelRefuse("permission", _("Action non autorisée pour votre rôle."))
    maintenant = maintenant or timezone.now()
    with transaction.atomic():
        demande = (
            file_priorisee(maintenant)
            .filter(disponible_pour(agent, maintenant))
            .select_for_update(skip_locked=True, of=("self",))
            .first()
        )
        if demande is None:
            return None
        demande.agent, demande.prise_le = agent, maintenant
        demande.save(update_fields=["agent", "prise_le", "maj_le"])
        _journal(demande, agent, "prise")
    return demande


def prendre(demande_id, agent, maintenant=None):
    if not agent.has_perm(rs.PERM_TRAITER):
        raise AppelRefuse("permission", _("Action non autorisée pour votre rôle."))
    maintenant = maintenant or timezone.now()
    with transaction.atomic():
        demande = DemandeReservation.objects.select_for_update().get(pk=demande_id)
        if demande.etat not in ETATS_A_APPELER:
            raise AppelRefuse("etat", _("Cette demande n'est plus à appeler."))
        if (
            demande.agent_id
            and demande.agent_id != agent.pk
            and demande.prise_le
            and demande.prise_le >= _expiree(maintenant)
        ):
            raise AppelRefuse("prise", _("Demande déjà prise en charge par un autre membre de l'équipe."))
        demande.agent, demande.prise_le = agent, maintenant
        demande.save(update_fields=["agent", "prise_le", "maj_le"])
        _journal(demande, agent, "prise")
    return demande


def liberer(demande_id, agent):
    if not agent.has_perm(rs.PERM_TRAITER):  # LOT 05 (R-51, revue M-10) : contrôle côté service aussi
        raise AppelRefuse("permission", _("Action non autorisée pour votre rôle."))
    with transaction.atomic():
        demande = DemandeReservation.objects.select_for_update().get(pk=demande_id)
        if demande.agent_id == agent.pk:
            demande.agent, demande.prise_le = None, None
            demande.save(update_fields=["agent", "prise_le", "maj_le"])
            _journal(demande, agent, "liberation")
    return demande


def noter_appel(demande_id, *, agent, resultat, canal=CanalAppel.TELEPHONE, note="", rappel_dans_minutes=None):
    """Tentative horodatée. Le prochain rappel est placé dans les horaires et borné par l'échéance de détention."""
    if not agent.has_perm(rs.PERM_TRAITER):  # LOT 05 (R-51, revue M-10) : contrôle côté service aussi
        raise AppelRefuse("permission", _("Action non autorisée pour votre rôle."))
    if resultat not in ResultatAppel.values:
        raise AppelRefuse("resultat", _("Résultat d'appel inconnu."))
    if canal not in CanalAppel.values:
        raise AppelRefuse("canal", _("Canal inconnu."))
    maintenant = timezone.now()

    def _verifier_prise(demande):
        if (
            demande.agent_id
            and demande.agent_id != agent.pk
            and demande.prise_le
            and demande.prise_le >= _expiree(maintenant)
        ):
            raise AppelRefuse("prise", _("Demande prise en charge par un autre membre : aucune tentative enregistrée."))

    with transaction.atomic():
        _verifier_prise(DemandeReservation.objects.select_for_update().get(pk=demande_id))
    note = " ".join((note or "").split())[:120]
    # Hors de toute transaction englobante : si la demande est échue, noter_rappel valide l'expiration et la
    # libération du stock AVANT de refuser ; imbriquée, l'expiration serait annulée avec le refus (revue I-5).
    try:
        rs.noter_rappel(demande_id, acteur=agent, joint=resultat == ResultatAppel.JOINT, note=note)
    except rs.DemandeRefusee as refus:
        raise AppelRefuse(refus.code, refus.message) from refus
    with transaction.atomic():
        demande = DemandeReservation.objects.select_for_update().get(pk=demande_id)
        prochain = None
        if resultat != ResultatAppel.INVALIDE and rappel_dans_minutes:
            prochain = prochaine_ouverture(maintenant + timedelta(minutes=max(5, int(rappel_dans_minutes))))
            if prochain is not None and prochain >= demande.detention_jusqu_a:
                prochain = None  # au-delà de l'échéance : pas de rappel promis, le stock sera libéré à l'échéance
        AppelDemande.objects.create(
            demande=demande,
            agent=agent,
            resultat=resultat,
            canal=canal,
            note=note,
            prochain_rappel_le=prochain,
            hors_horaires=not est_ouvert(maintenant),
        )
        demande.prochain_rappel_le = prochain
        demande.agent, demande.prise_le = None, None  # l'appel clôt la prise en charge
        demande.save(update_fields=["prochain_rappel_le", "agent", "prise_le", "maj_le"])
        _journal(demande, agent, "appel", resultat=resultat, canal=canal)
    return demande


# --- Fiche client minimale ---------------------------------------------------------------------------------


def chiffres(valeur):
    return "".join(c for c in (valeur or "") if c.isdigit())


def fiche_par_numero(numero, acteur):
    """Demandes et commandes portant EXACTEMENT ce numéro (E.164). Jamais de recherche partielle, jamais de fusion.

    Retourne None si le numéro est incomplet ou invalide."""
    if len(chiffres(numero)) < CHIFFRES_MIN:
        return None
    from orders.models import Commande
    from orders.services import telephone_e164

    e164 = telephone_e164(numero)
    if not e164:
        return None
    from . import securite

    filtre = Q(telephone=e164)
    if securite.configuration_complete():
        filtre |= Q(telephone_hmac__in=securite.empreintes_acceptees("tel", e164))
    demandes = DemandeReservation.objects.filter(filtre).order_by("-cree_le")[:20]
    commandes = Commande.objects.filter(telephone=e164).order_by("-cree_le")[:20]
    demandes, commandes = list(demandes), list(commandes)
    # Traçabilité « qui a consulté quel client » sans écrire le numéro : références des fiches affichées.
    journaliser(
        AuditEvent.Action.CRM_ACCES,
        acteur=acteur,
        operation="fiche_numero_centre_appels",
        demandes=[d.reference for d in demandes],
        commandes=[c.reference for c in commandes],
    )
    return {"numero": e164, "demandes": demandes, "commandes": commandes}
