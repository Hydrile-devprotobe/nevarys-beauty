"""Attribution commerciale : un lien valide → au plus une attribution par vente.

Règle PILOTE (configurable, NON définitive, à arbitrer par le propriétaire) :
1. l'attribution valide déjà enregistrée sur la demande est conservée (jamais écrasée par un lien ultérieur) ;
2. avant la création de la demande : le PREMIER lien valide reçu dans la fenêtre configurée ;
3. attribution manuelle : personnel habilité, avant conversion, justification et audit obligatoires ;
4. immuable une fois la demande convertie (`fige_le`) ; correction après coup = LOT 05 (écriture compensatoire) ;
5. aucun cumul avec le parrainage historique ; aucune auto-attribution ; aucune commission calculée ici.
Aucun cookie de suivi non essentiel : l'attribution vit dans la session technique, et SEULEMENT si la capture publique
est activée (réglage désactivé par défaut tant que P-01 n'est pas levé). Aucune empreinte d'appareil.
"""

import hashlib
import hmac
import logging
import re
from datetime import UTC, datetime, timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from operations.models import AuditEvent, journaliser

from .cycle import PERM_ATTRIBUER
from .models import (
    REGLE_VERSION,
    Affilie,
    AnomalieAffiliation,
    AttributionVente,
    LienAffilie,
    ModeAttribution,
    ParametresAffiliation,
    StatutAffilie,
    TypeAnomalie,
    jeton_prive,
)

journal = logging.getLogger("nevarys.affiliation")
CLE_CAPTURE = "aff_capture"
FORME_CODE = re.compile(r"^[2-9A-HJKMNP-Z]{10}$")


class AttributionRefusee(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def _empreinte_jeton(jeton):
    from reservations import securite

    if securite.configuration_complete():
        return securite.empreinte("aff-jeton", jeton)
    return hashlib.sha256(f"aff-jeton:{jeton}".encode()).hexdigest()


def _anomalie(type_, *, affilie=None, code="", demande=None, note="", une_par_jour=True):
    """Anomalie sans donnée personnelle ; au plus une par (type, lien, jour) pour qu'un visiteur anonyme ne puisse
    pas remplir la table."""
    from .comptes import compter

    cle = f"{type_}:{code or (affilie.pk if affilie else '-')}:{timezone.now():%Y-%m-%d}"
    if une_par_jour and demande is None and compter("anomalie", cle, timedelta(days=1)) > 1:
        return None
    return AnomalieAffiliation.objects.create(
        type=type_,
        affilie=affilie,
        code_lien=code,
        demande_reference=getattr(demande, "reference", "") if demande is not None else "",
        note=note[:120],
    )


def fenetre_effective_secondes():
    """R-54 : la capture vit dans la session technique ; sa durée réelle est bornée par la durée de session (pas de
    cookie de suivi dédié sans validation juridique). Fenêtre affichée = fenêtre réellement appliquée."""
    from django.conf import settings

    return min(ParametresAffiliation.courants().fenetre_jours * 86400, int(settings.SESSION_COOKIE_AGE))


def fenetre_effective_libelle():
    secondes = fenetre_effective_secondes()
    if secondes % 86400 == 0:
        jours = secondes // 86400
        return ngettext("%(n)s jour", "%(n)s jours", jours) % {"n": jours}
    heures = max(1, secondes // 3600)
    return ngettext("%(n)s heure", "%(n)s heures", heures) % {"n": heures}


def capture_active():
    return ParametresAffiliation.courants().capture_publique


def _capture_valide(capture, maintenant=None):
    if not capture:
        return False
    maintenant = maintenant or timezone.now()
    try:
        recu = datetime.fromtimestamp(capture["recu"], tz=UTC)
        # La fin de fenêtre est fixée à la capture : changer le réglage ne rend pas valides d'anciennes captures.
        jusqua = capture.get("jusqua")
        fin = (
            datetime.fromtimestamp(jusqua, tz=UTC)
            if jusqua
            else recu + timedelta(days=ParametresAffiliation.courants().fenetre_jours)
        )
        return maintenant <= fin
    except (KeyError, TypeError, ValueError, OSError):
        return False


def capter(session, code, maintenant=None):
    """Lit un lien partagé (`?aff=CODE`). Retourne un motif ; ne lève jamais d'exception.

    Premier lien valide conservé : un lien ultérieur ne remplace pas une capture encore valide."""
    if not capture_active() or not FORME_CODE.match(code or ""):
        return "ignore"
    maintenant = maintenant or timezone.now()
    lien = LienAffilie.objects.select_related("affilie").filter(code=code).first()
    if lien is None:
        return "inconnu"  # aucun effet, aucune trace : pas d'oracle ni de remplissage par des codes inventés
    if not lien.valide(maintenant) or lien.affilie.statut != StatutAffilie.ACTIF:
        _anomalie(TypeAnomalie.LIEN_INACTIF, affilie=lien.affilie, code=code)
        return "inactif"
    if _capture_valide(session.get(CLE_CAPTURE), maintenant):
        return "conserve"
    fenetre = timedelta(seconds=fenetre_effective_secondes())
    session[CLE_CAPTURE] = {
        "lien": code,
        "jeton": jeton_prive(),
        "recu": int(maintenant.timestamp()),
        "jusqua": int((maintenant + fenetre).timestamp()),
    }
    return "capte"


def _courriel_canonique(email):
    """Forme comparable : minuscules, sans suffixe « +étiquette », sans points pour les domaines Google."""
    email = (email or "").strip().lower()
    local, _arobase, domaine = email.partition("@")
    local = local.split("+", 1)[0]
    if domaine in ("gmail.com", "googlemail.com"):
        local, domaine = local.replace(".", ""), "gmail.com"
    return f"{local}@{domaine}"


def _meme_personne(affilie, telephone="", email=""):
    from reservations import securite

    if email and _courriel_canonique(email) == _courriel_canonique(affilie.email):
        return True
    if telephone and telephone == affilie.telephone:
        return True
    if telephone and affilie.telephone_hmac and securite.configuration_complete():
        return affilie.telephone_hmac in securite.empreintes_acceptees("tel", telephone)
    return False


def _creer(*, demande=None, commande=None, affilie, lien, capture, mode, justification="", par=None):
    parametres = ParametresAffiliation.courants()
    return AttributionVente.objects.create(
        demande=demande,
        commande=commande,
        affilie=affilie,
        lien=lien,
        code_lien=lien.code if lien else "",
        mode=mode,
        preuve_hmac=_empreinte_jeton(capture["jeton"]) if capture else "",
        recu_le=datetime.fromtimestamp(capture["recu"], tz=UTC) if capture else None,
        fenetre_jours=parametres.fenetre_jours,
        regle_version=REGLE_VERSION,
        justification=justification,
        attribue_par=par,
        fige_le=timezone.now() if (commande is not None and demande is None) else None,
    )


def attribuer_depuis_session(request, *, demande=None, commande=None):
    """Après la création d'une demande (ou d'une commande directe) : applique la règle pilote. Retourne l'attribution
    créée, l'attribution existante, ou None. Ne lève jamais : une vente ne doit jamais échouer à cause d'un lien."""
    capture = request.session.get(CLE_CAPTURE)
    try:
        cible = demande if demande is not None else commande
        existante = AttributionVente.objects.filter(
            **({"demande": demande} if demande is not None else {"commande": commande})
        ).first()
        if existante is not None:
            return existante  # règle 1 : conservée, jamais écrasée
        if not capture_active() or not _capture_valide(capture):
            return None
        lien = LienAffilie.objects.select_related("affilie").filter(code=capture.get("lien", "")).first()
        if lien is None:
            return None
        affilie = lien.affilie
        if not lien.valide() or affilie.statut != StatutAffilie.ACTIF:
            _anomalie(TypeAnomalie.LIEN_INACTIF, affilie=affilie, code=lien.code, demande=cible)
            return None
        telephone = getattr(cible, "telephone", "")
        email = getattr(cible, "email", "")
        connecte = getattr(request, "affilie", None)
        if connecte is not None and connecte.pk == affilie.pk:
            _anomalie(TypeAnomalie.SESSION_AFFILIE, affilie=affilie, code=lien.code, demande=cible)
            return None
        if _meme_personne(affilie, telephone, email):
            _anomalie(TypeAnomalie.AUTO_ATTRIBUTION, affilie=affilie, code=lien.code, demande=cible)
            return None
        try:
            with transaction.atomic():
                # Verrou de l'affilié puis contrôle du statut SOUS verrou : une suspension validée avant nous est vue,
                # une suspension concurrente attend la fin de cette transaction (aucune attribution après suspension).
                if demande is not None:  # ordre global : Demande puis Affilié ; la demande doit être encore active
                    from reservations.models import ETATS_ACTIFS, DemandeReservation

                    figee = DemandeReservation.objects.select_for_update().get(pk=demande.pk)
                    if figee.etat not in ETATS_ACTIFS or figee.commande_id:
                        return None
                verrouille = Affilie.objects.select_for_update().get(pk=affilie.pk)
                if verrouille.statut != StatutAffilie.ACTIF:
                    _anomalie(TypeAnomalie.LIEN_INACTIF, affilie=verrouille, code=lien.code, demande=cible)
                    return None
                attribution = _creer(
                    demande=demande,
                    commande=commande,
                    affilie=affilie,
                    lien=lien,
                    capture=capture,
                    mode=ModeAttribution.AUTOMATIQUE,
                )
                journaliser(
                    AuditEvent.Action.AFFILIATION,
                    acteur_libelle="visiteur",
                    cible=affilie,
                    operation="attribution_auto",
                    lien=lien.code,
                )
        except IntegrityError:  # deux requêtes simultanées : la contrainte unique tranche, une seule attribution
            return AttributionVente.objects.filter(
                **({"demande": demande} if demande is not None else {"commande": commande})
            ).first()
        return attribution
    except Exception:  # noqa: BLE001 — une vente ne doit jamais échouer à cause de l'affiliation
        journal.exception("attribution : échec technique isolé")
        try:
            _anomalie(TypeAnomalie.ATTRIBUTION_ECHEC)
        except Exception:  # noqa: BLE001
            journal.exception("attribution : anomalie non enregistrée")
        return None


def attribuer_manuellement(demande_id, affilie_id, *, acteur, justification):
    """Personnel habilité, AVANT conversion, pour une demande SANS attribution (jamais d'écrasement : une attribution
    existante, automatique ou manuelle, reste ; sa correction relève du LOT 05). Motif et audit obligatoires."""
    if not acteur.has_perm(PERM_ATTRIBUER):
        raise AttributionRefusee("permission", _("Action non autorisée pour votre rôle."))
    justification = " ".join((justification or "").split())[:200]
    if len(justification) < 15:
        raise AttributionRefusee("justification", _("Justification obligatoire (15 caractères minimum)."))
    try:
        return _attribuer_manuellement(demande_id, affilie_id, acteur, justification)
    except AttributionRefusee as refus:
        if refus.code == "auto":
            # Anomalie écrite HORS de la transaction annulée par le refus : elle reste visible à la revue.
            from reservations.models import DemandeReservation

            _anomalie(
                TypeAnomalie.AUTO_ATTRIBUTION,
                affilie=Affilie.objects.filter(pk=affilie_id).first(),
                demande=DemandeReservation.objects.filter(pk=demande_id).first(),
                code="manuelle",
                une_par_jour=False,
            )
        raise


def _attribuer_manuellement(demande_id, affilie_id, acteur, justification):
    from reservations.models import ETATS_ACTIFS, DemandeReservation

    with transaction.atomic():
        demande = DemandeReservation.objects.select_for_update().get(pk=demande_id)  # verrou de la demande d'abord
        affilie = Affilie.objects.select_for_update().get(pk=affilie_id)  # ordre : demande puis affilié
        if demande.etat not in ETATS_ACTIFS or demande.commande_id:
            raise AttributionRefusee("etat", _("Attribution possible seulement avant la conversion de la demande."))
        if affilie.statut != StatutAffilie.ACTIF:
            raise AttributionRefusee("affilie", _("Seul un affilié actif peut recevoir une attribution."))
        if _courriel_canonique(acteur.email) == _courriel_canonique(affilie.email):
            raise AttributionRefusee("separation", _("Conflit d'intérêts : une autre personne doit attribuer."))
        # LOT 07 : plafond de signal contre la concentration (une personne ne distribue pas des attributions en série)
        plafond = getattr(settings, "NEVARYS_ATTRIBUTIONS_MANUELLES_PAR_JOUR", 30)
        depuis = timezone.now() - timedelta(hours=24)
        from django.contrib.auth import get_user_model

        from accounts import personnes

        get_user_model().objects.select_for_update().filter(
            pk=acteur.pk
        ).first()  # sérialise les attributions d'une personne
        comptes = personnes.comptes_de_la_personne(acteur.pk)  # R-63 : le plafond vaut par PERSONNE, pas par compte
        if (
            AttributionVente.objects.filter(
                mode=ModeAttribution.MANUELLE, attribue_par_id__in=comptes, cree_le__gte=depuis
            ).count()
            >= plafond
        ):
            raise AttributionRefusee("plafond", _("Plafond d'attributions manuelles atteint pour 24 heures."))
        if _meme_personne(affilie, demande.telephone, demande.email):
            raise AttributionRefusee("auto", _("Auto-attribution refusée : la demande émane de l'affilié lui-même."))
        if AttributionVente.objects.filter(demande=demande).exists():
            raise AttributionRefusee(
                "existe", _("Cette demande porte déjà une attribution : elle n'est jamais écrasée.")
            )
        try:
            with transaction.atomic():
                attribution = _creer(
                    demande=demande,
                    affilie=affilie,
                    lien=None,
                    capture=None,
                    mode=ModeAttribution.MANUELLE,
                    justification=justification,
                    par=acteur,
                )
        except IntegrityError:  # une attribution automatique concurrente a gagné
            raise AttributionRefusee(
                "existe", _("Cette demande porte déjà une attribution : elle n'est jamais écrasée.")
            ) from None
        journaliser(
            AuditEvent.Action.AFFILIATION,
            acteur=acteur,
            cible=affilie,
            operation="attribution_manuelle",
            demande=demande.reference,
            justification=justification,
        )
    return attribution


def lier_commande(demande, commande):
    """À la conversion : l'attribution de la demande suit la commande et est FIGÉE. Droit acquis même si l'affilié a
    été suspendu depuis (aucune ré-attribution, aucune suppression). Appelée dans la transaction de conversion."""
    attribution = AttributionVente.objects.select_for_update().filter(demande=demande).first()
    if attribution is None:
        return None
    if attribution.commande_id and attribution.commande_id != commande.pk:
        return attribution
    attribution.commande, attribution.fige_le = commande, timezone.now()
    attribution.save(update_fields=["commande", "fige_le"])
    if attribution.affilie.statut != StatutAffilie.ACTIF:  # droit acquis conservé, mais à revoir par une personne
        _anomalie(
            TypeAnomalie.LIEN_INACTIF,
            affilie=attribution.affilie,
            code=attribution.code_lien,
            demande=demande,
            note="vente figée alors que l'affilié n'est plus actif : à revoir",
            une_par_jour=False,
        )
    journaliser(
        AuditEvent.Action.AFFILIATION,
        acteur_libelle="système",
        cible=attribution.affilie,
        operation="attribution_figee",
        commande=commande.reference,
    )
    return attribution


def parrainage_cumulable(commande):
    """Faux si la commande porte une attribution d'affilié : pas de cumul avec la rémunération de parrainage."""
    from django.db.models import Q

    return not AttributionVente.objects.filter(Q(commande=commande) | Q(demande__commande=commande)).exists()


def preuve_valide(attribution, jeton):
    """R-59 : accepte aussi les empreintes calculées avec une ANCIENNE clé (rotation sans perdre les preuves)."""
    from reservations import securite

    if not attribution.preuve_hmac:
        return False
    candidates = (securite.empreintes_acceptees("aff-jeton", jeton) if securite.configuration_complete() else []) + [
        _empreinte_jeton(jeton)
    ]
    return any(hmac.compare_digest(attribution.preuve_hmac, c) for c in candidates)


def statistiques(affilie):
    """Agrégats de SES attributions seulement : aucun nom, téléphone, adresse, montant ni date par vente."""
    from django.db.models import Count, Q

    from orders.models import StatutLogistique

    base = AttributionVente.objects.filter(affilie=affilie)
    agregat = base.aggregate(
        demandes=Count("demande"),
        actives=Count("demande", filter=Q(demande__etat__in=["recue", "rappelee", "confirmee"])),
        converties=Count("demande", filter=Q(demande__etat="convertie")),
        terminees=Count("demande", filter=Q(demande__etat__in=["annulee", "expiree"])),
        commandes=Count("commande"),
        livrees=Count("commande", filter=Q(commande__statut_logistique=StatutLogistique.LIVREE)),
        directes=Count("commande", filter=Q(demande__isnull=True)),
    )
    return agregat
