"""Cycle de vie d'un affilié : décisions de personnel habilité, auditées, sous verrou, avec historique conservé.

Aucune décision n'efface un lien historique ni une attribution : la suspension bloque les NOUVELLES attributions
(contrôle au moment de l'attribution) et conserve les droits acquis (attributions déjà enregistrées, sous réserve
juridique et décision du LOT 05). Aucun candidat réel n'est activé par le code.
"""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser

from .models import Affilie, HistoriqueAffilie, LienAffilie, StatutAffilie

PERM_VOIR = "affiliation.voir_affiliation"
PERM_GERER = "affiliation.gerer_affiliation"
PERM_ATTRIBUER = "affiliation.attribuer_affiliation"

# action → (états de départ admis, état d'arrivée, motif obligatoire)
TRANSITIONS = {
    "valider": ({StatutAffilie.EN_ATTENTE}, StatutAffilie.ACTIF, False),
    "refuser": ({StatutAffilie.CANDIDATURE, StatutAffilie.EN_ATTENTE}, StatutAffilie.REFUSE, True),
    "suspendre": ({StatutAffilie.ACTIF}, StatutAffilie.SUSPENDU, True),
    "reactiver": ({StatutAffilie.SUSPENDU}, StatutAffilie.ACTIF, True),
    "revoquer": ({StatutAffilie.ACTIF, StatutAffilie.SUSPENDU}, StatutAffilie.REVOQUE, True),
}


class DecisionRefusee(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def decider(affilie_id, *, acteur, action, motif=""):
    if not acteur.has_perm(PERM_GERER):
        raise DecisionRefusee("permission", _("Action non autorisée pour votre rôle."))
    if action not in TRANSITIONS:
        raise DecisionRefusee("action", _("Action inconnue."))
    departs, arrivee, motif_requis = TRANSITIONS[action]
    motif = " ".join((motif or "").split())[:200]
    if motif_requis and len(motif) < 10:
        raise DecisionRefusee("motif", _("Motif obligatoire (10 caractères minimum)."))
    with transaction.atomic():
        affilie = Affilie.objects.select_for_update().get(pk=affilie_id)
        if affilie.statut not in departs:
            raise DecisionRefusee("etat", _("Cette décision n'est pas possible dans l'état actuel."))
        # Conflit d'intérêts : on ne valide ni ne réactive son propre compte d'affilié.
        if action in ("valider", "reactiver") and acteur.email and acteur.email.strip().lower() == affilie.email:
            raise DecisionRefusee("separation", _("Conflit d'intérêts : une autre personne doit décider."))
        avant = affilie.statut
        affilie.statut, affilie.decidee_le, affilie.decidee_par, affilie.motif = arrivee, timezone.now(), acteur, motif
        champs = ["statut", "decidee_le", "decidee_par", "motif", "maj_le"]
        if arrivee in (StatutAffilie.SUSPENDU, StatutAffilie.REVOQUE):
            affilie.version_session += 1  # sessions révoquées immédiatement
            champs.append("version_session")
            from .comptes import invalider_defis

            invalider_defis(affilie.pk)  # LOT 05 (revue sécurité M-3) : liens et codes en attente aussi
        affilie.save(update_fields=champs)
        if arrivee == StatutAffilie.REVOQUE:  # liens désactivés (historique conservé, jamais supprimé)
            LienAffilie.objects.filter(affilie=affilie, revoque_le__isnull=True).update(
                actif=False, revoque_le=timezone.now(), revoque_par=acteur
            )
        HistoriqueAffilie.objects.create(affilie=affilie, de=avant, vers=arrivee, par=acteur, motif=motif)
        journaliser(
            AuditEvent.Action.AFFILIATION,
            acteur=acteur,
            cible=affilie,
            operation=action,
            de=avant,
            vers=arrivee,
            motif=motif,
        )
    return affilie
