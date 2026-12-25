"""Second facteur des affiliés (E02 V02 §4) : TOTP, codes de secours, remplacement et réinitialisation.

Obligatoire pour les affiliés ACTIFS (NEVARYS_AFFILIE_MFA_OBLIGATOIRE, vrai par défaut ; la production refuse de
démarrer sans). Les vérifications sont sérialisées par un verrou sur la ligne de l'appareil : un code n'est accepté
qu'une fois, même présenté en parallèle. Les essais sont bornés par le compteur persistant de `comptes`."""

import base64
import hmac
import secrets
import time
from datetime import timedelta
from urllib.parse import quote

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from django_otp.oath import TOTP

from accounts import personnes
from operations.models import AuditEvent, journaliser

from . import canaux, comptes
from .attribution import _courriel_canonique
from .models import Affilie, CodeSecoursAffilie, SecondFacteurAffilie, StatutAffilie
from .recuperation import _empreinte

PERIODE = 30
VALIDITE_CODE_COURRIEL_S = 600
NOMBRE_CODES = 10
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sans caractères ambigus


class SecondFacteurRefuse(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def requis(affilie):
    return bool(settings.NEVARYS_AFFILIE_MFA_OBLIGATOIRE) and affilie.statut == StatutAffilie.ACTIF


def facteur(affilie_id):
    return SecondFacteurAffilie.objects.filter(affilie_id=affilie_id, confirme_le__isnull=False).first()


# --- Enrôlement renforcé (PRÉPARÉ, inactif par défaut : E02 partie 03 V02, arbitrage C1) -------------------
# Avant la PREMIÈRE association, un code envoyé à l'adresse vérifiée s'ajoute au mot de passe. Il passe par
# l'adaptateur de messages existant : sans canal, rien n'est envoyé et le parcours reste fermé. L'état vit dans la
# session côté serveur (empreinte seulement, 10 minutes, essais bornés) : aucune migration.


def adresse_verifiee(request, affilie):
    """Vrai si l'enrôlement renforcé n'est pas exigé, ou si le code reçu a été saisi dans cette session."""
    if not settings.NEVARYS_AFFILIE_ENROLEMENT_RENFORCE or facteur(affilie.pk):
        return True
    etat = _etat_verification(request, affilie)
    return bool(etat and etat.get("valide"))


def _etat_verification(request, affilie):
    etat = request.session.get(comptes.CLE_ENROLEMENT) or {}
    lie = etat.get("affilie") == affilie.pk and etat.get("version") == affilie.version_session
    return etat if lie and etat.get("expire", 0) >= timezone.now().timestamp() else None


def _noter_verification(request, affilie, **valeurs):
    request.session[comptes.CLE_ENROLEMENT] = {
        "affilie": affilie.pk,
        "version": affilie.version_session,
        "expire": timezone.now().timestamp() + VALIDITE_CODE_COURRIEL_S,
        **valeurs,
    }


def _empreinte_code(affilie, code):
    return _empreinte(f"enrolement:{affilie.pk}:{code}")


def _borner(portee, affilie):
    maximum, fenetre = settings.NEVARYS_AFFILIE_ECHECS_MAX, timedelta(minutes=settings.NEVARYS_AFFILIE_FENETRE_MIN)
    if not comptes.reserver(portee, str(affilie.pk), maximum, fenetre):
        raise SecondFacteurRefuse("bride", _("Trop de codes erronés. Réessayez dans quelques minutes."))


def envoyer_code_enrolement(request, affilie):
    _borner("enrolement-envoi", affilie)
    code = f"{secrets.randbelow(10**6):06d}"
    corps = f"Votre code pour associer une application d'authentification : {code} (valable 10 minutes)."
    if not canaux.envoyer("email", affilie.email, "Code d'activation", corps):
        raise SecondFacteurRefuse("canal", _("Aucun canal de vérification n'est disponible : contactez l'équipe."))
    _noter_verification(request, affilie, empreinte=_empreinte_code(affilie, code))


def verifier_code_enrolement(request, affilie, code):
    _borner("enrolement-code", affilie)
    etat = _etat_verification(request, affilie)
    attendu = (etat or {}).get("empreinte", "")
    if not (attendu and hmac.compare_digest(attendu, _empreinte_code(affilie, code.strip()))):
        raise SecondFacteurRefuse("code", _("Code invalide ou expiré : demandez-en un nouveau."))
    _noter_verification(request, affilie, valide=True)


def secret_lisible(cle):
    secret = base64.b32encode(bytes.fromhex(cle)).decode("ascii").rstrip("=")
    return " ".join(secret[i : i + 4] for i in range(0, len(secret), 4))


def adresse_otpauth(affilie, cle):
    """Libellé : le code public, jamais l'adresse e-mail."""
    secret = secret_lisible(cle).replace(" ", "")
    emetteur = quote("NÉVARYS Affiliés")
    return f"otpauth://totp/{emetteur}:{affilie.code_public}?secret={secret}&issuer={emetteur}"


def _pas_accepte(cle, code, dernier_pas):
    """Période à laquelle correspond le code (tolérance ±1), ou None. Jamais une période déjà consommée."""
    if not (cle and code.isascii() and code.isdigit() and len(code) == 6):
        return None
    totp = TOTP(bytes.fromhex(cle), step=PERIODE, digits=6)
    totp.time = time.time()
    return totp.t() if totp.verify(int(code), tolerance=1, min_t=dernier_pas + 1) else None


def _admettre(affilie_id):
    maximum, fenetre = settings.NEVARYS_AFFILIE_ECHECS_MAX, timedelta(minutes=settings.NEVARYS_AFFILIE_FENETRE_MIN)
    if not comptes.reserver("second-facteur", str(affilie_id), maximum, fenetre):
        raise SecondFacteurRefuse("bride", _("Trop de codes erronés. Réessayez dans quelques minutes."))


def preparer(affilie_id):
    """Clé proposée à l'enrôlement ou au remplacement ; l'application en service reste valable jusqu'à confirmation."""
    with transaction.atomic():
        Affilie.objects.select_for_update(no_key=True).get(pk=affilie_id)
        appareil, _cree = SecondFacteurAffilie.objects.get_or_create(affilie_id=affilie_id)
        if not appareil.cle_en_attente:
            appareil.cle_en_attente = secrets.token_hex(20)
            appareil.save(update_fields=["cle_en_attente"])
    return appareil


def _nouveaux_codes(affilie_id):
    CodeSecoursAffilie.objects.filter(affilie_id=affilie_id).delete()
    codes = ["".join(secrets.choice(ALPHABET) for _i in range(12)) for _j in range(NOMBRE_CODES)]
    CodeSecoursAffilie.objects.bulk_create(
        CodeSecoursAffilie(affilie_id=affilie_id, empreinte=_empreinte(f"secours:{affilie_id}:{c}")) for c in codes
    )
    return codes


def confirmer(affilie_id, code):
    """Active la clé en attente. Ferme toutes les sessions (l'appelant rouvre la sienne). Retourne les codes."""
    _admettre(affilie_id)
    with transaction.atomic():
        affilie = Affilie.objects.select_for_update().get(pk=affilie_id)
        appareil = SecondFacteurAffilie.objects.select_for_update().filter(affilie=affilie).first()
        pas = _pas_accepte(appareil.cle_en_attente, code.strip(), 0) if appareil else None
        if pas is None:
            codes = None
        else:
            remplacement = appareil.confirme_le is not None
            appareil.cle, appareil.cle_en_attente = appareil.cle_en_attente, ""
            appareil.confirme_le, appareil.dernier_pas = timezone.now(), pas
            appareil.save(update_fields=["cle", "cle_en_attente", "confirme_le", "dernier_pas"])
            codes = _nouveaux_codes(affilie.pk)
            affilie.version_session += 1
            affilie.save(update_fields=["version_session", "maj_le"])
            comptes.invalider_defis(affilie.pk)
            journaliser(
                AuditEvent.Action.AFFILIATION,
                acteur_libelle="affilié",
                cible=affilie,
                operation="second_facteur_remplace" if remplacement else "second_facteur_active",
            )
    if codes is None:
        raise SecondFacteurRefuse("code", _("Code invalide : vérifiez l'heure de votre téléphone."))
    comptes.reinitialiser_limite("second-facteur", str(affilie_id))
    canaux.envoyer(
        "email",
        affilie.email,
        "Double authentification",
        "Une application d'authentification vient d'être associée à votre compte. Si ce n'est pas vous, "
        "écrivez immédiatement à l'équipe.",
    )
    return codes


def verifier(affilie_id, saisie):
    """Retourne « totp », « secours » ou None. Lève SecondFacteurRefuse si les essais sont épuisés."""
    saisie = (saisie or "").strip().replace(" ", "").replace("-", "")
    _admettre(affilie_id)
    genre = None
    with transaction.atomic():
        appareil = (
            SecondFacteurAffilie.objects.select_for_update()
            .filter(affilie_id=affilie_id, confirme_le__isnull=False)
            .first()
        )
        if appareil is None:
            pass
        elif (pas := _pas_accepte(appareil.cle, saisie, appareil.dernier_pas)) is not None:
            appareil.dernier_pas = pas
            appareil.save(update_fields=["dernier_pas"])
            genre = "totp"
        elif CodeSecoursAffilie.objects.filter(
            affilie_id=affilie_id,
            empreinte=_empreinte(f"secours:{affilie_id}:{saisie.upper()}"),
            utilise_le__isnull=True,
        ).update(utilise_le=timezone.now()):
            genre = "secours"
            journaliser(
                AuditEvent.Action.AFFILIATION,
                acteur_libelle="affilié",
                cible=appareil.affilie,
                operation="second_facteur_code_secours",
            )
    if genre:
        comptes.reinitialiser_limite("second-facteur", str(affilie_id))
    if genre == "secours":
        canaux.envoyer(
            "email",
            appareil.affilie.email,
            "Code de secours utilisé",
            "Un code de secours vient d'ouvrir votre compte. Si ce n'est pas vous, écrivez à l'équipe.",
        )
    return genre


# --- Réinitialisation par l'équipe : deux personnes (E02 partie 03 V02, R-123) ---------------------------------
# La demande et sa décision sont des événements d'audit (en ajout seul) ; le verrou sur l'affilié les sérialise,
# le dernier événement donne l'état : aucune ligne modifiable, donc aucune demande réécrite ni rejouée.

DEMANDE, ANNULEE, REFUSEE, FAITE = (
    "second_facteur_reinit_demandee",
    "second_facteur_reinit_annulee",
    "second_facteur_reinit_refusee",
    "second_facteur_reinitialise",
)


def _perm_gerer():
    from .cycle import PERM_GERER

    return PERM_GERER


def _exiger_gestion(acteur):
    """Rôle habilité et, en mode strict (imposé en production), compte rattaché à une personne (R-63)."""
    if not acteur.has_perm(_perm_gerer()):
        raise SecondFacteurRefuse("permission", _("Action non autorisée pour votre rôle."))
    try:
        personnes.exiger_identite(acteur)
    except personnes.IdentiteRefusee as e:
        raise SecondFacteurRefuse(e.code, e.message) from None


def _meme_adresse(premiere, seconde):
    return bool(premiere and seconde) and _courriel_canonique(premiere) == _courriel_canonique(seconde)


def _exiger_distance(acteur, affilie):
    if _meme_adresse(acteur.email, affilie.email):
        raise SecondFacteurRefuse("separation", _("Conflit d'intérêts : une autre personne doit décider."))


def _marque_appareil(affilie):
    appareil = facteur(affilie.pk)
    return f"{appareil.pk}:{appareil.confirme_le.isoformat()}" if appareil else ""


def demande_en_attente(affilie):
    """La demande encore valable : dernier événement, non expirée, portant sur l'application toujours en service."""
    dernier = (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.AFFILIATION,
            cible_type=affilie._meta.label,
            cible_id=str(affilie.pk),
            details__operation__in=(DEMANDE, ANNULEE, REFUSEE, FAITE),
        )
        .order_by("-pk")
        .first()
    )
    if dernier is None or dernier.details["operation"] != DEMANDE:
        return None
    if dernier.cree_le < timezone.now() - timedelta(hours=settings.NEVARYS_REINIT_2F_DELAI_H):
        return None
    return dernier if dernier.details.get("appareil") == _marque_appareil(affilie) else None


def demander_reinitialisation(affilie_id, *, acteur, motif):
    """Perte du téléphone et des codes : une première personne demande, après avoir vérifié l'identité hors ligne."""
    _exiger_gestion(acteur)
    motif = " ".join((motif or "").split())[:200]
    if len(motif) < 10:
        raise SecondFacteurRefuse("motif", _("Motif obligatoire (10 caractères minimum)."))
    with transaction.atomic():
        affilie = Affilie.objects.select_for_update().get(pk=affilie_id)
        _exiger_distance(acteur, affilie)
        if not facteur(affilie.pk):
            raise SecondFacteurRefuse("absent", _("Aucune application d'authentification à retirer."))
        if demande_en_attente(affilie):
            raise SecondFacteurRefuse("deja_demandee", _("Une demande attend déjà la décision d'une autre personne."))
        return journaliser(
            AuditEvent.Action.AFFILIATION,
            acteur=acteur,
            cible=affilie,
            operation=DEMANDE,
            motif=motif,
            appareil=_marque_appareil(affilie),
        )


def decider_reinitialisation(affilie_id, demande_id, *, acteur, accepter):
    """Approuver exige une AUTRE personne ; l'auteur peut seulement annuler sa demande."""
    _exiger_gestion(acteur)
    with transaction.atomic():
        affilie = Affilie.objects.select_for_update().get(pk=affilie_id)
        demande = demande_en_attente(affilie)
        if demande is None or str(demande.pk) != str(demande_id):
            raise SecondFacteurRefuse("perimee", _("Demande introuvable, expirée ou déjà traitée."))
        demandeur = demande.acteur
        if not accepter:
            operation = ANNULEE if demandeur and demandeur.pk == acteur.pk else REFUSEE
            journaliser(
                AuditEvent.Action.AFFILIATION, acteur=acteur, cible=affilie, operation=operation, demande=demande.pk
            )
            return
        _exiger_distance(acteur, affilie)
        if demandeur is None or not demandeur.is_active or not demandeur.has_perm(_perm_gerer()):
            raise SecondFacteurRefuse("demandeur_retire", _("L'auteur de la demande n'est plus habilité : refusez-la."))
        if personnes.memes_personnes(demandeur.pk, acteur.pk) or _meme_adresse(demandeur.email, acteur.email):
            raise SecondFacteurRefuse("separation", _("La demande doit être approuvée par une autre personne."))
        SecondFacteurAffilie.objects.filter(affilie=affilie).delete()
        CodeSecoursAffilie.objects.filter(affilie=affilie).delete()
        affilie.version_session += 1
        affilie.save(update_fields=["version_session", "maj_le"])
        comptes.invalider_defis(affilie.pk)
        journaliser(
            AuditEvent.Action.AFFILIATION,
            acteur=acteur,
            cible=affilie,
            operation=FAITE,
            motif=demande.details["motif"],
            demande=demande.pk,
            demandeur=demandeur.pk,
        )
    canaux.envoyer(
        "email",
        affilie.email,
        "Double authentification réinitialisée",
        "L'équipe a retiré votre application d'authentification. Vous devrez en associer une à la prochaine connexion.",
    )
