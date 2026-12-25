"""Services de paiement : initiation, vérification, notifications, rapprochement.

Règles :
- la référence marchande est persistée avant tout appel réseau ;
- une seule tentative active par commande (contrainte en base) ;
- le statut n'est jamais pris dans une notification ou un retour navigateur :
  il est relu auprès du prestataire puis comparé (prestataire, références,
  montant XAF, devise, statut final) avant toute confirmation ;
- consommation du stock, statut et intention de reçu sont écrits dans une
  seule transaction ; une confirmation déjà appliquée est sans effet ;
- la réservation reste en place tant qu'un état terminal impayé n'est pas
  confirmé ; un succès postérieur à la libération est une anomalie.
"""

import csv
import io
import logging
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser
from operations.outbox import mettre_en_file
from orders.models import Commande, StatutLogistique, StatutPaiement
from orders.services import consommer_reservations, evenement, liberer_reservations

from .fournisseurs.base import (
    ANNULE,
    ECHOUE,
    EN_ATTENTE,
    EXPIRE,
    REUSSI,
    TERMINAUX_IMPAYES,
    ErreurDefinitive,
    ErreurIncertaine,
    NonSupporte,
    fournisseur,
)
from .models import (
    STATUTS_ACTIFS,
    EvenementPaiement,
    LigneVersement,
    ModeRemboursement,
    Remboursement,
    StatutRemboursement,
    StatutTentative,
    TentativePaiement,
    Versement,
)

journal = logging.getLogger("nevarys.paiements")
VERS_TENTATIVE = {ECHOUE: StatutTentative.ECHOUEE, EXPIRE: StatutTentative.EXPIREE, ANNULE: StatutTentative.ANNULEE}
VERS_COMMANDE = {ECHOUE: StatutPaiement.ECHOUE, ANNULE: StatutPaiement.ECHOUE, EXPIRE: StatutPaiement.EXPIRE}


TAILLE_MAX_NOTIFICATION = 16384  # octets : une notification de prestataire est un petit JSON


def url_retour():
    from django.urls import reverse

    return settings.NEVARYS_BEAUTY_URL + reverse("retour_paiement", urlconf="nevarys.urls_beauty")


def tentative_active(commande):
    return commande.tentatives.filter(active=True).first()


# --- Initiation ---------------------------------------------------------------


def initier(tentative):
    """Appel réseau hors transaction ; l'issue est toujours enregistrée."""
    adaptateur = fournisseur(tentative.fournisseur)
    commande = tentative.commande
    try:
        resultat = adaptateur.initier(tentative, commande, url_retour())
    except ErreurDefinitive as exc:
        _clore_impaye(tentative.pk, ECHOUE, f"Refus du prestataire à la création : {exc}"[:200])
        return TentativePaiement.objects.get(pk=tentative.pk)
    except ErreurIncertaine as exc:
        TentativePaiement.objects.filter(pk=tentative.pk, statut=StatutTentative.CREEE).update(
            statut=StatutTentative.INDETERMINEE, erreur=str(exc)[:200]
        )
        journal.warning("initiation incertaine %s", tentative.reference_marchande)
        # Vérification immédiate par référence marchande (documentée chez Notch Pay).
        return verifier(TentativePaiement.objects.get(pk=tentative.pk), apres_incident=True)
    # E02-L : une confirmation a pu arriver pendant l'appel ; seule une tentative non réglée change de statut, et une
    # réponse sans adresse de paiement (référence déjà créée) n'efface pas celle qui est connue.
    TentativePaiement.objects.filter(pk=tentative.pk, statut__in=STATUTS_ACTIFS).update(
        statut=StatutTentative.EN_ATTENTE,
        reference_fournisseur=resultat.reference_fournisseur,
        **({"url_paiement": resultat.url_paiement} if resultat.url_paiement else {}),
    )
    return TentativePaiement.objects.get(pk=tentative.pk)


# --- Vérification ---------------------------------------------------------------


def verifier(tentative, apres_incident=False):
    """Relit le statut chez le prestataire puis l'applique.

    La tentative retournée porte `statut_relu = True` seulement si un statut du prestataire a été appliqué."""
    adaptateur = fournisseur(tentative.fournisseur)
    try:
        statut = adaptateur.consulter(tentative)
    except ErreurIncertaine:
        TentativePaiement.objects.filter(pk=tentative.pk).update(verifie_le=timezone.now())
        if apres_incident:
            _marquer_a_verifier(tentative.pk, _("Création du paiement non confirmée par le prestataire."))
        return TentativePaiement.objects.get(pk=tentative.pk)
    if statut.introuvable:
        TentativePaiement.objects.filter(pk=tentative.pk).update(verifie_le=timezone.now())
        if tentative.statut in (StatutTentative.INDETERMINEE, StatutTentative.CREEE):
            if tentative.relances_initiation < 1:
                # Rien n'existe sous cette référence : la recréer est sans risque de double débit
                # (Notch Pay rejette une référence déjà utilisée par un 409). La relance est prise par un seul appelant.
                prise = TentativePaiement.objects.filter(
                    pk=tentative.pk, relances_initiation=tentative.relances_initiation, statut__in=STATUTS_ACTIFS
                ).update(relances_initiation=tentative.relances_initiation + 1, statut=StatutTentative.CREEE)
                if prise:
                    return initier(TentativePaiement.objects.get(pk=tentative.pk))
            else:
                _marquer_a_verifier(tentative.pk, _("Paiement introuvable chez le prestataire après relance."))
        return TentativePaiement.objects.get(pk=tentative.pk)
    appliquer(tentative.pk, statut)
    relue = TentativePaiement.objects.get(pk=tentative.pk)
    relue.statut_relu = True
    return relue


def _marquer_a_verifier(tentative_id, motif):
    with transaction.atomic():
        t = TentativePaiement.objects.select_for_update().get(pk=tentative_id)
        c = Commande.objects.select_for_update().get(pk=t.commande_id)
        if c.statut_paiement == StatutPaiement.EN_ATTENTE:
            c.statut_paiement = StatutPaiement.A_VERIFIER
            c.anomalie = motif
            c.save(update_fields=["statut_paiement", "anomalie", "maj_le"])
            evenement(c, "a_verifier", motif)


@transaction.atomic
def appliquer(tentative_id, s):
    """Applique un statut relu chez le prestataire. Idempotent et tolérant au désordre."""
    t = TentativePaiement.objects.select_for_update().get(pk=tentative_id)
    c = Commande.objects.select_for_update().get(pk=t.commande_id)
    t.verifie_le = timezone.now()
    if t.statut in (StatutTentative.REUSSIE, StatutTentative.INCOHERENTE):
        t.save(update_fields=["verifie_le"])
        return "deja_traite"
    t.montant_constate, t.devise_constatee = s.montant, s.devise
    if s.reference_fournisseur and not t.reference_fournisseur:
        t.reference_fournisseur = s.reference_fournisseur

    if s.statut == REUSSI:
        ecarts = []
        if s.reference_marchande and s.reference_marchande != t.reference_marchande:
            ecarts.append(_("référence marchande différente"))
        if s.reference_fournisseur and t.reference_fournisseur and s.reference_fournisseur != t.reference_fournisseur:
            ecarts.append(_("référence prestataire différente"))
        if s.montant != t.montant or t.montant != c.total:
            ecarts.append(_("montant constaté %(m)s XAF au lieu de %(a)d XAF") % {"m": s.montant, "a": t.montant})
        if s.devise != "XAF" or c.devise != "XAF":
            ecarts.append(_("devise %(d)s") % {"d": s.devise or "?"})
        if ecarts:
            t.statut, t.active = StatutTentative.INCOHERENTE, False
            t.save()
            c.statut_paiement = StatutPaiement.A_VERIFIER
            c.statut_logistique = StatutLogistique.BLOQUEE
            c.anomalie = _("Paiement incohérent : %(e)s.") % {"e": ", ".join(ecarts)}
            c.save()
            evenement(c, "paiement_incoherent", c.anomalie[:200])
            journal.warning("paiement de la commande %s incohérent : préparation bloquée", c.reference)
            return "incoherent"
        t.statut, t.active = StatutTentative.REUSSIE, False
        t.save()
        c.paye_le = timezone.now()
        if c.numerique or consommer_reservations(c):
            c.statut_paiement = StatutPaiement.PAYE
            c.statut_logistique = StatutLogistique.LIVREE if c.numerique else StatutLogistique.A_PREPARER
            if c.numerique:  # carte cadeau : rien à préparer ni à expédier, elle devient active
                c.livree_le = timezone.now()
            c.save()
            evenement(c, "paiement_confirme", _("Paiement vérifié : %(m)d XAF") % {"m": s.montant})
            if c.numerique:
                from giftcards import services as cartes

                cartes.activer(c)
            mettre_en_file("recu", f"recu:{c.pk}", c.email, commande=str(c.pk))
            return "confirme"
        # Succès après libération de la réservation : anomalie, préparation bloquée.
        c.statut_paiement = StatutPaiement.A_VERIFIER
        c.statut_logistique = StatutLogistique.BLOQUEE
        c.anomalie = (
            _("Paiement reçu après l'annulation de la commande : rembourser le client (remboursement manuel tracé).")
            if c.annulee_le
            else _(
                "Succès tardif : paiement vérifié après libération de la réservation. "
                "Réaffecter le stock ou rembourser, sous supervision."
            )
        )
        c.save()
        evenement(c, "succes_tardif", _("Succès tardif après libération du stock"))
        journal.warning("paiement de la commande %s reçu tardivement : préparation bloquée", c.reference)
        return "succes_tardif"

    if s.statut in TERMINAUX_IMPAYES:
        if t.statut not in STATUTS_ACTIFS:
            t.save(update_fields=["verifie_le"])
            return "deja_traite"
        t.statut, t.active = VERS_TENTATIVE[s.statut], False
        t.save()
        if c.statut_paiement in (StatutPaiement.EN_ATTENTE, StatutPaiement.A_VERIFIER):
            liberer_reservations(c)
            c.statut_paiement = VERS_COMMANDE[s.statut]
            c.anomalie = ""
            c.save()
            evenement(c, f"paiement_{s.statut}", dict(StatutPaiement.choices)[c.statut_paiement])
        return s.statut

    if s.statut == EN_ATTENTE and t.statut in (StatutTentative.CREEE, StatutTentative.INDETERMINEE):
        t.statut = StatutTentative.EN_ATTENTE
        if c.statut_paiement == StatutPaiement.A_VERIFIER and not c.paye_le:
            c.statut_paiement, c.anomalie = StatutPaiement.EN_ATTENTE, ""
            c.save(update_fields=["statut_paiement", "anomalie", "maj_le"])
    t.save()
    return "en_attente"


def _clore_impaye(tentative_id, statut, motif=""):
    with transaction.atomic():
        t = TentativePaiement.objects.select_for_update().get(pk=tentative_id)
        c = Commande.objects.select_for_update().get(pk=t.commande_id)
        if t.statut not in STATUTS_ACTIFS or c.statut_paiement not in (
            StatutPaiement.EN_ATTENTE,
            StatutPaiement.A_VERIFIER,
        ):
            return
        t.statut, t.active, t.erreur = VERS_TENTATIVE[statut], False, motif[:200]
        t.save()
        liberer_reservations(c)
        c.statut_paiement = VERS_COMMANDE[statut]
        c.save(update_fields=["statut_paiement", "maj_le"])
        evenement(c, f"paiement_{statut}", motif[:200] or dict(StatutPaiement.choices)[c.statut_paiement])


# --- Notifications ---------------------------------------------------------------


def traiter_notification(nom_fournisseur, corps: bytes, entetes):
    """Retourne (code HTTP, résultat). Signature vérifiée avant toute lecture."""
    if len(corps) > TAILLE_MAX_NOTIFICATION:  # LOT 06 : corps borné avant toute lecture
        return 413, "trop_gros"
    adaptateur = fournisseur(nom_fournisseur)
    if not adaptateur.verifier_signature(corps, entetes):
        journal.warning("notification %s : signature invalide", nom_fournisseur)
        return 403, "signature_invalide"
    try:
        notif = adaptateur.lire_notification(corps)
    except (ValueError, TypeError, AttributeError):
        return 400, "illisible"
    tentative = None
    if notif.reference_marchande:
        tentative = TentativePaiement.objects.filter(
            reference_marchande=notif.reference_marchande, fournisseur=nom_fournisseur
        ).first()
    if tentative is None and notif.reference_fournisseur:
        tentative = TentativePaiement.objects.filter(
            reference_fournisseur=notif.reference_fournisseur, fournisseur=nom_fournisseur
        ).first()
    try:
        with transaction.atomic():
            evenement_paiement = EvenementPaiement.objects.create(
                fournisseur=nom_fournisseur,
                cle_dedup=f"{nom_fournisseur}:{notif.cle_dedup}"[:120],
                type=notif.type,
                reference_fournisseur=notif.reference_fournisseur,
                reference_marchande=notif.reference_marchande,
                tentative=tentative,
                donnees={"type": notif.type},
            )
    except IntegrityError:
        evenement_paiement = EvenementPaiement.objects.get(cle_dedup=f"{nom_fournisseur}:{notif.cle_dedup}"[:120])
        # Traitée (ou orpheline) : rien à refaire. Enregistrée mais jamais traitée (panne, prestataire muet) : le
        # renvoi la reprend ; `appliquer` est idempotent.
        if evenement_paiement.traite_le or evenement_paiement.resultat == "orpheline":
            return 200, "doublon"
        tentative = evenement_paiement.tentative
    if tentative is None:
        EvenementPaiement.objects.filter(pk=evenement_paiement.pk).update(resultat="orpheline")
        return 200, "orpheline"
    tentative = verifier(tentative)  # statut relu auprès du prestataire, jamais pris du corps
    EvenementPaiement.objects.filter(pk=evenement_paiement.pk).update(
        traite_le=timezone.now() if getattr(tentative, "statut_relu", False) else None, resultat=tentative.statut
    )
    return 200, tentative.statut


# --- Rapprochement automatique (processus de tâches) ------------------------------


def reconcilier(maintenant=None):
    """Vérifie les paiements non terminés, sans notification ou après coupure.

    Borné : au plus NEVARYS_RAPPROCHEMENT_LOT paiements par passage, les moins récemment vérifiés d'abord ; les
    suivants passent au tour suivant. Une erreur sur un paiement n'arrête pas les autres."""
    maintenant = maintenant or timezone.now()
    echeance = maintenant - timedelta(seconds=settings.NEVARYS_PAIEMENT_DELAI_VERIFICATION)
    bilan = {"verifiees": 0, "annulees": 0, "a_verifier": 0}
    candidates = (
        TentativePaiement.objects.filter(statut__in=STATUTS_ACTIFS, cree_le__lte=echeance)
        .filter(Q(verifie_le__isnull=True) | Q(verifie_le__lte=echeance))
        .select_related("commande")
        .order_by(F("verifie_le").asc(nulls_first=True), "pk")[: settings.NEVARYS_RAPPROCHEMENT_LOT]
    )
    for t in candidates:
        try:
            _rapprocher_un(t, maintenant, bilan)
        except Exception as exc:  # noqa: BLE001 — signalée sans donnée ; ce paiement repasse en fin de file
            journal.error("rapprochement du paiement %s en échec : %s", t.pk, type(exc).__name__)
            TentativePaiement.objects.filter(pk=t.pk).update(verifie_le=timezone.now())
            bilan["erreurs"] = bilan.get("erreurs", 0) + 1
    return bilan


def _rapprocher_un(t, maintenant, bilan):
    t = verifier(t)
    bilan["verifiees"] += 1
    if t.statut not in STATUTS_ACTIFS:
        return
    commande = t.commande
    if commande.reservation_expire_le <= maintenant and t.statut == StatutTentative.EN_ATTENTE:
        # Réservation échue : on demande l'annulation (documentée pour « pending »),
        # puis on relit ; la réservation n'est libérée que sur un état terminal confirmé.
        try:
            if fournisseur(t.fournisseur).annuler(t):
                bilan["annulees"] += 1
            verifier(TentativePaiement.objects.get(pk=t.pk))
        except (ErreurIncertaine, NonSupporte, ErreurDefinitive):
            pass
    limite = commande.cree_le + timedelta(minutes=settings.NEVARYS_PAIEMENT_ATTENTE_MAX_MINUTES)
    t = TentativePaiement.objects.get(pk=t.pk)
    if t.statut in STATUTS_ACTIFS and maintenant >= limite:
        _marquer_a_verifier(t.pk, _("Paiement toujours non terminé : rapprochement manuel requis."))
        bilan["a_verifier"] += 1


# --- Résolution supervisée (WORKSHOP) ------------------------------------------


def annuler_impaye(commande, acteur_libelle):
    """Annulation d'une commande non payée (client ou équipe).

    Refusée si le prestataire indique un succès ou un paiement actif impossible à annuler. Libère le stock réservé ;
    aucun audit ici (le service appelant s'en charge)."""
    t = commande.tentatives.order_by("-cree_le").first()
    if t is not None:
        adaptateur = fournisseur(t.fournisseur)
        statut = adaptateur.consulter(t)  # ErreurIncertaine remonte : jamais d'annulation à l'aveugle
        if statut.statut == REUSSI:
            raise ErreurDefinitive(_("Le prestataire indique un paiement réussi : annulation refusée."))
        if statut.statut == EN_ATTENTE and not adaptateur.annuler(t):
            raise ErreurDefinitive(_("Paiement encore en cours chez le prestataire : annulation impossible."))
    for _essai in range(3):
        with transaction.atomic():
            # Ordre global des verrous (R-34, docs/lot02/A_INVENTAIRE_VERROUS.md) : TentativePaiement (pk croissant)
            # puis Commande, comme `appliquer`, `_clore_impaye` et `cloturer_non_paye`. L'ordre inverse pouvait
            # interbloquer une annulation client et une confirmation de paiement simultanées.
            verrouillees = list(
                TentativePaiement.objects.select_for_update().filter(commande_id=commande.pk).order_by("pk")
            )
            c = Commande.objects.select_for_update().get(pk=commande.pk)
            if {t.pk for t in verrouillees} != set(c.tentatives.values_list("pk", flat=True)):
                # Tentative créée entre les deux verrous (relance) : on recommence, jamais Commande → Tentative.
                continue
            if c.statut_paiement != StatutPaiement.EN_ATTENTE:
                # Le paiement a changé d'état depuis la consultation du prestataire (confirmation concurrente) :
                # annuler maintenant écraserait un paiement reçu.
                raise ErreurDefinitive(
                    _("Le paiement vient de changer d'état : annulation refusée, rechargez la page.")
                )
            for tentative in verrouillees:
                if tentative.active:
                    tentative.statut, tentative.active = StatutTentative.ANNULEE, False
                    tentative.save()
            liberer_reservations(c)
            c.statut_paiement, c.anomalie = StatutPaiement.EXPIRE, ""
            c.save()
            evenement(c, "annulation_impaye", _("Commande annulée avant paiement"), acteur_libelle)
            return
    raise ErreurDefinitive(_("Paiement relancé pendant l'annulation : réessayez dans un instant."))


def cloturer_non_paye(commande, acteur, motif):
    """Clôture manuelle après vérification : refusée si le prestataire indique un succès."""
    t = commande.tentatives.order_by("-cree_le").first()
    adaptateur = fournisseur(t.fournisseur)
    statut = adaptateur.consulter(t)  # ErreurIncertaine remonte : pas de clôture à l'aveugle
    if statut.statut == REUSSI:
        raise ErreurDefinitive(_("Le prestataire indique un paiement réussi : clôture refusée."))
    if statut.statut == EN_ATTENTE and not adaptateur.annuler(t):
        raise ErreurDefinitive(_("Paiement encore en cours chez le prestataire : annulation impossible."))
    with transaction.atomic():
        t = TentativePaiement.objects.select_for_update().get(pk=t.pk)
        c = Commande.objects.select_for_update().get(pk=commande.pk)
        if t.statut == StatutTentative.REUSSIE or c.paye_le:
            raise ErreurDefinitive(_("Le paiement vient de changer d'état : clôture refusée, rechargez la page."))
        t.statut, t.active = StatutTentative.ANNULEE, False
        t.save()
        liberer_reservations(c)
        c.statut_paiement, c.anomalie = StatutPaiement.EXPIRE, ""
        c.save()
        evenement(c, "cloture_manuelle", _("Clôturée comme non payée après vérification"), acteur.get_username())
    journaliser(
        AuditEvent.Action.ANOMALIE_RESOLUE,
        acteur=acteur,
        cible=commande,
        etape="cloture_non_paye",
        motif=motif[:200],
        statut_prestataire=statut.statut or "introuvable",
    )


def montant_rembourse(commande):
    return sum(r.montant for r in commande.remboursements.exclude(statut=StatutRemboursement.ECHOUE))


def tentative_payee(commande):
    return commande.tentatives.filter(statut=StatutTentative.REUSSIE).first()


@transaction.atomic
def rembourser(commande, acteur, montant, motif, *, mode, moyen="", preuve=""):
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    t = tentative_payee(commande)
    if t is None:
        raise ErreurDefinitive(_("Aucun paiement vérifié à rembourser."))
    if not motif.strip():
        raise ErreurDefinitive(_("Le motif est obligatoire."))
    if montant <= 0 or montant + montant_rembourse(commande) > t.montant:
        raise ErreurDefinitive(_("Montant supérieur au reste remboursable."))
    remboursement = Remboursement(
        commande=commande,
        tentative=t,
        montant=montant,
        mode=mode,
        motif=motif[:200],
        moyen=moyen[:120],
        preuve=preuve[:200],
        cree_par=acteur,
    )
    if mode == ModeRemboursement.API:
        adaptateur = fournisseur(t.fournisseur)
        if not adaptateur.remboursement_api:
            raise NonSupporte(_("Remboursement par API non activé pour ce prestataire."))
        reference, _statut = adaptateur.rembourser(t, montant, motif)
        remboursement.reference_fournisseur = reference
        remboursement.statut = StatutRemboursement.DEMANDE
    else:
        if not preuve.strip():
            raise ErreurDefinitive(_("La référence de la preuve est obligatoire."))
        # La commande est verrouillée : un double envoi du formulaire trouve l'enregistrement du premier.
        if commande.remboursements.filter(montant=montant, preuve=preuve[:200]).exists():
            raise ErreurDefinitive(_("Ce remboursement est déjà enregistré avec cette preuve."))
        remboursement.statut = StatutRemboursement.EXECUTE
    remboursement.save()
    evenement(
        commande,
        "remboursement",
        _("Remboursement de %(m)d XAF (%(mode)s)") % {"m": montant, "mode": remboursement.get_mode_display()},
        acteur.get_username(),
    )
    journaliser(
        AuditEvent.Action.REMBOURSEMENT,
        acteur=acteur,
        cible=commande,
        montant=montant,
        mode=mode,
        motif=motif[:200],
        preuve=preuve[:200],
    )
    from loyalty import parrainage
    from loyalty import services as fidelite  # points PRIVILÈGE retirés au prorata, dans la même transaction

    fidelite.retirer_remboursement(commande)
    parrainage.annuler_si_rembourse(commande)
    from giftcards import services as cartes

    cartes.annuler_si_rembourse(commande)
    return remboursement


@transaction.atomic
def verifier_remboursement(remboursement, acteur, preuve=""):
    remboursement = Remboursement.objects.select_for_update().get(pk=remboursement.pk)
    if remboursement.statut not in (StatutRemboursement.DEMANDE, StatutRemboursement.EXECUTE):
        raise ErreurDefinitive(_("Ce remboursement ne peut plus être marqué vérifié."))
    remboursement.statut = StatutRemboursement.VERIFIE
    remboursement.verifie_par, remboursement.verifie_le = acteur, timezone.now()
    if preuve:
        remboursement.preuve = preuve[:200]
    remboursement.save()
    journaliser(
        AuditEvent.Action.REMBOURSEMENT,
        acteur=acteur,
        cible=remboursement.commande,
        etape="verifie",
        remboursement=remboursement.pk,
    )


# --- Versements ---------------------------------------------------------------------

COLONNES_VERSEMENT = ("reference_versement", "date", "reference", "montant", "commission")


@transaction.atomic
def importer_versement(fichier_texte, nom_fournisseur, acteur):
    """CSV : reference_versement,date,reference,montant,commission (une ligne par paiement)."""
    lecteur = csv.DictReader(io.StringIO(fichier_texte))
    if not lecteur.fieldnames or set(COLONNES_VERSEMENT) - set(lecteur.fieldnames):
        raise ErreurDefinitive(_("Colonnes attendues : %(c)s.") % {"c": ", ".join(COLONNES_VERSEMENT)})
    lignes = list(lecteur)
    if not lignes:
        raise ErreurDefinitive(_("Fichier vide."))
    references = {ligne["reference_versement"].strip() for ligne in lignes}
    if len(references) != 1:
        raise ErreurDefinitive(_("Un fichier par versement."))
    reference = references.pop()
    if Versement.objects.filter(reference=reference).exists():
        raise ErreurDefinitive(_("Ce versement est déjà importé."))
    try:
        montants = [(int(ligne["montant"]), int(ligne["commission"])) for ligne in lignes]
    except ValueError as exc:
        raise ErreurDefinitive(_("Montants entiers attendus (XAF).")) from exc
    if any(montant < 0 or commission < 0 or commission > montant for montant, commission in montants):
        raise ErreurDefinitive(_("Montants négatifs ou commission supérieure au montant : relevé refusé."))
    brut, commissions = sum(m for m, _c in montants), sum(c for _m, c in montants)
    versement = Versement.objects.create(
        fournisseur=nom_fournisseur,
        reference=reference,
        date=lignes[0]["date"].strip(),
        montant_brut=brut,
        commissions=commissions,
        montant_net=brut - commissions,
        importe_par=acteur,
    )
    non_rapprochees = []
    for ligne, (montant, commission) in zip(lignes, montants, strict=True):
        ref = ligne["reference"].strip()
        tentative = (
            TentativePaiement.objects.filter(reference_marchande=ref).first()
            or TentativePaiement.objects.filter(reference_fournisseur=ref).first()
        )
        if tentative is None:
            non_rapprochees.append(ref)
        LigneVersement.objects.create(
            versement=versement, tentative=tentative, reference=ref, montant=montant, commission=commission
        )
    journaliser(
        AuditEvent.Action.VERSEMENT_IMPORTE,
        acteur=acteur,
        cible=versement,
        lignes=len(lignes),
        non_rapprochees=non_rapprochees,
    )
    return versement, non_rapprochees


def lignes_rapprochement(tentatives):
    """Encaissé, commission, versé, remboursé et écart par paiement réussi."""
    resultat = []
    for t in tentatives:
        lignes = list(t.lignes_versement.all())
        encaisse = t.montant_constate if t.montant_constate is not None else t.montant
        commission = sum(lv.commission for lv in lignes)
        verse = sum(lv.montant - lv.commission for lv in lignes)
        rembourse = sum(r.montant for r in t.remboursements.all() if r.statut != StatutRemboursement.ECHOUE)
        ecart = encaisse - commission - verse if lignes else None
        statut = (
            "non_verse"
            if not lignes
            else "rapproche"
            if ecart == 0 and sum(lv.montant for lv in lignes) == encaisse
            else "ecart"
        )
        resultat.append(
            {
                "tentative": t,
                "commande": t.commande,
                "encaisse": encaisse,
                "commission": commission,
                "verse": verse,
                "rembourse": rembourse,
                "ecart": ecart,
                "statut": statut,
                "versements": sorted({lv.versement.reference for lv in lignes}),
            }
        )
    return resultat
