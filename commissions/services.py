"""Services du sous-ledger de commissions (SIMULATION).

Garanties :
- toute écriture est équilibrée (contrainte différée PostgreSQL, forcée en fin d'écriture), append-only, idempotente
  (clé d'événement unique ; même clé + contenu différent = incohérence signalée, jamais écrasée) ;
- ordre de verrouillage : Commande → Commission(s) de la commande → Compte(s) de l'affilié (identifiants croissants) ;
- une commission n'existe que pour une vente attribuée, figée, livrée ET payée (paiement vérifié en ligne, ou
  encaissement à la livraison RAPPROCHÉ — un écart clos n'est pas un paiement) ; jamais sur un clic, une réservation,
  une commande non livrée ou un encaissement non vérifié ; jamais sur le recrutement ;
- montants entiers XAF, règle versionnée figée au calcul (aucune rétroactivité), arrondi explicite ;
- corrections uniquement par écritures compensatoires référencées ; aucune sanction financière automatique ;
- aucune commission n'est retirable ; aucun fournisseur, aucun argent réel.
"""

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.core.exceptions import ObjectDoesNotExist
from django.db import IntegrityError, connection, transaction
from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser

from .models import (
    ActivationSensible,
    Commission,
    Compte,
    CorrectionAttribution,
    Ecriture,
    HistoriqueCommission,
    LigneEcriture,
    NatureCompte,
    ParametresCommission,
    RegleCommission,
    Sens,
    StatutCommission,
    StatutDecision,
    StatutRegle,
    TypeEcriture,
)
from .protections import verifier_equilibre_maintenant

journal = logging.getLogger("nevarys.commissions")

PERM_VOIR = "commissions.voir_commissions"
PERM_TRAITER = "commissions.traiter_commissions"
PERM_PROPOSER = "commissions.proposer_regles_commission"
PERM_APPROUVER = "commissions.approuver_regles_commission"
PERM_DEMANDER_CORRECTION = "commissions.demander_correction_attribution"
PERM_DECIDER_CORRECTION = "commissions.approuver_correction_attribution"
PERM_RAPPROCHER = "commissions.rapprocher_commissions"
PERM_APRES_VENTE = "commissions.gerer_dossiers_apres_vente"


class CommissionRefusee(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class IncoherenceEvenement(Exception):
    """Même clé d'événement, contenu différent : arrêt sûr de l'opération (jamais d'écrasement)."""


def _exiger(acteur, permission):
    if acteur is None or not acteur.has_perm(permission):
        raise CommissionRefusee("permission", _("Action non autorisée pour votre rôle."))
    _identite(acteur)


def _identite(acteur):
    """LOT 07 (R-63) : en mode strict, un compte non rattaché à une personne ne décide pas (arrêt sûr)."""
    from accounts import personnes

    try:
        personnes.exiger_identite(acteur)
    except personnes.IdentiteRefusee as e:
        raise CommissionRefusee(e.code, e.message) from None


def _meme_agent(acteur, autre_id):
    """LOT 07 (R-63) : vrai si `autre_id` (compte) est la MÊME PERSONNE que l'acteur (pas seulement le même compte)."""
    from accounts import personnes

    return personnes.memes_personnes(acteur.pk, autre_id)


def _texte(valeur, maximum):
    return " ".join((valeur or "").split())[:maximum]


def _libre(valeur, maximum):
    """Texte LIBRE saisi par une personne : espaces normalisés puis données personnelles masquées (LOT 06)."""
    from .confidentialite import masquer_donnees_personnelles

    return _texte(masquer_donnees_personnelles(_texte(valeur, maximum * 2)), maximum)


def _meme_personne(acteur, affilie):
    """Conflit d'intérêts : un compte du personnel dont l'e-mail est celui de l'affilié ne décide pas pour lui."""
    from affiliation.attribution import _courriel_canonique

    return bool(affilie and acteur and acteur.email) and _courriel_canonique(acteur.email) == _courriel_canonique(
        affilie.email
    )


# --- Règles versionnées ---------------------------------------------------------------------------------------


def proposer_regle(
    acteur,
    *,
    version,
    taux_pour_dix_mille,
    delai_validation_jours,
    effet_le,
    motif,
    inclure_livraison=False,
    base_hors_taxes=True,
    exclure_carte_cadeau=True,
    plafond_par_vente=None,
    arrondi="inferieur",
):
    _exiger(acteur, PERM_PROPOSER)
    motif = _texte(motif, 300)
    version = _texte(version, 24)
    if len(motif) < 20:
        raise CommissionRefusee("motif", _("Justification obligatoire (20 caractères minimum)."))
    if not version:
        raise CommissionRefusee("version", _("Version obligatoire."))
    if not isinstance(taux_pour_dix_mille, int) or not 0 < taux_pour_dix_mille <= 3000:
        raise CommissionRefusee("taux", _("Taux entier entre 1 et 3000 pour dix mille (0,01 % à 30 %)."))
    if not isinstance(delai_validation_jours, int) or not 0 <= delai_validation_jours <= 365:
        raise CommissionRefusee("delai", _("Délai de validation entier entre 0 et 365 jours."))
    if plafond_par_vente is not None and (not isinstance(plafond_par_vente, int) or plafond_par_vente <= 0):
        raise CommissionRefusee("plafond", _("Plafond entier positif en XAF, ou aucun."))
    if arrondi not in ("inferieur", "plus_proche"):
        raise CommissionRefusee("arrondi", _("Politique d'arrondi inconnue."))
    if effet_le <= timezone.now():
        raise CommissionRefusee(
            "retroactif", _("Une règle ne s'applique jamais rétroactivement : date d'effet future.")
        )
    try:
        with transaction.atomic():
            regle = RegleCommission.objects.create(
                version=version,
                taux_pour_dix_mille=taux_pour_dix_mille,
                delai_validation_jours=delai_validation_jours,
                effet_le=effet_le,
                motif=motif,
                inclure_livraison=bool(inclure_livraison),
                base_hors_taxes=bool(base_hors_taxes),
                exclure_carte_cadeau=bool(exclure_carte_cadeau),
                plafond_par_vente=plafond_par_vente,
                arrondi=arrondi,
                proposee_par=acteur,
            )
            journaliser(AuditEvent.Action.COMMISSION, acteur=acteur, cible=regle, operation="regle_proposee")
    except IntegrityError:
        raise CommissionRefusee("version", _("Cette version existe déjà.")) from None
    return regle


def approuver_regle(regle_id, *, acteur):
    _exiger(acteur, PERM_APPROUVER)
    with transaction.atomic():
        regle = RegleCommission.objects.select_for_update().get(pk=regle_id)
        if regle.statut != StatutRegle.BROUILLON:
            raise CommissionRefusee("etat", _("Seule une règle proposée peut être approuvée."))
        if _meme_agent(acteur, regle.proposee_par_id):
            raise CommissionRefusee("separation", _("Quatre yeux : l'auteur de la proposition ne l'approuve pas."))
        maintenant = timezone.now()
        if regle.effet_le < maintenant:
            raise CommissionRefusee("retroactif", _("Date d'effet dépassée : proposez une nouvelle version."))
        regle.statut, regle.approuvee_par, regle.approuvee_le = StatutRegle.APPROUVEE, acteur, maintenant
        regle.save(update_fields=["statut", "approuvee_par", "approuvee_le"])
        journaliser(AuditEvent.Action.COMMISSION, acteur=acteur, cible=regle, operation="regle_approuvee")
    return regle


def retirer_regle(regle_id, *, acteur, motif):
    _exiger(acteur, PERM_APPROUVER)
    motif = _texte(motif, 200)
    if len(motif) < 10:
        raise CommissionRefusee("motif", _("Motif obligatoire (10 caractères minimum)."))
    with transaction.atomic():
        regle = RegleCommission.objects.select_for_update().get(pk=regle_id)
        if regle.statut != StatutRegle.APPROUVEE:
            raise CommissionRefusee("etat", _("Seule une règle approuvée peut être retirée."))
        regle.statut, regle.retiree_par, regle.retiree_le = StatutRegle.RETIREE, acteur, timezone.now()
        regle.save(update_fields=["statut", "retiree_par", "retiree_le"])
        journaliser(AuditEvent.Action.COMMISSION, acteur=acteur, cible=regle, operation="regle_retiree", motif=motif)
    return regle


def regle_applicable(moment):
    """Règle approuvée en vigueur à `moment` (la plus récente dont l'effet est passé, non retirée à ce moment)."""
    return (
        RegleCommission.objects.filter(effet_le__lte=moment, approuvee_le__isnull=False)
        .filter(Q(statut=StatutRegle.APPROUVEE) | Q(statut=StatutRegle.RETIREE, retiree_le__gt=moment))
        .order_by("-effet_le", "-id")
        .first()
    )


# --- Calcul ---------------------------------------------------------------------------------------------------


def calculer_montant(base, regle):
    """Montant entier XAF : base × taux / 10 000, arrondi selon la règle, plafonné. Jamais de float."""
    if base <= 0:
        return 0
    produit = base * regle.taux_pour_dix_mille
    montant = (produit + 5000) // 10000 if regle.arrondi == "plus_proche" else produit // 10000
    if regle.plafond_par_vente is not None:
        montant = min(montant, regle.plafond_par_vente)
    return montant


def base_eligible(commande, regle):
    """Base nette (hypothèse configurable) : marchandises − remise − carte cadeau (option) − taxes incluses (option)
    + livraison (option) − remboursements non échoués (prudence : imputés entièrement sur la base)."""
    from payments.services import montant_rembourse

    base = commande.sous_total - commande.remise
    if regle.exclure_carte_cadeau:
        base -= min(commande.carte_cadeau, max(base, 0))
    if regle.base_hors_taxes:
        base -= min(commande.taxes_incluses, max(base, 0))
    if regle.inclure_livraison:
        base += commande.frais_livraison
    base -= min(montant_rembourse(commande), max(base, 0))
    return max(base, 0)


@dataclass
class Eligibilite:
    eligible: bool
    motif: str
    attribution: object = None
    affilie: object = None
    eligible_le: datetime | None = None


def attribution_de(commande):
    from affiliation.models import AttributionVente

    return (
        AttributionVente.objects.select_related("affilie")
        .filter(Q(commande=commande) | Q(demande__commande=commande))
        .order_by("id")
        .first()
    )


def affilie_effectif(attribution):
    """Affilié retenu après corrections approuvées (None = attribution retirée). L'attribution d'origine reste."""
    correction = (
        CorrectionAttribution.objects.select_related("nouvel_affilie")
        .filter(attribution=attribution, statut=StatutDecision.APPROUVEE)
        .order_by("-decidee_le", "-id")
        .first()
    )
    return correction.nouvel_affilie if correction else attribution.affilie


def date_paiement(commande):
    from livraisons.models import StatutEncaissement
    from orders.models import StatutPaiement

    if commande.statut_paiement == StatutPaiement.PAYE and commande.paye_le:
        return commande.paye_le
    try:
        encaissement = commande.encaissement
    except ObjectDoesNotExist:
        encaissement = None
    if encaissement is not None and encaissement.statut == StatutEncaissement.RAPPROCHE and encaissement.rapproche_le:
        return encaissement.rapproche_le
    return None


def eligibilite(commande):
    from orders.models import StatutLogistique

    attribution = attribution_de(commande)
    if attribution is None:
        return Eligibilite(False, "sans_attribution")
    if attribution.fige_le is None or attribution.commande_id != commande.pk:
        return Eligibilite(False, "attribution_non_figee", attribution)
    affilie = affilie_effectif(attribution)
    if affilie is None:
        return Eligibilite(False, "attribution_retiree", attribution)
    if commande.annulee_le or commande.numerique:
        return Eligibilite(False, "annulee_ou_numerique", attribution, affilie)
    if commande.statut_logistique != StatutLogistique.LIVREE or not commande.livree_le:
        return Eligibilite(False, "non_livree", attribution, affilie)
    paye = date_paiement(commande)
    if paye is None:
        return Eligibilite(False, "paiement_non_verifie", attribution, affilie)
    return Eligibilite(True, "eligible", attribution, affilie, max(commande.livree_le, paye))


# --- Comptes et écritures -------------------------------------------------------------------------------------


def compte(nature, affilie=None):
    code = nature.upper() if affilie is None else f"{nature.upper()}:{affilie.pk}"
    try:
        with transaction.atomic():
            obj, _c = Compte.objects.get_or_create(nature=nature, affilie=affilie, defaults={"code": code})
    except IntegrityError:
        obj = Compte.objects.get(nature=nature, affilie=affilie)
    return obj


def _empreinte(type_, lignes, **refs):
    contenu = {
        "type": type_,
        "lignes": sorted([c.code, s, int(m)] for c, s, m in lignes),
        "refs": {k: (str(v) if v is not None else None) for k, v in sorted(refs.items())},
    }
    return hashlib.sha256(json.dumps(contenu, sort_keys=True).encode()).hexdigest()


def _source(commande):
    """Pièces source prises en compte (remboursements non échoués), sans donnée personnelle."""
    if commande is None:
        return ""
    ids = commande.remboursements.exclude(statut="echoue").order_by("pk").values_list("pk", flat=True)
    return ("remboursements:" + ",".join(str(i) for i in ids))[:120] if ids else ""


def poster(
    cle,
    type_,
    lignes,
    *,
    motif,
    commission=None,
    commande=None,
    attribution=None,
    regle=None,
    compensee=None,
    auteur=None,
    auteur_libelle="système",
    retrait_ref="",
):
    """Écrit une écriture équilibrée et idempotente. `lignes` : [(compte, sens, montant)] avec montants > 0.
    Rejouée avec la même clé et le même contenu : retourne l'écriture existante sans rien écrire."""
    lignes = [(c, s, int(m)) for c, s, m in lignes if int(m) > 0]
    debit = sum(m for _c, s, m in lignes if s == Sens.DEBIT)
    credit = sum(m for _c, s, m in lignes if s == Sens.CREDIT)
    if len(lignes) < 2 or debit != credit or any(m <= 0 for _c, _s, m in lignes):
        raise IncoherenceEvenement(f"écriture {cle} déséquilibrée ou vide")
    empreinte = _empreinte(
        type_,
        lignes,
        commission=getattr(commission, "pk", None),
        commande=getattr(commande, "pk", None),
        regle=getattr(regle, "pk", None),
        compensee=getattr(compensee, "pk", None),
        **({"retrait": retrait_ref} if retrait_ref else {}),  # LOT 06 : empreintes du LOT 05 inchangées
    )
    existante = Ecriture.objects.filter(cle_evenement=cle).first()
    if existante is not None:
        if existante.empreinte != empreinte:
            raise IncoherenceEvenement(f"clé {cle} déjà utilisée avec un contenu différent")
        return existante, False
    try:
        with transaction.atomic():
            ecriture = Ecriture.objects.create(
                cle_evenement=cle,
                type=type_,
                commission=commission,
                commande=commande,
                attribution=attribution,
                regle=regle,
                compensee=compensee,
                auteur=auteur if getattr(auteur, "pk", None) else None,
                auteur_libelle=auteur_libelle if not getattr(auteur, "pk", None) else "",
                motif=_texte(motif, 200),
                reference_source=_source(commande) if type_ in (TypeEcriture.REDUCTION, TypeEcriture.REPRISE) else "",
                retrait_ref=retrait_ref,
                empreinte=empreinte,
            )
            LigneEcriture.objects.bulk_create(
                [LigneEcriture(ecriture=ecriture, compte=c, sens=s, montant=m) for c, s, m in lignes]
            )
            verifier_equilibre_maintenant(connection)
    except IntegrityError:
        existante = Ecriture.objects.filter(cle_evenement=cle).first()
        if existante is None:
            raise
        if existante.empreinte != empreinte:
            raise IncoherenceEvenement(f"clé {cle} déjà utilisée avec un contenu différent") from None
        return existante, False
    return ecriture, True


def _signe(sens, nature):
    from .models import SENS_NORMAL

    return 1 if SENS_NORMAL[nature] == sens else -1


def solde_compte(compte_):
    """Solde dans le sens normal du compte (dérivé du ledger, jamais stocké)."""
    agregat = compte_.lignes.values("sens").annotate(total=Sum("montant"))
    return sum(_signe(r["sens"], compte_.nature) * r["total"] for r in agregat)


def parts_commission(commission):
    """Soldes, dans leur sens normal, de chaque nature de compte pour les écritures de CETTE commission."""
    parts = {n: 0 for n in NatureCompte.values}
    lignes = (
        LigneEcriture.objects.filter(ecriture__commission=commission)
        .values("compte__nature", "sens")
        .annotate(total=Sum("montant"))
    )
    for r in lignes:
        parts[r["compte__nature"]] += _signe(r["sens"], r["compte__nature"]) * r["total"]
    return parts


def _projeter(commission, *, vers=None, motif, ecriture=None, par=None):
    """Recopie le net du ledger dans la projection et trace l'historique (append-only)."""
    parts = parts_commission(commission)
    avant_statut, avant_net = commission.statut, commission.montant_net
    commission.montant_net = parts[NatureCompte.CHARGE]
    if vers:
        commission.statut = vers
    commission.save(update_fields=["montant_net", "statut", "validee_le", "annulee_le", "validation_bloquee", "maj_le"])
    if (avant_statut, avant_net) != (commission.statut, commission.montant_net) or ecriture is not None:
        HistoriqueCommission.objects.create(
            commission=commission,
            de=avant_statut,
            vers=commission.statut,
            net_avant=avant_net,
            net_apres=commission.montant_net,
            ecriture=ecriture,
            motif=_texte(motif, 200),
            par=par if getattr(par, "pk", None) else None,
        )
    return parts


# --- Transitions -----------------------------------------------------------------------------------------------


def _comptes_affilie(affilie):
    comptes = {n: compte(n, affilie) for n in (NatureCompte.ATTENTE, NatureCompte.DISPONIBLE, NatureCompte.CREANCE)}
    # Verrou des comptes de l'affilié, identifiants croissants (sérialise les décisions dépendant d'un solde).
    list(Compte.objects.select_for_update().filter(pk__in=[c.pk for c in comptes.values()]).order_by("pk"))
    return comptes


def _calculer(commande, el, regle, maintenant):
    base = base_eligible(commande, regle)
    montant = calculer_montant(base, regle)
    if montant <= 0:
        return None
    generation = Commission.objects.filter(commande=commande).count() + 1
    commission = Commission.objects.create(
        cle=f"{commande.pk}:{el.affilie.pk}:{generation}",
        commande=commande,
        attribution=el.attribution,
        affilie=el.affilie,
        regle=regle,
        generation=generation,
        base_initiale=base,
        montant_initial=montant,
        montant_net=0,
        eligible_le=el.eligible_le,
        # Hypothèse prudente : une génération issue d'une correction repart d'un délai complet (contestation possible).
        disponible_a_partir_du=(el.eligible_le if generation == 1 else max(el.eligible_le, maintenant))
        + timedelta(days=regle.delai_validation_jours),
    )
    comptes = _comptes_affilie(el.affilie)
    ecriture, _n = poster(
        f"calcul:{commission.cle}",
        TypeEcriture.CALCUL,
        [(compte(NatureCompte.CHARGE), Sens.DEBIT, montant), (comptes[NatureCompte.ATTENTE], Sens.CREDIT, montant)],
        motif=f"Commission simulée, règle {regle.version}",
        commission=commission,
        commande=commande,
        attribution=el.attribution,
        regle=regle,
    )
    _projeter(commission, motif="calcul", ecriture=ecriture)
    journaliser(
        AuditEvent.Action.COMMISSION,
        acteur_libelle="système",
        cible=commission,
        operation="commission_calculee",
        commande=commande.reference,
        regle=regle.version,
    )
    _signal_velocite(el.affilie, maintenant)
    return commission


def _reduire(commission, cible, *, type_, motif, par=None):
    """Ramène le net à `cible` par une écriture compensatoire : d'abord l'en-attente, puis le disponible ; si le
    disponible de l'affilié ne suffit plus (futur retrait), le reste devient une créance À ARBITRER (aucune
    récupération automatique)."""
    parts = parts_commission(commission)
    net = parts[NatureCompte.CHARGE]
    delta = net - cible
    if delta <= 0:
        return None
    comptes = _comptes_affilie(commission.affilie)
    depuis_attente = min(delta, max(parts[NatureCompte.ATTENTE], 0))
    reste = delta - depuis_attente
    voulu_disponible = min(reste, max(parts[NatureCompte.DISPONIBLE], 0))
    depuis_disponible = min(voulu_disponible, max(solde_compte(comptes[NatureCompte.DISPONIBLE]), 0))
    vers_creance = delta - depuis_attente - depuis_disponible
    lignes = [
        (comptes[NatureCompte.ATTENTE], Sens.DEBIT, depuis_attente),
        (comptes[NatureCompte.DISPONIBLE], Sens.DEBIT, depuis_disponible),
        (comptes[NatureCompte.CREANCE], Sens.DEBIT, vers_creance),
        (compte(NatureCompte.CHARGE), Sens.CREDIT, delta),
    ]
    calcul = commission.ecritures.filter(type=TypeEcriture.CALCUL).first()
    cle = (
        f"annulation:{commission.cle}"
        if type_ == TypeEcriture.ANNULATION
        # Revue fraude n° 1 : la clé porte le RANG de l'écriture dans la commission (la ligne de la commission est
        # verrouillée) — un second cycle « remboursement échoué → remboursement réussi » produit une nouvelle clé.
        else f"reduction:{commission.cle}:{commission.ecritures.count()}:{net}->{cible}"
    )
    ecriture, _n = poster(
        cle,
        type_,
        lignes,
        motif=motif,
        commission=commission,
        commande=commission.commande,
        attribution=commission.attribution,
        regle=commission.regle,
        compensee=calcul,
        auteur=par,
    )
    if vers_creance:
        _anomalie(
            "validation_suspendue", commission.affilie, commission.commande, "créance à arbitrer : aucune récupération"
        )
    return ecriture


def _reprendre(commission, cible, *, motif):
    parts = parts_commission(commission)
    net = parts[NatureCompte.CHARGE]
    delta = cible - net
    if delta <= 0:
        return None
    comptes = _comptes_affilie(commission.affilie)
    vers = comptes[
        NatureCompte.DISPONIBLE if commission.statut == StatutCommission.DISPONIBLE else NatureCompte.ATTENTE
    ]
    # Revue comptable C2 : une créance ouverte sur cette commission est éteinte EN PREMIER (sinon la même somme
    # serait à la fois due à l'affilié et due par lui).
    vers_creance = min(delta, max(parts[NatureCompte.CREANCE], 0))
    ecriture, _n = poster(
        f"reprise:{commission.cle}:{commission.ecritures.count()}:{net}->{cible}",
        TypeEcriture.REPRISE,
        [
            (compte(NatureCompte.CHARGE), Sens.DEBIT, delta),
            (comptes[NatureCompte.CREANCE], Sens.CREDIT, vers_creance),
            (vers, Sens.CREDIT, delta - vers_creance),
        ],
        motif=motif,
        commission=commission,
        commande=commission.commande,
        attribution=commission.attribution,
        regle=commission.regle,
    )
    return ecriture


def _valider(commission, maintenant):
    parts = parts_commission(commission)
    montant = parts[NatureCompte.ATTENTE]
    comptes = _comptes_affilie(commission.affilie)
    ecriture = None
    if montant > 0:
        ecriture, _n = poster(
            f"validation:{commission.cle}",
            TypeEcriture.VALIDATION,
            [
                (comptes[NatureCompte.ATTENTE], Sens.DEBIT, montant),
                (comptes[NatureCompte.DISPONIBLE], Sens.CREDIT, montant),
            ],
            motif="Délai de validation écoulé, vente toujours éligible",
            commission=commission,
            commande=commission.commande,
            attribution=commission.attribution,
            regle=commission.regle,
        )
    commission.validee_le, commission.validation_bloquee = maintenant, ""
    _projeter(commission, vers=StatutCommission.DISPONIBLE, motif="validation", ecriture=ecriture)
    journaliser(
        AuditEvent.Action.COMMISSION, acteur_libelle="système", cible=commission, operation="commission_validee"
    )


def _annuler(commission, motif, par=None):
    ecriture = _reduire(commission, 0, type_=TypeEcriture.ANNULATION, motif=motif, par=par)
    commission.annulee_le = timezone.now()
    _projeter(commission, vers=StatutCommission.ANNULEE, motif=motif, ecriture=ecriture, par=par)
    journaliser(
        AuditEvent.Action.COMMISSION,
        acteur=par,
        acteur_libelle="" if par else "système",
        cible=commission,
        operation="commission_annulee",
        motif=_texte(motif, 120),
    )


def montant_attendu(commission):
    """Montant dû selon la règle FIGÉE de la commission et l'état actuel (remboursements)."""
    return min(
        calculer_montant(base_eligible(commission.commande, commission.regle), commission.regle),
        commission.montant_initial,
    )


def traiter_commande(commande_id, *, maintenant=None, par=None):
    """Applique, de façon idempotente, l'état attendu d'une vente au ledger. Rejouable sans effet, tolérant à
    l'ordre des événements et à une reprise après panne (chaque étape est une écriture à clé unique)."""
    from affiliation.models import StatutAffilie
    from orders.models import Commande

    maintenant = maintenant or timezone.now()
    with transaction.atomic():
        # Revue architecture n° 2 : verrous limités aux lignes visées (of=self) et sans bloquer les clés étrangères
        # (NO KEY UPDATE) ; la Commande reste exclusive avec les chemins paiement et livraison (FOR UPDATE).
        commande = Commande.objects.select_for_update(of=("self",), no_key=True).get(pk=commande_id)
        parametres = ParametresCommission.courants()  # revue n° 12 : lus DANS la transaction, après le verrou
        actives = list(
            Commission.objects.select_for_update(of=("self",), no_key=True)
            .select_related("affilie", "regle", "commande", "attribution")
            .filter(commande=commande)
            .exclude(statut=StatutCommission.ANNULEE)
            .order_by("id")
        )
        el = eligibilite(commande)
        for active in actives:
            if not el.eligible:
                _annuler(active, f"vente devenue inéligible ({el.motif})", par=par)
                continue
            if el.affilie.pk != active.affilie_id:
                _annuler(active, "correction d'attribution approuvée", par=par)
                continue
            attendu = montant_attendu(active)
            if attendu == 0:
                _annuler(active, "montant éligible nul (remboursement total)", par=par)
                continue
            if attendu < active.montant_net:
                ecriture = _reduire(active, attendu, type_=TypeEcriture.REDUCTION, motif="remboursement ou retour")
                _projeter(active, motif="réduction", ecriture=ecriture)
            elif attendu > active.montant_net:
                ecriture = _reprendre(active, attendu, motif="réduction devenue sans objet")
                _projeter(active, motif="reprise", ecriture=ecriture)
            if active.montant_net != attendu:  # revue comptable C1 : jamais d'écart silencieux entre ledger et attendu
                raise IncoherenceEvenement(f"commission {active.cle} : net {active.montant_net} ≠ attendu {attendu}")
            if active.statut == StatutCommission.EN_ATTENTE and maintenant >= active.disponible_a_partir_du:
                if parametres.bloque_par_rapprochement or not parametres.programme_actif or active.gelee_le:
                    pass  # arrêt sûr, programme coupé ou commission gelée par une personne : aucune validation
                elif active.affilie.statut != StatutAffilie.ACTIF:
                    if not active.validation_bloquee:
                        active.validation_bloquee = _texte(_("Affilié non actif : décision humaine requise"), 120)
                        _projeter(active, motif="validation suspendue (affilié non actif)")
                        _anomalie("validation_suspendue", active.affilie, commande, "affilié non actif")
                else:
                    _valider(active, maintenant)
            return active  # une seule commission active par vente (contrainte) : rien d'autre à faire
        if not el.eligible or not parametres.programme_actif:
            return None
        # Revue fraude n° 9 : la règle est celle en vigueur à la date où l'attribution a été FIGÉE (vente),
        # pas à la date d'éligibilité, qu'un retard de rapprochement pourrait déplacer.
        regle = regle_applicable(el.attribution.fige_le)
        if regle is None:
            return None  # configuration absente ou non approuvée : aucun calcul
        commission = _calculer(commande, el, regle, maintenant)
        if commission and maintenant >= commission.disponible_a_partir_du and not parametres.bloque_par_rapprochement:
            if el.affilie.statut == StatutAffilie.ACTIF:
                _valider(commission, maintenant)
        return commission


def commandes_a_traiter():
    """Ventes candidates : attribution figée à une commande, ou commission non annulée."""
    from affiliation.models import AttributionVente

    ids = set(AttributionVente.objects.filter(commande__isnull=False).values_list("commande_id", flat=True))
    ids |= set(Commission.objects.exclude(statut=StatutCommission.ANNULEE).values_list("commande_id", flat=True))
    return sorted(ids, key=str)


def traiter_tout(*, maintenant=None, par=None):
    """Traitement par lot : une transaction par vente ; une erreur isolée n'arrête pas le lot (reprise par rejeu)."""
    resultat = {"traitees": 0, "erreurs": 0, "incoherences": 0}
    for commande_id in commandes_a_traiter():
        try:
            traiter_commande(commande_id, maintenant=maintenant, par=par)
            resultat["traitees"] += 1
        except IncoherenceEvenement:
            resultat["incoherences"] += 1
            journal.exception("commissions : incohérence d'événement (arrêt sûr de la vente)")
        except Exception:  # noqa: BLE001 — isolée et reprise au prochain passage
            resultat["erreurs"] += 1
            journal.exception("commissions : échec isolé, reprise au prochain passage")
    return resultat


# --- Signaux (sans sanction automatique, sans donnée personnelle) ---------------------------------------------


def _anomalie(type_, affilie, commande, note):
    from affiliation.attribution import _anomalie as anomalie_affiliation

    try:
        with transaction.atomic():
            anomalie_affiliation(type_, affilie=affilie, code=getattr(commande, "reference", "")[:12], note=note)
    except Exception:  # noqa: BLE001
        journal.exception("commissions : signal non enregistré")


def _signal_velocite(affilie, maintenant):
    from affiliation.models import AttributionVente

    seuil = ParametresCommission.courants().seuil_velocite_24h
    if AttributionVente.objects.filter(affilie=affilie, cree_le__gte=maintenant - timedelta(hours=24)).count() > seuil:
        _anomalie("velocite", affilie, None, f"plus de {seuil} attributions en 24 h : à revoir")


# --- R-55 : corrections d'attribution compensatoires ---------------------------------------------------------


def demander_correction(attribution_id, nouvel_affilie_id, *, acteur, motif, preuve):
    from affiliation.models import Affilie, AttributionVente, StatutAffilie

    _exiger(acteur, PERM_DEMANDER_CORRECTION)
    motif, preuve = _libre(motif, 300), _libre(preuve, 200)
    if len(motif) < 20:
        raise CommissionRefusee("motif", _("Motif détaillé obligatoire (20 caractères minimum)."))
    if len(preuve) < 6:
        raise CommissionRefusee("preuve", _("Référence de la preuve obligatoire (pièce, appel, message)."))
    with transaction.atomic():
        attribution = AttributionVente.objects.select_for_update().get(pk=attribution_id)
        ancien = affilie_effectif(attribution)
        if ancien is None:
            raise CommissionRefusee("etat", _("Attribution déjà retirée : aucune correction possible ici."))
        nouvel = Affilie.objects.filter(pk=nouvel_affilie_id).first() if nouvel_affilie_id else None
        if nouvel_affilie_id and nouvel is None:
            raise CommissionRefusee("affilie", _("Affilié introuvable."))
        if nouvel is not None and nouvel.pk == ancien.pk:
            raise CommissionRefusee("affilie", _("La correction doit désigner un autre affilié, ou un retrait."))
        if nouvel is not None and nouvel.statut != StatutAffilie.ACTIF:
            raise CommissionRefusee("affilie", _("Seul un affilié actif peut recevoir une attribution corrigée."))
        if _meme_personne(acteur, ancien) or _meme_personne(acteur, nouvel):
            raise CommissionRefusee("separation", _("Conflit d'intérêts : une autre personne doit demander."))
        try:
            with transaction.atomic():
                correction = CorrectionAttribution.objects.create(
                    attribution=attribution,
                    ancien_affilie=ancien,
                    nouvel_affilie=nouvel,
                    motif=motif,
                    preuve=preuve,
                    demandee_par=acteur,
                )
        except IntegrityError:
            raise CommissionRefusee("attente", _("Une correction attend déjà une décision.")) from None
        journaliser(
            AuditEvent.Action.COMMISSION,
            acteur=acteur,
            cible=correction,
            operation="correction_demandee",
            ancien=ancien.code_public,
            nouvel=nouvel.code_public if nouvel else "retrait",
        )
    return correction


def decider_correction(correction_id, *, acteur, approuver, motif=""):
    from orders.models import Commande

    _exiger(acteur, PERM_DECIDER_CORRECTION)
    motif = _texte(motif, 200)
    if not approuver and len(motif) < 10:
        raise CommissionRefusee("motif", _("Motif de refus obligatoire (10 caractères minimum)."))
    with transaction.atomic():
        meta = CorrectionAttribution.objects.select_related("attribution").get(pk=correction_id)
        commande_id = meta.attribution.commande_id
        if commande_id:  # ordre global : Commande d'abord
            Commande.objects.select_for_update(of=("self",), no_key=True).get(pk=commande_id)
        correction = (
            CorrectionAttribution.objects.select_for_update(of=("self",))
            .select_related("attribution", "ancien_affilie", "nouvel_affilie")
            .get(pk=correction_id)
        )
        if correction.statut != StatutDecision.DEMANDEE:
            raise CommissionRefusee("etat", _("Correction déjà décidée."))
        if _meme_agent(acteur, correction.demandee_par_id):
            raise CommissionRefusee("separation", _("Quatre yeux : le demandeur ne décide pas."))
        if _meme_personne(acteur, correction.ancien_affilie) or _meme_personne(acteur, correction.nouvel_affilie):
            raise CommissionRefusee("separation", _("Conflit d'intérêts : une autre personne doit décider."))
        if approuver and affilie_effectif(correction.attribution) != correction.ancien_affilie:
            raise CommissionRefusee("concurrence", _("L'attribution a changé depuis la demande : refaites-la."))
        correction.statut = StatutDecision.APPROUVEE if approuver else StatutDecision.REFUSEE
        correction.decidee_par, correction.decidee_le, correction.motif_decision = acteur, timezone.now(), motif
        correction.save(update_fields=["statut", "decidee_par", "decidee_le", "motif_decision"])
        journaliser(
            AuditEvent.Action.COMMISSION,
            acteur=acteur,
            cible=correction,
            operation="correction_approuvee" if approuver else "correction_refusee",
        )
        if approuver:
            _anomalie("correction_attribution", correction.ancien_affilie, None, "attribution corrigée (quatre yeux)")
            # Revue architecture n° 3 : comptes des DEUX affiliés verrouillés d'avance, par identifiant d'affilié
            # croissant, pour que deux corrections croisées (A→B et B→A) prennent les verrous dans le même ordre.
            for affilie in sorted(
                [a for a in (correction.ancien_affilie, correction.nouvel_affilie) if a is not None], key=lambda a: a.pk
            ):
                _comptes_affilie(affilie)
            if commande_id:
                traiter_commande(commande_id, par=acteur)  # compensation dans la même transaction que la décision
    return correction


# --- Lecture pour les écrans ------------------------------------------------------------------------------------


def soldes_affilie(affilie):
    """Soldes SIMULÉS dérivés du ledger (aucun n'est retirable)."""
    resultat = {n: 0 for n in (NatureCompte.ATTENTE, NatureCompte.DISPONIBLE, NatureCompte.CREANCE)}
    for c in Compte.objects.filter(affilie=affilie):
        resultat[c.nature] = solde_compte(c)
    return resultat


# --- Revue fraude n° 6 : gel humain d'une commission (aucune sanction automatique) ----------------------------


def geler_commission(commission_id, *, acteur, motif):
    _exiger(acteur, PERM_TRAITER)
    motif = _texte(motif, 200)
    if len(motif) < 15:
        raise CommissionRefusee("motif", _("Motif du gel obligatoire (15 caractères minimum)."))
    with transaction.atomic():
        c = Commission.objects.select_for_update().get(pk=commission_id)
        if c.statut != StatutCommission.EN_ATTENTE or c.gelee_le:
            raise CommissionRefusee("etat", _("Seule une commission en attente, non gelée, peut être gelée."))
        c.gelee_le, c.gelee_par, c.motif_gel = timezone.now(), acteur, motif
        c.save(update_fields=["gelee_le", "gelee_par", "motif_gel", "maj_le"])
        journaliser(AuditEvent.Action.COMMISSION, acteur=acteur, cible=c, operation="commission_gelee", motif=motif)
    return c


def degeler_commission(commission_id, *, acteur, motif):
    _exiger(acteur, PERM_TRAITER)
    motif = _texte(motif, 200)
    if len(motif) < 15:
        raise CommissionRefusee("motif", _("Motif de la levée obligatoire (15 caractères minimum)."))
    with transaction.atomic():
        c = Commission.objects.select_for_update().get(pk=commission_id)
        if not c.gelee_le:
            raise CommissionRefusee("etat", _("Cette commission n'est pas gelée."))
        if _meme_agent(acteur, c.gelee_par_id):
            raise CommissionRefusee("separation", _("Quatre yeux : une autre personne lève le gel."))
        c.gelee_le, c.gelee_par, c.motif_gel = None, None, ""
        c.save(update_fields=["gelee_le", "gelee_par", "motif_gel", "maj_le"])
        journaliser(AuditEvent.Action.COMMISSION, acteur=acteur, cible=c, operation="commission_degelee", motif=motif)
    return c


# --- LOT 06 : activation sensible à quatre yeux, désactivation sûre -------------------------------------------


def _interrupteur(cible):
    """(objet de paramètres, nom du champ) de l'interrupteur d'une cible d'activation."""
    from .models import CibleActivation

    if cible == CibleActivation.PROGRAMME:
        return ParametresCommission.courants(), "programme_actif"
    if cible == CibleActivation.RETRAITS:
        from retraits.models import ParametresRetrait

        return ParametresRetrait.courants(), "actif"
    raise CommissionRefusee("cible", _("Fonction inconnue."))


def delai_expiration():
    """Péremption d'une demande sensible sans décision (hypothèse de sûreté configurable, bornée à 1–30 jours)."""
    from django.conf import settings

    jours = getattr(settings, "NEVARYS_EXPIRATION_DEMANDE_SENSIBLE_JOURS", 7)
    return timedelta(days=min(30, max(1, int(jours))))


def expirer_activations(maintenant=None):
    """Clôt (« expirée ») les demandes d'activation sans décision après le délai : jamais d'approbation tardive ni de
    demande fantôme qui bloque la suivante. Idempotent ; audit par demande."""
    limite = (maintenant or timezone.now()) - delai_expiration()
    n = 0
    for pk in list(
        ActivationSensible.objects.filter(statut=StatutDecision.DEMANDEE, demandee_le__lt=limite).values_list(
            "pk", flat=True
        )
    ):
        with transaction.atomic():
            a = ActivationSensible.objects.select_for_update().get(pk=pk)
            if a.statut != StatutDecision.DEMANDEE:
                continue
            a.statut = "expiree"
            a.save(update_fields=["statut"])
            journaliser(AuditEvent.Action.COMMISSION, cible=a, operation="activation_expiree", cible_fn=a.cible)
            n += 1
    return n


def activation_en_attente(cible):
    limite = timezone.now() - delai_expiration()
    return ActivationSensible.objects.filter(
        cible=cible, statut=StatutDecision.DEMANDEE, demandee_le__gte=limite
    ).first()


def demander_activation(cible, *, acteur, motif):
    if acteur is None or not (acteur.has_perm(PERM_PROPOSER) or acteur.has_perm(PERM_APPROUVER)):
        raise CommissionRefusee("permission", _("Action non autorisée pour votre rôle."))
    _identite(acteur)
    motif = _texte(motif, 200)
    if len(motif) < 15:
        raise CommissionRefusee("motif", _("Motif d'activation obligatoire (15 caractères minimum)."))
    objet, champ = _interrupteur(cible)
    if getattr(objet, champ):
        raise CommissionRefusee("etat", _("Cette fonction est déjà activée."))
    expirer_activations()
    try:
        with transaction.atomic():
            activation = ActivationSensible.objects.create(cible=cible, motif=motif, demandee_par=acteur)
    except IntegrityError:
        raise CommissionRefusee("attente", _("Une demande d'activation attend déjà une décision.")) from None
    journaliser(
        AuditEvent.Action.COMMISSION, acteur=acteur, cible=activation, operation="activation_demandee", cible_fn=cible
    )
    return activation


def decider_activation(activation_id, *, acteur, approuver, motif=""):
    _exiger(acteur, PERM_APPROUVER)
    expirer_activations()  # une demande périmée n'est jamais approuvée tardivement
    motif = _texte(motif, 200)
    if not approuver and len(motif) < 10:
        raise CommissionRefusee("motif", _("Motif de refus obligatoire (10 caractères minimum)."))
    with transaction.atomic():
        activation = ActivationSensible.objects.select_for_update().get(pk=activation_id)
        if activation.statut == "expiree":
            raise CommissionRefusee("expiree", _("Demande expirée : en déposer une nouvelle."))
        if activation.statut != StatutDecision.DEMANDEE:
            raise CommissionRefusee("etat", _("Demande déjà décidée."))
        if _meme_agent(acteur, activation.demandee_par_id):
            raise CommissionRefusee("separation", _("Quatre yeux : le demandeur ne décide pas."))
        if approuver:
            objet, champ = _interrupteur(activation.cible)
            if (
                activation.cible == "programme"
                and not RegleCommission.objects.filter(statut=StatutRegle.APPROUVEE).exists()
            ):
                raise CommissionRefusee("regle", _("Aucune règle approuvée : le calcul reste désactivé."))
            setattr(objet, champ, True)
            objet.save(update_fields=[champ, "maj_le"])
        activation.statut = StatutDecision.APPROUVEE if approuver else StatutDecision.REFUSEE
        activation.decidee_par, activation.decidee_le, activation.motif_decision = acteur, timezone.now(), motif
        activation.save(update_fields=["statut", "decidee_par", "decidee_le", "motif_decision"])
        journaliser(
            AuditEvent.Action.COMMISSION,
            acteur=acteur,
            cible=activation,
            operation="activation_approuvee" if approuver else "activation_refusee",
            cible_fn=activation.cible,
        )
    return activation


def desactiver(cible, *, acteur, motif):
    """Désactivation : sens SÛR, une seule personne habilitée suffit (motif et audit obligatoires)."""
    if acteur is None or not (acteur.has_perm(PERM_PROPOSER) or acteur.has_perm(PERM_APPROUVER)):
        raise CommissionRefusee("permission", _("Action non autorisée pour votre rôle."))
    motif = _texte(motif, 200)
    if len(motif) < 10:
        raise CommissionRefusee("motif", _("Motif obligatoire (10 caractères minimum)."))
    with transaction.atomic():
        objet, champ = _interrupteur(cible)
        setattr(objet, champ, False)
        objet.save(update_fields=[champ, "maj_le"])
        journaliser(AuditEvent.Action.COMMISSION, acteur=acteur, operation="desactivation", cible_fn=cible, motif=motif)
