"""LOT 07 (R-63) : identité de PERSONNE de l'équipe, distincte du compte WORKSHOP.

Les contrôles « quatre yeux » compteraient sinon des comptes : une personne pourrait valider avec deux comptes.
Ici, chaque compte rattaché (lien APPROUVÉ par un autre compte d'une autre personne) a une clé de personne ; deux
comptes rattachés à la même personne ne comptent que pour UNE personne. Un compte non rattaché reste sa propre
personne (hypothèse de simulation) ; avec `NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE` (imposé en production), un compte
non rattaché ne décide pas : arrêt sûr, aucune dérogation implicite. Ce module NE PROUVE PAS l'identité réelle :
procédure humaine au LOT 08."""

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser

from .models import LienComptePersonne, PersonneEquipe, StatutLien

PERM = "accounts.gerer_equipe"


class IdentiteRefusee(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def _exiger(acteur):
    if acteur is None or not acteur.has_perm(PERM):
        raise IdentiteRefusee("permission", _("Action non autorisée pour votre rôle."))


def cle_personne(user_id):
    """Clé de la personne d'un compte : ('p', id) si rattaché (lien approuvé), sinon ('c', id du compte)."""
    personne = (
        LienComptePersonne.objects.filter(compte_id=user_id, statut=StatutLien.APPROUVE)
        .values_list("personne_id", flat=True)
        .first()
    )
    return ("p", personne) if personne else ("c", user_id)


def comptes_de_la_personne(user_id):
    """Identifiants de TOUS les comptes de la même personne (au moins le compte lui-même)."""
    cle = cle_personne(user_id)
    if cle[0] != "p":
        return [user_id]
    return list(
        LienComptePersonne.objects.filter(personne_id=cle[1], statut=StatutLien.APPROUVE).values_list(
            "compte_id", flat=True
        )
    )


def memes_personnes(id_a, id_b):
    """Vrai si deux comptes (identifiants) relèvent de la même personne ; faux si l'un des deux est absent."""
    if id_a is None or id_b is None:
        return False
    return id_a == id_b or cle_personne(id_a) == cle_personne(id_b)


def exiger_identite(acteur):
    """Mode strict : un compte non rattaché à une personne ne prend aucune décision financière."""
    if getattr(settings, "NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE", False) and cle_personne(acteur.pk)[0] != "p":
        raise IdentiteRefusee(
            "identite", _("Compte non rattaché à une personne : aucune décision financière possible.")
        )


def creer_personne(libelle, *, acteur):
    _exiger(acteur)
    libelle = " ".join((libelle or "").split())[:120]
    if len(libelle) < 3:
        raise IdentiteRefusee("libelle", _("Libellé interne obligatoire (3 caractères minimum)."))
    return PersonneEquipe.objects.create(libelle=libelle, cree_par=acteur)


def proposer_lien(compte, personne, *, acteur, motif):
    _exiger(acteur)
    motif = " ".join((motif or "").split())[:200]
    if len(motif) < 10:
        raise IdentiteRefusee("motif", _("Motif obligatoire (10 caractères minimum)."))
    try:
        with transaction.atomic():
            lien = LienComptePersonne.objects.create(compte=compte, personne=personne, motif=motif, propose_par=acteur)
    except IntegrityError:
        raise IdentiteRefusee("actif", _("Ce compte a déjà un lien proposé ou approuvé.")) from None
    journaliser(AuditEvent.Action.ROLES_MODIFIES, acteur=acteur, cible=lien, operation="lien_personne_propose")
    return lien


def decider_lien(lien_id, *, acteur, approuver, motif=""):
    _exiger(acteur)
    with transaction.atomic():
        lien = LienComptePersonne.objects.select_for_update().select_related("personne").get(pk=lien_id)
        if lien.statut != StatutLien.PROPOSE:
            raise IdentiteRefusee("etat", _("Demande déjà décidée."))
        if acteur.pk in (lien.propose_par_id, lien.compte_id):
            raise IdentiteRefusee("separation", _("Quatre yeux : ni le demandeur ni le compte concerné ne décident."))
        cle = cle_personne(acteur.pk)
        # le décideur ne doit être ni la personne cible, ni la même personne que le demandeur
        if cle == ("p", lien.personne_id) or memes_personnes(acteur.pk, lien.propose_par_id):
            raise IdentiteRefusee("separation", _("Quatre yeux : une autre personne doit décider."))
        if approuver and not (LienComptePersonne.objects.filter(compte=acteur, statut=StatutLien.APPROUVE).exists()):
            if getattr(settings, "NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE", False):
                raise IdentiteRefusee("identite", _("Le décideur doit lui-même être rattaché à une personne."))
        lien.statut = StatutLien.APPROUVE if approuver else StatutLien.REFUSE
        lien.decide_par, lien.decide_le = acteur, timezone.now()
        lien.save(update_fields=["statut", "decide_par", "decide_le"])
        journaliser(
            AuditEvent.Action.ROLES_MODIFIES,
            acteur=acteur,
            cible=lien,
            operation="lien_personne_approuve" if approuver else "lien_personne_refuse",
            motif=" ".join((motif or "").split())[:200],
        )
    return lien


def revoquer_lien(lien_id, *, acteur, motif):
    """Révocation : sens SÛR (le compte perd son rattachement), une seule personne habilitée suffit, motif et audit."""
    _exiger(acteur)
    motif = " ".join((motif or "").split())[:200]
    if len(motif) < 10:
        raise IdentiteRefusee("motif", _("Motif obligatoire (10 caractères minimum)."))
    with transaction.atomic():
        lien = LienComptePersonne.objects.select_for_update().get(pk=lien_id)
        if lien.statut != StatutLien.APPROUVE:
            raise IdentiteRefusee("etat", _("Seul un lien approuvé se révoque."))
        lien.statut, lien.decide_par, lien.decide_le = StatutLien.REVOQUE, acteur, timezone.now()
        lien.save(update_fields=["statut", "decide_par", "decide_le"])
        journaliser(
            AuditEvent.Action.ROLES_MODIFIES, acteur=acteur, cible=lien, operation="lien_personne_revoque", motif=motif
        )
    return lien


def amorcer_lien(compte, personne, *, motif):
    """AMORÇAGE (premiers liens, avant tout décideur rattaché) : réservé à l'opérateur via la commande
    `equipe_identites`, jamais exposé dans l'application. Le lien est approuvé d'emblée, audité, motivé ; la
    vérification de l'identité réelle (pièce, entretien) est une procédure humaine préalable (LOT 08)."""
    motif = " ".join((motif or "").split())[:200]
    if len(motif) < 10:
        raise IdentiteRefusee("motif", _("Motif obligatoire (10 caractères minimum)."))
    with transaction.atomic():
        if LienComptePersonne.objects.filter(
            compte=compte, statut__in=[StatutLien.PROPOSE, StatutLien.APPROUVE]
        ).exists():
            raise IdentiteRefusee("actif", _("Ce compte a déjà un lien proposé ou approuvé."))
        lien = LienComptePersonne.objects.create(
            compte=compte,
            personne=personne,
            motif=motif,
            propose_par=compte,
            decide_le=timezone.now(),
            statut=StatutLien.APPROUVE,
            amorce=True,
        )
        journaliser(
            AuditEvent.Action.ROLES_MODIFIES,
            cible=lien,
            acteur_libelle="operateur",
            operation="lien_personne_amorce",
            motif=motif,
        )
    return lien
