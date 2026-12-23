"""Gestion de l'équipe (LOT 03) : invitation, rôles, suspension, réactivation, révocation.

Règles serveur (jamais déduites de l'interface) :
- refus par défaut : l'acteur doit avoir `accounts.gerer_equipe` et un accès WORKSHOP valide ;
- personne n'agit sur son propre compte (rôles, suspension, révocation) ;
- seuls les membres de la Direction attribuent, retirent ou touchent un rôle sensible (Direction, Administration),
  ou agissent sur un compte qui en porte un ;
- combinaisons de rôles interdites refusées (séparation des tâches) ; l'affilié n'entre jamais dans WORKSHOP ;
- au moins un membre actif de la Direction doit subsister ;
- chaque changement ferme les sessions du compte visé et laisse une trace avant/après, sans secret ;
- aucune suppression : un compte révoqué est désactivé, ses rôles retirés, son historique conservé.
"""

import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser
from operations.outbox import mettre_en_file

from . import mfa, passkeys
from .models import Invitation
from .personnes import memes_personnes
from .roles import AFFILIE, DIRECTION, NOMS, ROLES_SANS_WORKSHOP, ROLES_SENSIBLES, combinaison_refusee, roles_de

DUREE_INVITATION = timedelta(hours=72)
DUREE_RECUPERATION = timedelta(hours=24)
ROLES_ATTRIBUABLES = (*NOMS, *ROLES_SANS_WORKSHOP)


class EquipeRefusee(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def empreinte(jeton):
    return hashlib.sha256(jeton.encode()).hexdigest()


def _est_direction(user):
    return DIRECTION in roles_de(user)


def _tous_roles(user):
    return set(user.groups.filter(name__in=ROLES_ATTRIBUABLES).values_list("name", flat=True))


def _exiger_acteur(acteur):
    from .roles import a_acces_workshop

    if not (a_acces_workshop(acteur) and acteur.has_perm("accounts.gerer_equipe")):
        raise EquipeRefusee("permission", _("Action réservée aux personnes habilitées à gérer l'équipe."))


def _exiger_portee(acteur, cible=None, roles=()):
    """Rôles sensibles et comptes sensibles : Direction seulement. Jamais sur soi-même."""
    if cible is not None and cible.pk == acteur.pk:
        raise EquipeRefusee("soi", _("Vous ne pouvez pas modifier votre propre compte : demandez à un autre membre."))
    sensibles = set(roles) & set(ROLES_SENSIBLES)
    if cible is not None:
        sensibles |= _tous_roles(cible) & set(ROLES_SENSIBLES)
    if sensibles and not _est_direction(acteur):
        raise EquipeRefusee(
            "sensible", _("Seule la Direction peut agir sur les rôles %(r)s.") % {"r": ", ".join(sorted(sensibles))}
        )


def _valider_roles(roles):
    roles = [r for r in dict.fromkeys(roles) if r]
    inconnus = set(roles) - set(ROLES_ATTRIBUABLES)
    if inconnus:
        raise EquipeRefusee("role", _("Rôle inconnu."))
    interdite = combinaison_refusee(roles)
    if interdite:
        raise EquipeRefusee(
            "combinaison",
            _("Combinaison de rôles refusée (séparation des tâches) : %(c)s.") % {"c": " + ".join(sorted(interdite))},
        )
    return roles


def _directions_actives(exclure=None):
    qs = get_user_model().objects.filter(is_active=True, is_staff=True, groups__name=DIRECTION)
    if exclure is not None:
        qs = qs.exclude(pk=exclure.pk)
    return qs.distinct().count()


VERROU_EQUIPE = 0x4E455645  # verrou consultatif PostgreSQL propre aux changements d'équipe


def _verrouiller(cible_id):
    """Sérialise toutes les modifications d'équipe (verrou consultatif de transaction) puis verrouille la cible.

    Sans ce verrou, deux membres de la Direction se suspendant l'un l'autre en même temps compteraient chacun
    l'autre comme encore actif : la protection du dernier membre serait contournée (revue LOT 03, I-1)."""
    with connection.cursor() as curseur:
        curseur.execute("SELECT pg_advisory_xact_lock(%s)", [VERROU_EQUIPE])
    return get_user_model().objects.select_for_update().get(pk=cible_id, is_staff=True)


def _revoquer_invitations_de(auteur, acteur):
    """Une invitation ne survit pas à la suspension ou à la révocation de son auteur (revue LOT 03, I-3)."""
    return Invitation.objects.filter(cree_par=auteur, acceptee_le__isnull=True, revoquee_le__isnull=True).update(
        revoquee_le=timezone.now(), revoquee_par=acteur
    )


# --- Invitations ----------------------------------------------------------------------------------------


def inviter(*, acteur, email, roles):
    """Crée l'invitation et met le lien en file (capture locale hors production). Retourne (invitation, jeton).

    Le jeton n'est jamais conservé en clair ; il n'est renvoyé que pour la mise en file."""
    _exiger_acteur(acteur)
    email = get_user_model().objects.normalize_email((email or "").strip()).lower()
    if "@" not in email:
        raise EquipeRefusee("email", _("Adresse e-mail professionnelle invalide."))
    roles = _valider_roles(roles)
    if not roles:
        raise EquipeRefusee("role", _("Choisissez au moins un rôle."))
    _exiger_portee(acteur, roles=roles)
    if get_user_model().objects.filter(email__iexact=email).exists():
        raise EquipeRefusee(
            "existe", _("Un compte existe déjà pour cette adresse : modifiez ses rôles depuis sa fiche.")
        )
    jeton = secrets.token_urlsafe(32)
    with transaction.atomic():
        Invitation.objects.filter(email__iexact=email, acceptee_le__isnull=True, revoquee_le__isnull=True).update(
            revoquee_le=timezone.now(), revoquee_par=acteur
        )
        invitation = Invitation.objects.create(
            email=email,
            roles=roles,
            empreinte=empreinte(jeton),
            cree_par=acteur,
            expire_le=timezone.now() + DUREE_INVITATION,
        )
        # Clé « code » : effacée du message dès l'envoi abouti ou abandonné (operations.outbox.traiter_file).
        mettre_en_file("invitation_equipe", f"invitation:{invitation.pk}", email, invitation=invitation.pk, code=jeton)
        journaliser(AuditEvent.Action.EQUIPE, acteur=acteur, cible=invitation, operation="invitation", roles=roles)
    return invitation, jeton


def revoquer_invitation(*, acteur, invitation_id):
    _exiger_acteur(acteur)
    with transaction.atomic():
        invitation = Invitation.objects.select_for_update().get(pk=invitation_id)
        _exiger_portee(acteur, roles=invitation.roles)
        if not invitation.utilisable:
            raise EquipeRefusee("etat", _("Invitation déjà acceptée, révoquée ou expirée."))
        invitation.revoquee_le, invitation.revoquee_par = timezone.now(), acteur
        invitation.save(update_fields=["revoquee_le", "revoquee_par"])
        journaliser(AuditEvent.Action.EQUIPE, acteur=acteur, cible=invitation, operation="invitation_revoquee")
    return invitation


def invitation_par_jeton(jeton):
    if not jeton or len(jeton) > 100:
        return None
    invitation = Invitation.objects.filter(empreinte=empreinte(jeton)).first()
    return invitation if invitation and invitation.utilisable else None


def accepter_invitation(*, jeton, prenom, nom, mot_de_passe):
    """Crée le compte nominatif, attribue les rôles proposés, ouvre la fenêtre d'enrôlement MFA."""
    User = get_user_model()
    with transaction.atomic():
        invitation = Invitation.objects.select_for_update().filter(empreinte=empreinte(jeton or "")).first()
        if invitation is None or not invitation.utilisable:
            raise EquipeRefusee("jeton", _("Lien d'invitation invalide ou expiré : demandez une nouvelle invitation."))
        if User.objects.filter(email__iexact=invitation.email).exists():
            raise EquipeRefusee("existe", _("Un compte existe déjà pour cette adresse."))
        prenom, nom = " ".join((prenom or "").split())[:150], " ".join((nom or "").split())[:150]
        if not prenom:
            raise EquipeRefusee("prenom", _("Indiquez votre prénom."))
        candidat = User(email=invitation.email, first_name=prenom, last_name=nom)
        try:
            password_validation.validate_password(mot_de_passe, candidat)
        except ValidationError as exc:
            raise EquipeRefusee("mot_de_passe", " ".join(exc.messages)) from exc
        roles = _valider_roles(invitation.roles)  # revérifié à l'acceptation (règles éventuellement durcies)
        auteur = invitation.cree_par
        if auteur is None or not auteur.is_active or not auteur.has_perm("accounts.gerer_equipe"):
            raise EquipeRefusee("jeton", _("Lien d'invitation invalide ou expiré : demandez une nouvelle invitation."))
        try:
            _exiger_portee(auteur, roles=roles)  # l'auteur doit toujours pouvoir attribuer ces rôles
        except EquipeRefusee as refus:
            raise EquipeRefusee("jeton", _("Lien d'invitation invalide : demandez une nouvelle invitation.")) from refus
        # LOT 05 (R-51, revues M-2 et M-3) : deux acceptations simultanées → refus propre, jamais d'erreur 500 ;
        # le groupe historique « Affilié » (sans aucun accès WORKSHOP) ne rend pas le compte « staff ».
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    invitation.email,
                    mot_de_passe,
                    first_name=prenom,
                    last_name=nom,
                    is_staff=not set(roles) <= {AFFILIE},
                )
        except IntegrityError:
            raise EquipeRefusee("existe", _("Un compte existe déjà pour cette adresse.")) from None
        user.groups.set(Group.objects.filter(name__in=roles))
        mfa.ouvrir_fenetre_enrolement(user)
        invitation.acceptee_le, invitation.compte = timezone.now(), user
        invitation.save(update_fields=["acceptee_le", "compte"])
        journaliser(AuditEvent.Action.COMPTE_CREE, acteur=None, acteur_libelle="invitation", cible=user, roles=roles)
        journaliser(
            AuditEvent.Action.EQUIPE, acteur=user, cible=invitation, operation="invitation_acceptee", roles=roles
        )
    return user


# --- Rôles et cycle de vie des comptes ---------------------------------------------------------------------


def modifier_roles(*, acteur, cible_id, roles):
    _exiger_acteur(acteur)
    roles = _valider_roles(roles)
    with transaction.atomic():
        cible = _verrouiller(cible_id)
        avant = sorted(_tous_roles(cible))
        _exiger_portee(acteur, cible=cible, roles=set(roles) ^ set(avant))
        if set(avant) - set(roles):
            _revoquer_invitations_de(cible, acteur)  # rôles retirés : ses invitations en cours ne valent plus
        if DIRECTION in avant and DIRECTION not in roles and cible.is_active and _directions_actives(cible) == 0:
            raise EquipeRefusee("derniere_direction", _("Au moins un membre actif de la Direction doit subsister."))
        if sorted(roles) == avant:
            return cible
        autres = cible.groups.exclude(name__in=ROLES_ATTRIBUABLES)
        cible.groups.set([*autres, *Group.objects.filter(name__in=roles)])
        mfa.supprimer_sessions(cible)
        journaliser(AuditEvent.Action.ROLES_MODIFIES, acteur=acteur, cible=cible, avant=avant, apres=sorted(roles))
    return cible


def _motif(motif):
    motif = " ".join((motif or "").split())[:200]
    if len(motif) < 5:
        raise EquipeRefusee("motif", _("Indiquez le motif (5 caractères minimum)."))
    return motif


def suspendre(*, acteur, cible_id, motif):
    """Compte désactivé, sessions fermées, rôles conservés pour une réactivation éventuelle."""
    _exiger_acteur(acteur)
    motif = _motif(motif)
    with transaction.atomic():
        cible = _verrouiller(cible_id)
        _exiger_portee(acteur, cible=cible)
        if not cible.is_active:
            raise EquipeRefusee("etat", _("Ce compte est déjà inactif."))
        if DIRECTION in _tous_roles(cible) and _directions_actives(cible) == 0:
            raise EquipeRefusee("derniere_direction", _("Au moins un membre actif de la Direction doit subsister."))
        cible.is_active = False
        cible.save(update_fields=["is_active"])
        _revoquer_invitations_de(cible, acteur)
        mfa.supprimer_sessions(cible)
        journaliser(
            AuditEvent.Action.EQUIPE,
            acteur=acteur,
            cible=cible,
            operation="suspension",
            motif=motif,
            avant={"actif": True},
            apres={"actif": False},
        )
    return cible


def reactiver(*, acteur, cible_id, motif):
    _exiger_acteur(acteur)
    motif = _motif(motif)
    with transaction.atomic():
        cible = _verrouiller(cible_id)
        _exiger_portee(acteur, cible=cible)
        if cible.is_active:
            raise EquipeRefusee("etat", _("Ce compte est déjà actif."))
        if not _tous_roles(cible):
            raise EquipeRefusee("revoque", _("Compte révoqué : envoyez une nouvelle invitation ou attribuez un rôle."))
        cible.is_active = True
        cible.save(update_fields=["is_active"])
        journaliser(
            AuditEvent.Action.EQUIPE,
            acteur=acteur,
            cible=cible,
            operation="reactivation",
            motif=motif,
            avant={"actif": False},
            apres={"actif": True},
        )
    return cible


def _operations_recuperation(cible):
    return AuditEvent.objects.filter(cible_type=cible._meta.label, cible_id=str(cible.pk)).order_by("-pk")


def demande_recuperation(cible):
    """Demande de récupération encore valable, lue dans le journal d'audit (ajout seul), ou None.

    Caduque après 24 h, après toute réinitialisation, ou si le titulaire s'est reconnecté : la perte est démentie."""
    demande = (
        _operations_recuperation(cible)
        .filter(
            action=AuditEvent.Action.EQUIPE,
            details__operation="recuperation_demandee",
            cree_le__gt=timezone.now() - DUREE_RECUPERATION,
        )
        .select_related("acteur")
        .first()
    )
    if demande is None or demande.acteur is None:
        return None
    if _operations_recuperation(cible).filter(action=AuditEvent.Action.MFA_REINITIALISE, pk__gt=demande.pk).exists():
        return None
    if AuditEvent.objects.filter(acteur=cible, action=AuditEvent.Action.CONNEXION, pk__gt=demande.pk).exists():
        return None
    return demande


def recuperer_acces(*, acteur, cible_id, motif):
    """Réinitialise le second facteur d'un membre. Vrai si c'est fait ; faux si une autre personne doit confirmer.

    E02-B : pour un compte Direction, Finance ou ayant déjà eu une passkey, deux PERSONNES habilitées distinctes
    du titulaire sont nécessaires ; la première demande ne change rien au compte."""
    _exiger_acteur(acteur)
    motif = _motif(motif)
    with transaction.atomic():
        cible = _verrouiller(cible_id)
        _exiger_portee(acteur, cible=cible)
        if not passkeys.recuperation_a_deux(cible):
            mfa.reinitialiser_mfa(cible, acteur=acteur, motif=motif)
            return True
        if memes_personnes(acteur.pk, cible.pk):
            raise EquipeRefusee("soi", _("Une autre personne doit rétablir votre accès."))
        demande = demande_recuperation(cible)
        if demande is not None:
            try:
                _exiger_acteur(demande.acteur)  # le premier demandeur doit être encore habilité
                _exiger_portee(demande.acteur, cible=cible)
            except EquipeRefusee:
                demande = None
        if demande is None:
            journaliser(
                AuditEvent.Action.EQUIPE,
                acteur=acteur,
                cible=cible,
                operation="recuperation_demandee",
                motif=motif,
            )
            return False
        if memes_personnes(acteur.pk, demande.acteur_id):
            raise EquipeRefusee("deux_personnes", _("Demande déjà enregistrée : une AUTRE personne doit confirmer."))
        journaliser(
            AuditEvent.Action.EQUIPE,
            acteur=acteur,
            cible=cible,
            operation="recuperation_confirmee",
            demande=demande.pk,
            motif=motif,
        )
        mfa.reinitialiser_mfa(cible, acteur=acteur, motif=motif)
    return True


def revoquer(*, acteur, cible_id, motif):
    """Départ : compte désactivé, rôles retirés, sessions fermées, MFA réinitialisé. Rien n'est supprimé."""
    _exiger_acteur(acteur)
    motif = _motif(motif)
    with transaction.atomic():
        cible = _verrouiller(cible_id)
        _exiger_portee(acteur, cible=cible)
        avant = sorted(_tous_roles(cible))
        if DIRECTION in avant and cible.is_active and _directions_actives(cible) == 0:
            raise EquipeRefusee("derniere_direction", _("Au moins un membre actif de la Direction doit subsister."))
        cible.is_active = False
        cible.save(update_fields=["is_active"])
        cible.groups.remove(*Group.objects.filter(name__in=ROLES_ATTRIBUABLES))
        _revoquer_invitations_de(cible, acteur)
        # Ferme aussi les sessions ; aucune fenêtre d'enrôlement : un retour passe par la récupération d'accès.
        mfa.reinitialiser_mfa(cible, acteur=acteur, motif=motif, ouvrir=False)
        journaliser(
            AuditEvent.Action.EQUIPE,
            acteur=acteur,
            cible=cible,
            operation="revocation",
            motif=motif,
            avant={"actif": True, "roles": avant},
            apres={"actif": False, "roles": []},
        )
    return cible


def statut_membre(user):
    if user.is_active:
        return "actif"
    return "suspendu" if _tous_roles(user) else "revoque"


__all__ = [
    "AFFILIE",
    "EquipeRefusee",
    "accepter_invitation",
    "inviter",
    "invitation_par_jeton",
    "modifier_roles",
    "reactiver",
    "revoquer",
    "revoquer_invitation",
    "statut_membre",
    "suspendre",
]
