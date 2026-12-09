"""LOT 05 (R-53 / B-20) : récupération de compte et preuve de possession de l'e-mail et du téléphone.

Jetons aléatoires (256 bits) ou codes à 8 chiffres ; seule une empreinte HMAC est stockée ; usage unique ;
expiration (lien : 60 min, code : 10 min) ; 5 essais au plus par code ; limites atomiques par compte et par réseau ;
réponses uniformes (aucune énumération) ; révocation de toutes les sessions après réinitialisation ; notification
de la modification ; journal sans e-mail, téléphone, jeton ni code. Canaux SIMULÉS (affiliation.canaux) : aucune
vérification réelle n'est revendiquée et aucun contournement n'existe en production (canal « aucun »).
"""

import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser

from . import canaux
from .comptes import reserver, valider_mot_de_passe
from .models import Affilie, DefiAffilie, StatutAffilie, UsageDefi, normaliser_email

DUREE_LIEN = timedelta(minutes=60)
DUREE_CODE = timedelta(minutes=10)
ESSAIS_MAX = 5
ENVOIS_PAR_HEURE = 3


class DefiRefuse(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def _empreinte(secret):
    cle = hashlib.sha256(f"affilie-defi:{settings.SECRET_KEY}".encode()).digest()
    return hmac.new(cle, secret.encode(), hashlib.sha256).hexdigest()


def _nouveau_defi(affilie, usage, secret, duree):
    maintenant = timezone.now()
    Affilie.objects.select_for_update().filter(pk=affilie.pk).first()  # revue n° 13 : affilié d'abord (ordre unique)
    DefiAffilie.objects.filter(affilie=affilie, usage=usage, utilise_le__isnull=True, invalide_le__isnull=True).update(
        invalide_le=maintenant
    )
    return DefiAffilie.objects.create(
        affilie=affilie, usage=usage, empreinte=_empreinte(secret), expire_le=maintenant + duree
    )


def _consommer_lien(jeton, usage):
    """Retourne l'affilié du défi valide et le marque utilisé (verrou de ligne) ; sinon DefiRefuse uniforme."""
    if not jeton or len(jeton) > 100:
        raise DefiRefuse("invalide", _("Lien invalide ou expiré. Demandez-en un nouveau."))
    trouve = DefiAffilie.objects.filter(empreinte=_empreinte(jeton), usage=usage).values("pk", "affilie_id").first()
    if trouve is not None:  # ordre unique des verrous : affilié, puis défi (comme _nouveau_defi)
        Affilie.objects.select_for_update().filter(pk=trouve["affilie_id"]).first()
    defi = DefiAffilie.objects.select_for_update().filter(pk=trouve["pk"]).first() if trouve else None
    if defi is None or not defi.actif():
        raise DefiRefuse("invalide", _("Lien invalide ou expiré. Demandez-en un nouveau."))
    defi.utilise_le = timezone.now()
    defi.save(update_fields=["utilise_le"])
    return defi


def lien_valide(jeton, usage):
    defi = DefiAffilie.objects.filter(empreinte=_empreinte(jeton or ""), usage=usage).first() if jeton else None
    return bool(defi and defi.actif())


# --- Réinitialisation du mot de passe ----------------------------------------------------------------------


def demander_reinitialisation(email, reseau, construire_url):
    """Réponse UNIFORME : ne dit jamais si l'adresse existe. `construire_url(chemin)` rend l'URL absolue."""
    email = normaliser_email(email)
    fenetre = timedelta(hours=1)
    if not reserver("reinit-email", email, ENVOIS_PAR_HEURE, fenetre) or not reserver(
        "reinit-reseau", reseau, ENVOIS_PAR_HEURE * 10, fenetre
    ):
        return
    affilie = (
        Affilie.objects.filter(email=email).exclude(statut__in=[StatutAffilie.REFUSE, StatutAffilie.REVOQUE]).first()
    )
    if affilie is None:
        return
    jeton = secrets.token_urlsafe(32)
    with transaction.atomic():
        _nouveau_defi(affilie, UsageDefi.REINITIALISATION, jeton, DUREE_LIEN)
        journaliser(AuditEvent.Action.AFFILIATION, acteur_libelle="affilié", cible=affilie, operation="reinit_demandee")
    url = construire_url(reverse("affilie_reinitialiser", args=[jeton], urlconf="nevarys.urls_beauty"))
    canaux.envoyer(
        "email",
        affilie.email,
        _("Réinitialiser votre mot de passe NÉVARYS"),
        _(
            "Pour choisir un nouveau mot de passe, ouvrez ce lien (valable une heure, une seule fois) : %(url)s\n"
            "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message."
        )
        % {"url": url},
    )


def reinitialiser(jeton, nouveau):
    with transaction.atomic():
        defi = _consommer_lien(jeton, UsageDefi.REINITIALISATION)
        affilie = Affilie.objects.get(pk=defi.affilie_id)  # déjà verrouillé par _consommer_lien
        erreurs = valider_mot_de_passe(nouveau, affilie)
        if erreurs:
            transaction.set_rollback(True)
            raise DefiRefuse("mot_de_passe", " ".join(erreurs))
        affilie.definir_mot_de_passe(nouveau)
        affilie.version_session += 1  # toutes les sessions sont révoquées ; aucune connexion automatique
        affilie.save(update_fields=["mot_de_passe", "version_session", "maj_le"])
        DefiAffilie.objects.filter(affilie=affilie, utilise_le__isnull=True, invalide_le__isnull=True).update(
            invalide_le=timezone.now()
        )
        journaliser(
            AuditEvent.Action.AFFILIATION,
            acteur_libelle="affilié",
            cible=affilie,
            operation="mot_de_passe_reinitialise",
        )
    canaux.envoyer(
        "email",
        affilie.email,
        _("Votre mot de passe NÉVARYS a été modifié"),
        _(
            "Le mot de passe de votre compte affilié vient d'être modifié et vos sessions ont été fermées. "
            "Si ce n'était pas vous, écrivez à l'équipe depuis la page Contact."
        ),
    )
    return affilie


# --- Vérification de l'e-mail -------------------------------------------------------------------------------


def envoyer_verification_email(affilie, construire_url):
    if not reserver("verif-email", str(affilie.pk), ENVOIS_PAR_HEURE, timedelta(hours=1)):
        raise DefiRefuse("limite", _("Trop de demandes. Réessayez dans une heure."))
    jeton = secrets.token_urlsafe(32)
    with transaction.atomic():
        _nouveau_defi(affilie, UsageDefi.VERIFICATION_EMAIL, jeton, DUREE_LIEN)
    url = construire_url(reverse("affilie_verifier_email", args=[jeton], urlconf="nevarys.urls_beauty"))
    return canaux.envoyer(
        "email",
        affilie.email,
        _("Confirmez votre adresse e-mail NÉVARYS"),
        _("Pour confirmer votre adresse, ouvrez ce lien puis validez (valable une heure) : %(url)s") % {"url": url},
    )


def confirmer_email(jeton):
    with transaction.atomic():
        defi = _consommer_lien(jeton, UsageDefi.VERIFICATION_EMAIL)
        affilie = Affilie.objects.select_for_update().get(pk=defi.affilie_id)
        affilie.email_verifie_le = timezone.now()
        affilie.save(update_fields=["email_verifie_le", "maj_le"])
        journaliser(AuditEvent.Action.AFFILIATION, acteur_libelle="affilié", cible=affilie, operation="email_verifie")
    return affilie


# --- Vérification du téléphone (code à 8 chiffres) -----------------------------------------------------------


def envoyer_code_telephone(affilie):
    if not reserver("verif-tel", str(affilie.pk), ENVOIS_PAR_HEURE, timedelta(hours=1)):
        raise DefiRefuse("limite", _("Trop de demandes. Réessayez dans une heure."))
    code = f"{secrets.randbelow(10**8):08d}"
    with transaction.atomic():
        _nouveau_defi(affilie, UsageDefi.VERIFICATION_TELEPHONE, f"{affilie.pk}:{code}", DUREE_CODE)
    return canaux.envoyer(
        "sms",
        affilie.telephone,
        "NÉVARYS",
        _("NÉVARYS : votre code de vérification est %(code)s (10 min).") % {"code": code},
    )


def confirmer_code_telephone(affilie, code):
    """L'essai est compté et VALIDÉ en base avant toute réponse (un échec ne peut pas être annulé par l'erreur)."""
    code = "".join(ch for ch in (code or "") if ch.isdigit())
    with transaction.atomic():
        defi = (
            DefiAffilie.objects.select_for_update()
            .filter(
                affilie=affilie,
                usage=UsageDefi.VERIFICATION_TELEPHONE,
                utilise_le__isnull=True,
                invalide_le__isnull=True,
            )
            .order_by("-cree_le")
            .first()
        )
        if defi is None or not defi.actif() or defi.essais >= ESSAIS_MAX:
            refus = DefiRefuse("invalide", _("Code expiré ou trop d'essais : demandez un nouveau code."))
        else:
            defi.essais += 1
            bon = len(code) == 8 and hmac.compare_digest(defi.empreinte, _empreinte(f"{affilie.pk}:{code}"))
            if bon:
                defi.utilise_le = timezone.now()
                Affilie.objects.filter(pk=affilie.pk).update(telephone_verifie_le=timezone.now())
                journaliser(
                    AuditEvent.Action.AFFILIATION,
                    acteur_libelle="affilié",
                    cible=affilie,
                    operation="telephone_verifie",
                )
                refus = None
            else:
                refus = DefiRefuse(
                    "code", _("Code incorrect. Essais restants : %(n)s.") % {"n": ESSAIS_MAX - defi.essais}
                )
            defi.save(update_fields=["essais", "utilise_le"])
    if refus is not None:
        raise refus
    affilie.refresh_from_db()
    return affilie
