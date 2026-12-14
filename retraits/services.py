"""Retraits d'affiliés SIMULÉS : réservation atomique, double validation, émission sans verrou, preuve avant succès.

Ordre des verrous (compatible LOT 05 : verrou d'affilié FOR NO KEY UPDATE, qui ne bloque pas les insertions à clé
étrangère faites après le verrou des comptes) : Affilié → comptes de l'affilié (identifiants croissants) →
demande de retrait.
Aucune émission réseau n'a lieu dans une transaction : outbox `TentativeVirement` écrite d'abord, appel ensuite,
issue enregistrée dans une troisième transaction. Une issue INCONNUE conserve les fonds réservés : jamais de ré-émission
à l'aveugle, jamais de libération sans preuve de non-exécution."""

import logging
import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from affiliation.models import Affilie, StatutAffilie
from commissions import services as ledger
from commissions.models import NatureCompte, ParametresCommission, Sens, TypeEcriture
from commissions.services import CommissionRefusee
from operations.models import AuditEvent, journaliser
from payments.fournisseurs.base import ErreurDefinitive

from . import adaptateur as adaptateurs
from .models import (
    ETATS_FINAUX,
    BeneficiaireRetrait,
    DemandeRetrait,
    EtatTentative,
    EvenementRecu,
    IncidentRetrait,
    JournalRetrait,
    ParametresRetrait,
    PropositionParametres,
    StatutBeneficiaire,
    StatutRetrait,
    TentativeVirement,
    TypeIncident,
)

journal = logging.getLogger("nevarys.retraits")

PERM_VOIR = "retraits.voir_retraits"
PERM_REVOIR = "retraits.revoir_retraits"
PERM_APPROUVER = "retraits.approuver_retraits"
PERM_SOUMETTRE = "retraits.soumettre_retraits"
PERM_INCIDENTS = "retraits.gerer_incidents_retraits"
PERM_RAPPROCHER = "retraits.rapprocher_retraits"

R = StatutRetrait
TRANSITIONS = {
    R.RESERVE: {R.EN_REVUE, R.REJETE, R.ANNULE},
    R.EN_REVUE: {R.APPROUVE, R.REJETE, R.ANNULE},
    R.APPROUVE: {R.SOUMIS, R.REJETE, R.ANNULE},
    R.SOUMIS: {R.EN_ATTENTE, R.REUSSI, R.ECHEC, R.INCERTAIN},
    R.EN_ATTENTE: {R.REUSSI, R.ECHEC, R.INCERTAIN},
    R.INCERTAIN: {R.EN_ATTENTE, R.REUSSI, R.ECHEC},
}
FONDS_LIBERES = (R.ECHEC, R.REJETE, R.ANNULE)


def _texte(valeur, maximum):
    """Texte LIBRE (motif, preuve) : espaces normalisés, données personnelles masquées (LOT 06)."""
    return ledger._libre(valeur, maximum)


def _exiger(acteur, permission):
    if acteur is None or not acteur.has_perm(permission):
        raise CommissionRefusee("permission", _("Action non autorisée pour votre rôle."))
    ledger._identite(acteur)


def _meme_agent(acteur, autre_id):
    return ledger._meme_agent(acteur, autre_id)


def _meme_personne(acteur, affilie):
    return ledger._meme_personne(acteur, affilie)


# --- Soldes dérivés du ledger ----------------------------------------------------------------------


NATURES_AFFILIE = (
    NatureCompte.ATTENTE,
    NatureCompte.DISPONIBLE,
    NatureCompte.CREANCE,
    NatureCompte.RESERVE,
    NatureCompte.VERSE,
)


def _comptes(affilie):
    """Comptes de l'affilié (créés au besoin) VERROUILLÉS par identifiant croissant."""
    comptes = {n: ledger.compte(n, affilie) for n in NATURES_AFFILIE}
    list(ledger.Compte.objects.select_for_update().filter(pk__in=[c.pk for c in comptes.values()]).order_by("pk"))
    return comptes


def soldes(affilie):
    """Soldes SIMULÉS dérivés des écritures (jamais stockés). Seul `disponible` est retirable."""
    resultat = {n: 0 for n in NATURES_AFFILIE}
    for c in ledger.Compte.objects.filter(affilie=affilie):  # comptes de l'affilié : natures toutes connues
        resultat[c.nature] = ledger.solde_compte(c)
    return resultat


# --- Bénéficiaire fictif ---------------------------------------------------------------------------

_NUMERO = re.compile(r"^(?:\+?237)?(6\d{8})$")


def normaliser_numero(brut):
    m = _NUMERO.match(re.sub(r"[\s.-]", "", brut or ""))
    return f"+237{m.group(1)}" if m else None


def masquer_numero(numero):
    return f"+237 6** *** {numero[-3:]}" if numero and len(numero) >= 6 else "***"


def ajouter_beneficiaire(affilie_id, operateur, numero, *, reauth_recente, maintenant=None):
    """Enregistre un bénéficiaire À VÉRIFIER (code simulé envoyé). Exige une authentification récente. Jamais de PIN."""
    from affiliation import canaux
    from affiliation.recuperation import _empreinte

    maintenant = maintenant or timezone.now()
    if not reauth_recente:
        raise CommissionRefusee(
            "reauth", _("Confirmez d'abord votre identité (mot de passe) pour changer de bénéficiaire.")
        )
    if operateur not in ("mtn", "orange"):
        raise CommissionRefusee("operateur", _("Opérateur inconnu."))
    normalise = normaliser_numero(numero)
    if not normalise:
        raise CommissionRefusee("numero", _("Numéro invalide (format camerounais 6XXXXXXXX)."))
    code = "".join(secrets.choice("0123456789") for _i in range(8))
    with transaction.atomic():
        affilie = Affilie.objects.select_for_update(no_key=True).get(pk=affilie_id)
        if affilie.statut != StatutAffilie.ACTIF:
            raise CommissionRefusee("statut", _("Compte non actif."))
        # LOT 07 : plafond d'envois de codes par affilié et par 24 h (coût d'envoi, remise à zéro des essais).
        envois = AuditEvent.objects.filter(
            details__operation="beneficiaire_ajoute",
            details__affilie=affilie.pk,
            cree_le__gte=maintenant - timedelta(hours=24),
        ).count()
        if envois >= getattr(settings, "NEVARYS_ENVOIS_CODE_PAR_JOUR", 5):
            raise CommissionRefusee("plafond", _("Trop de codes demandés aujourd'hui : réessayez demain."))
        BeneficiaireRetrait.objects.filter(affilie=affilie, statut=StatutBeneficiaire.A_VERIFIER).delete()
        b = BeneficiaireRetrait.objects.create(
            affilie=affilie,
            operateur=operateur,
            numero=normalise,
            numero_masque=masquer_numero(normalise),
            code_hmac=_empreinte(f"benef:{affilie.pk}:{code}"),
            code_expire_le=maintenant + timedelta(minutes=10),
        )
        journaliser(
            AuditEvent.Action.COMMISSION,
            acteur_libelle="affilié",
            cible=b,
            operation="beneficiaire_ajoute",
            affilie=affilie.pk,
        )
    canaux.envoyer("sms", normalise, "Code de vérification", f"Code de vérification du bénéficiaire (simulé) : {code}")
    return b


def verifier_beneficiaire(affilie_id, code, *, maintenant=None):
    import hmac

    from affiliation import canaux
    from affiliation.recuperation import _empreinte

    maintenant = maintenant or timezone.now()
    parametres = ParametresRetrait.courants()
    invalide = False
    with transaction.atomic():
        affilie = Affilie.objects.select_for_update(no_key=True).get(pk=affilie_id)
        b = BeneficiaireRetrait.objects.select_for_update().filter(affilie=affilie, statut="a_verifier").first()
        if b is None or b.code_expire_le is None or maintenant > b.code_expire_le or b.essais >= 5:
            invalide = True
        else:
            BeneficiaireRetrait.objects.filter(pk=b.pk).update(
                essais=b.essais + 1
            )  # l'essai est compté même en cas d'échec
            if hmac.compare_digest(b.code_hmac, _empreinte(f"benef:{affilie.pk}:{code.strip()}")):
                ancien = BeneficiaireRetrait.objects.filter(affilie=affilie, statut="verifie").first()
                delai = timedelta(hours=parametres.delai_beneficiaire_heures) if ancien else timedelta(0)
                if ancien:
                    BeneficiaireRetrait.objects.filter(pk=ancien.pk).update(statut=StatutBeneficiaire.REMPLACE)
                BeneficiaireRetrait.objects.filter(pk=b.pk).update(
                    statut=StatutBeneficiaire.VERIFIE,
                    verifie_le=maintenant,
                    utilisable_des=maintenant + delai,
                    code_hmac="",
                )
                journaliser(
                    AuditEvent.Action.COMMISSION,
                    acteur_libelle="affilié",
                    cible=b,
                    operation="beneficiaire_verifie",
                    remplace=bool(ancien),
                )
            else:
                invalide = True
    if invalide:
        raise CommissionRefusee("code", _("Code invalide ou expiré : demandez-en un nouveau."))
    if ancien:  # notification de l'ancien et du nouveau canal (simulés, numéros masqués)
        canaux.envoyer(
            "email", affilie.email, "Bénéficiaire de retrait modifié", f"Nouveau bénéficiaire : {b.numero_masque}."
        )
        canaux.envoyer("sms", ancien.numero, "Bénéficiaire modifié", "Le bénéficiaire de vos retraits a changé.")
    return BeneficiaireRetrait.objects.get(pk=b.pk)


def beneficiaire_courant(affilie):
    return BeneficiaireRetrait.objects.filter(affilie=affilie, statut=StatutBeneficiaire.VERIFIE).first()


# --- Contrôles communs -----------------------------------------------------------------------------


def _controles(affilie, parametres, soldes_, *, demande=None):
    """Statut, vérification, arrêt sûr, créance : levés à chaque étape critique."""
    if not parametres.actif:
        raise CommissionRefusee("inactif", _("Les retraits simulés ne sont pas activés."))
    if affilie.statut != StatutAffilie.ACTIF:
        raise CommissionRefusee("statut", _("Compte d'affilié non actif."))
    if affilie.email_verifie_le is None:
        raise CommissionRefusee("verification", _("Adresse e-mail non confirmée."))
    if ParametresCommission.courants().bloque_par_rapprochement:
        raise CommissionRefusee(
            "arret_sur", _("Arrêt sûr en cours : aucun retrait tant que le contrôle n'est pas levé.")
        )
    if soldes_[NatureCompte.CREANCE] > 0:
        raise CommissionRefusee("creance", _("Une créance est ouverte : décision humaine requise."))
    if IncidentRetrait.objects.filter(
        demande__affilie=affilie,
        clos_le__isnull=True,
        type__in=[TypeIncident.CONTRADICTOIRE, TypeIncident.ECART],
    ).exists():
        raise CommissionRefusee(
            "incident", _("Un incident de retrait est ouvert : aucun retrait tant qu'il n'est pas clos.")
        )


def _journaliser(demande, vers, *, acteur=None, motif="", ecriture=None, de=None):
    JournalRetrait.objects.create(
        demande=demande,
        de=de if de is not None else demande.statut,
        vers=vers,
        par=acteur if getattr(acteur, "pk", None) else None,
        par_libelle="" if getattr(acteur, "pk", None) else "système",
        motif=_texte(motif, 200),
        ecriture_cle=ecriture.cle_evenement if ecriture is not None else "",
    )


def _passer(demande, vers, *, acteur=None, motif="", ecriture=None, **champs):
    if vers not in TRANSITIONS.get(demande.statut, set()):
        raise CommissionRefusee("transition", _("Transition impossible depuis l'état actuel."))
    avant = demande.statut
    demande.statut = vers
    for k, v in champs.items():
        setattr(demande, k, v)
    if vers in ETATS_FINAUX:
        demande.cloture_le = timezone.now()
    demande.save()
    _journaliser(demande, vers, acteur=acteur, motif=motif, ecriture=ecriture, de=avant)
    journaliser(
        AuditEvent.Action.COMMISSION,
        acteur=acteur,
        acteur_libelle="" if getattr(acteur, "pk", None) else "système",
        cible=demande,
        operation="retrait_" + vers,
    )


def _verrouiller(demande_id):
    """Affilié → comptes → demande (ordre unique). Retourne (demande, affilie, comptes)."""
    d0 = DemandeRetrait.objects.only("affilie_id").get(pk=demande_id)
    affilie = Affilie.objects.select_for_update(no_key=True).get(pk=d0.affilie_id)
    comptes = _comptes(affilie)
    demande = DemandeRetrait.objects.select_for_update().get(pk=demande_id)
    return demande, affilie, comptes


# --- Demande et réservation ------------------------------------------------------------------------


def demander_retrait(affilie_id, montant_brut, cle_client, *, maintenant=None):
    maintenant = maintenant or timezone.now()
    cle_client = (cle_client or "")[:64]
    if not cle_client or isinstance(montant_brut, bool) or not isinstance(montant_brut, int) or montant_brut <= 0:
        raise CommissionRefusee("montant", _("Montant entier en FCFA, supérieur à zéro."))
    with transaction.atomic():
        affilie = Affilie.objects.select_for_update(no_key=True).get(pk=affilie_id)
        comptes = _comptes(affilie)
        existante = DemandeRetrait.objects.filter(affilie=affilie, cle_client=cle_client).first()
        if existante is not None:  # idempotence : la même demande n'est jamais réservée deux fois
            if existante.montant_brut != montant_brut:
                raise CommissionRefusee("idempotence", _("Cette clé a déjà servi pour un autre montant."))
            return existante, False
        parametres = ParametresRetrait.courants()
        s = {n: ledger.solde_compte(c) for n, c in comptes.items()}
        _controles(affilie, parametres, s)
        if not (parametres.montant_minimum <= montant_brut <= parametres.montant_maximum):
            raise CommissionRefusee(
                "limites",
                _("Montant hors limites (minimum %(a)s, maximum %(b)s FCFA).")
                % {"a": parametres.montant_minimum, "b": parametres.montant_maximum},
            )
        deja = sum(
            DemandeRetrait.objects.filter(affilie=affilie, cree_le__gte=maintenant - timedelta(hours=24))
            .exclude(statut__in=FONDS_LIBERES)
            .values_list("montant_brut", flat=True)
        )
        if deja + montant_brut > parametres.plafond_journalier:
            raise CommissionRefusee("plafond", _("Plafond journalier atteint."))
        b = beneficiaire_courant(affilie)
        if b is None or b.utilisable_des is None or b.utilisable_des > maintenant:
            raise CommissionRefusee("beneficiaire", _("Aucun bénéficiaire vérifié et utilisable pour le moment."))
        if s[NatureCompte.DISPONIBLE] < montant_brut:
            raise CommissionRefusee("solde", _("Solde disponible insuffisant."))
        frais = parametres.frais_pour(montant_brut)
        if frais >= montant_brut:
            raise CommissionRefusee("frais", _("Le montant ne couvre pas les frais."))
        reference = "RT-" + secrets.token_hex(5).upper()
        demande = DemandeRetrait.objects.create(
            reference=reference,
            cle_client=cle_client,
            affilie=affilie,
            beneficiaire=b,
            operateur=b.operateur,
            numero=b.numero,
            numero_masque=b.numero_masque,
            montant_brut=montant_brut,
            frais=frais,
            montant_net=montant_brut - frais,
            parametres_version=parametres.version,
        )
        ecriture, _n = ledger.poster(
            f"ret:reserve:{reference}",
            TypeEcriture.RETRAIT_RESERVE,
            [
                (comptes[NatureCompte.DISPONIBLE], Sens.DEBIT, montant_brut),
                (comptes[NatureCompte.RESERVE], Sens.CREDIT, montant_brut),
            ],
            motif="Fonds réservés pour un retrait simulé",
            retrait_ref=reference,
        )
        JournalRetrait.objects.create(
            demande=demande, de="", vers=R.RESERVE, par_libelle="affilié", ecriture_cle=ecriture.cle_evenement
        )
        journaliser(AuditEvent.Action.COMMISSION, acteur_libelle="affilié", cible=demande, operation="retrait_reserve")
    return demande, True


def _liberer(demande, comptes, vers, *, acteur=None, motif=""):
    """Libère les fonds réservés (rejet, annulation, échec DÉFINITIF prouvé). Écriture compensatoire idempotente."""
    ecriture, _n = ledger.poster(
        f"ret:libere:{demande.reference}",
        TypeEcriture.RETRAIT_LIBERE,
        [
            (comptes[NatureCompte.RESERVE], Sens.DEBIT, demande.montant_brut),
            (comptes[NatureCompte.DISPONIBLE], Sens.CREDIT, demande.montant_brut),
        ],
        motif=_texte(motif, 200) or "Fonds libérés",
        retrait_ref=demande.reference,
        auteur=acteur,
    )
    _passer(demande, vers, acteur=acteur, motif=motif, ecriture=ecriture, motif_decision=_texte(motif, 200))


def _regler(demande, comptes, *, acteur=None, motif=""):
    """Succès VÉRIFIÉ : la réserve est soldée (net versé + frais retenus)."""
    lignes = [
        (comptes[NatureCompte.RESERVE], Sens.DEBIT, demande.montant_brut),
        (comptes[NatureCompte.VERSE], Sens.CREDIT, demande.montant_net),
    ]
    if demande.frais:
        lignes.append((ledger.compte(NatureCompte.FRAIS), Sens.CREDIT, demande.frais))
    ecriture, _n = ledger.poster(
        f"ret:regle:{demande.reference}",
        TypeEcriture.RETRAIT_REGLE,
        lignes,
        motif=_texte(motif, 200) or "Retrait réglé (succès vérifié)",
        retrait_ref=demande.reference,
        auteur=acteur,
    )
    _passer(demande, R.REUSSI, acteur=acteur, motif=motif, ecriture=ecriture)


def _succes_tardif_prouve(demande):
    """R-70 : le succès tardif doit être LU chez le prestataire (jamais cru sur parole) et concorder (référence
    marchande, montant net, devise XAF). Sinon : aucune régularisation, l'incident reste ouvert."""
    t = _derniere_tentative(demande)
    if t is None:
        raise CommissionRefusee("preuve", _("Aucune émission connue pour ce retrait."))
    try:
        lu = adaptateurs.adaptateur().consulter(cle=t.cle)
    except Exception:  # noqa: BLE001 — lecture impossible : aucune régularisation sur une preuve non relue
        raise CommissionRefusee("preuve", _("Lecture impossible chez le prestataire : réessayez plus tard.")) from None
    if (
        lu.statut != adaptateurs.REUSSI
        or lu.reference_marchande != t.cle
        or lu.devise != demande.devise
        or lu.montant != demande.montant_net
    ):
        raise CommissionRefusee("preuve", _("Le prestataire ne confirme pas un succès concordant."))


def _deja_regularise(demande):
    from commissions.models import Ecriture

    return Ecriture.objects.filter(cle_evenement=f"ret:regularise:{demande.reference}").exists()


def _regulariser(demande, comptes, *, acteur, motif):
    """Succès TARDIF d'un retrait dont les fonds avaient été libérés : le disponible ne devient jamais négatif. La part
    encore disponible est soldée ; l'éventuel reste (fonds déjà dépensés ou retirés) devient une CRÉANCE sur l'affilié
    (hypothèse autorisée, aucun recouvrement automatique). Écriture équilibrée, idempotente (une par retrait) ; l'état
    d'origine du retrait et la preuve restent intacts. Jamais de double débit : seule la différence est constatée."""
    if _deja_regularise(demande):
        raise CommissionRefusee("deja", _("Ce succès tardif est déjà régularisé."))
    dispo = max(0, ledger.solde_compte(comptes[NatureCompte.DISPONIBLE]))
    part = min(dispo, demande.montant_brut)
    reste = demande.montant_brut - part
    lignes = [(comptes[NatureCompte.VERSE], Sens.CREDIT, demande.montant_net)]
    if part:
        lignes.append((comptes[NatureCompte.DISPONIBLE], Sens.DEBIT, part))
    if reste:
        lignes.append((comptes[NatureCompte.CREANCE], Sens.DEBIT, reste))
    if demande.frais:
        lignes.append((ledger.compte(NatureCompte.FRAIS), Sens.CREDIT, demande.frais))
    ledger.poster(
        f"ret:regularise:{demande.reference}",
        TypeEcriture.RETRAIT_REGULARISE,
        lignes,
        motif=_texte(motif, 200),
        retrait_ref=demande.reference,
        auteur=acteur,
    )


# --- Double validation -----------------------------------------------------------------------------


def revoir(demande_id, *, acteur, accepter, motif=""):
    _exiger(acteur, PERM_REVOIR)
    motif = _texte(motif, 200)
    if not accepter and len(motif) < 10:
        raise CommissionRefusee("motif", _("Motif de rejet obligatoire (10 caractères minimum)."))
    with transaction.atomic():
        demande, affilie, comptes = _verrouiller(demande_id)
        if demande.statut != R.RESERVE:
            raise CommissionRefusee("etat", _("Cette demande n'attend pas de revue."))
        if _meme_personne(acteur, affilie):
            raise CommissionRefusee("separation", _("Conflit d'intérêts : une autre personne doit décider."))
        if accepter:
            _controles(affilie, ParametresRetrait.courants(), {n: ledger.solde_compte(c) for n, c in comptes.items()})
            _passer(demande, R.EN_REVUE, acteur=acteur, motif=motif, revue_par=acteur, revue_le=timezone.now())
        else:
            _liberer(demande, comptes, R.REJETE, acteur=acteur, motif=motif)
    return demande


def approuver(demande_id, *, acteur, accepter, motif=""):
    _exiger(acteur, PERM_APPROUVER)
    motif = _texte(motif, 200)
    if not accepter and len(motif) < 10:
        raise CommissionRefusee("motif", _("Motif de rejet obligatoire (10 caractères minimum)."))
    with transaction.atomic():
        demande, affilie, comptes = _verrouiller(demande_id)
        if demande.statut != R.EN_REVUE:
            raise CommissionRefusee("etat", _("Cette demande n'attend pas d'approbation."))
        if _meme_agent(acteur, demande.revue_par_id):
            raise CommissionRefusee(
                "separation", _("Double validation : la revue et l'approbation sont deux personnes.")
            )
        if _meme_personne(acteur, affilie):
            raise CommissionRefusee("separation", _("Conflit d'intérêts : une autre personne doit décider."))
        if accepter:
            _controles(affilie, ParametresRetrait.courants(), {n: ledger.solde_compte(c) for n, c in comptes.items()})
            _passer(demande, R.APPROUVE, acteur=acteur, motif=motif, approuve_par=acteur, approuve_le=timezone.now())
        else:
            _liberer(demande, comptes, R.REJETE, acteur=acteur, motif=motif)
    return demande


def rejeter(demande_id, *, acteur, motif):
    """Rejet motivé d'une demande NON encore soumise (réservée, revue ou approuvée) : fonds libérés. Évite qu'une
    demande
    approuvée dont le bénéficiaire a changé (ou devenue interdite) garde des fonds réservés indéfiniment."""
    _exiger(acteur, PERM_APPROUVER)
    motif = _texte(motif, 200)
    if len(motif) < 10:
        raise CommissionRefusee("motif", _("Motif de rejet obligatoire (10 caractères minimum)."))
    with transaction.atomic():
        demande, affilie, comptes = _verrouiller(demande_id)
        if demande.statut not in (R.RESERVE, R.EN_REVUE, R.APPROUVE):
            raise CommissionRefusee("etat", _("Cette demande ne peut plus être rejetée."))
        if _meme_personne(acteur, affilie):
            raise CommissionRefusee("separation", _("Conflit d'intérêts : une autre personne doit décider."))
        _liberer(demande, comptes, R.REJETE, acteur=acteur, motif=motif)
    return demande


def annuler_par_affilie(demande_id, affilie_id):
    """L'affilié annule tant que la demande n'est pas approuvée."""
    if DemandeRetrait.objects.filter(pk=demande_id).exclude(affilie_id=affilie_id).exists():
        raise CommissionRefusee("permission", _("Demande introuvable."))  # aucun verrou sur les comptes d'autrui
    with transaction.atomic():
        demande, affilie, comptes = _verrouiller(demande_id)
        if demande.affilie_id != affilie_id:
            raise CommissionRefusee("permission", _("Demande introuvable."))
        if demande.statut not in (R.RESERVE, R.EN_REVUE):
            raise CommissionRefusee("etat", _("Cette demande ne peut plus être annulée."))
        _liberer(demande, comptes, R.ANNULE, motif="Annulée par l'affilié")
    return demande


# --- Émission : outbox, appel hors transaction, issue ----------------------------------------------


def _hors_transaction():
    if connection.in_atomic_block and not getattr(settings, "NEVARYS_TESTS_ATOMIQUES", False):
        raise RuntimeError("Appel au prestataire interdit dans une transaction (aucun verrou SQL pendant l'appel).")


def _preparer_emission(demande_id, acteur):
    with transaction.atomic():
        demande, affilie, comptes = _verrouiller(demande_id)
        if demande.statut != R.APPROUVE:
            raise CommissionRefusee("etat", _("Cette demande n'est pas prête à être soumise."))
        if _meme_agent(acteur, demande.approuve_par_id) or _meme_agent(acteur, demande.revue_par_id):
            raise CommissionRefusee(
                "separation", _("Revue, approbation et soumission sont trois personnes distinctes.")
            )
        if _meme_personne(acteur, affilie):
            raise CommissionRefusee("separation", _("Conflit d'intérêts : une autre personne doit décider."))
        _controles(affilie, ParametresRetrait.courants(), {n: ledger.solde_compte(c) for n, c in comptes.items()})
        b = demande.beneficiaire
        if b.statut != StatutBeneficiaire.VERIFIE or b.numero != demande.numero:
            raise CommissionRefusee("beneficiaire", _("Le bénéficiaire a changé depuis la demande : rejetez-la."))
        rang = demande.tentatives.count() + 1
        tentative = TentativeVirement.objects.create(demande=demande, rang=rang, cle=f"{demande.reference}-{rang}")
        _passer(demande, R.SOUMIS, acteur=acteur, soumis_par=acteur, soumis_le=timezone.now())
        return tentative.pk


def soumettre(demande_id, *, acteur):
    """Émet le décaissement SIMULÉ. Hors transaction ; issue inconnue ⇒ fonds conservés, aucune ré-émission."""
    _exiger(acteur, PERM_SOUMETTRE)
    tentative_id = _preparer_emission(demande_id, acteur)
    tentative = TentativeVirement.objects.select_related("demande").get(pk=tentative_id)
    demande = tentative.demande
    _hors_transaction()
    try:
        resultat = adaptateurs.adaptateur().decaisser(
            cle=tentative.cle,
            montant=demande.montant_net,
            devise=demande.devise,
            operateur=demande.operateur,
            numero=demande.numero,
        )
    except ErreurDefinitive as e:  # refus avant toute opération : preuve de NON-exécution
        _enregistrer_refus(tentative_id, str(e))
        return DemandeRetrait.objects.get(pk=demande_id)
    except Exception as e:  # noqa: BLE001 — coupure, délai, 5xx, erreur inattendue : issue INCONNUE
        _enregistrer_incertitude(tentative_id, f"{type(e).__name__}")
        return DemandeRetrait.objects.get(pk=demande_id)
    with transaction.atomic():
        demande, _affilie, _comptes = _verrouiller(demande_id)
        TentativeVirement.objects.filter(pk=tentative_id).update(etat=EtatTentative.ACCEPTEE, fin_le=timezone.now())
        if demande.statut == R.SOUMIS:
            _passer(demande, R.EN_ATTENTE, reference_fournisseur=resultat.reference_fournisseur)
    rafraichir(demande_id)  # le succès ne se déduit jamais de la réponse d'émission : on lit le statut
    return DemandeRetrait.objects.get(pk=demande_id)


def _enregistrer_refus(tentative_id, detail):
    t = TentativeVirement.objects.get(pk=tentative_id)
    with transaction.atomic():
        demande, _a, comptes = _verrouiller(t.demande_id)
        TentativeVirement.objects.filter(pk=t.pk).update(
            etat=EtatTentative.REFUSEE, erreur=_texte(detail, 200), fin_le=timezone.now()
        )
        if demande.statut == R.SOUMIS:
            _liberer(demande, comptes, R.ECHEC, motif="Refus du prestataire avant toute opération")


def _enregistrer_incertitude(tentative_id, detail):
    t = TentativeVirement.objects.get(pk=tentative_id)
    with transaction.atomic():
        demande, _a, _c = _verrouiller(t.demande_id)
        TentativeVirement.objects.filter(pk=t.pk, etat=EtatTentative.EN_COURS).update(
            etat=EtatTentative.INCERTAINE, erreur=_texte(detail, 200)
        )
        if demande.statut in (R.SOUMIS, R.EN_ATTENTE):
            _passer(demande, R.INCERTAIN, motif="Issue inconnue : fonds conservés")
        ouvrir_incident(demande, TypeIncident.INCERTITUDE, "Issue d'émission inconnue (aucune ré-émission)")


def ouvrir_incident(demande, type_, detail):
    detail = _texte(detail, 200)
    existant = IncidentRetrait.objects.filter(demande=demande, type=type_, detail=detail, clos_le__isnull=True).first()
    if existant:
        return existant
    incident = IncidentRetrait.objects.create(demande=demande, type=type_, detail=detail)
    journaliser(
        AuditEvent.Action.COMMISSION,
        acteur_libelle="système",
        cible=incident,
        operation="retrait_incident",
        type_incident=type_,
    )
    return incident


# --- Lecture du statut, application d'un statut authentifié ----------------------------------------


def _derniere_tentative(demande):
    return demande.tentatives.exclude(etat=EtatTentative.REFUSEE).order_by("-rang").first()


def rafraichir(demande_id):
    """Interroge le prestataire par la référence marchande et applique le statut LU (jamais un statut annoncé seul)."""
    demande = DemandeRetrait.objects.get(pk=demande_id)
    t = _derniere_tentative(demande)
    if t is None or demande.statut not in (R.EN_ATTENTE, R.INCERTAIN, R.SOUMIS):
        return demande.statut
    try:
        lu = adaptateurs.adaptateur().consulter(cle=t.cle)
    except Exception:  # noqa: BLE001 — lecture impossible : rien ne change, nouvelle tentative plus tard
        journal.warning("lecture de statut impossible pour %s", demande.reference)
        return demande.statut
    return appliquer_statut(demande_id, lu, tentative_cle=t.cle)


def appliquer_statut(demande_id, lu, *, tentative_cle):
    """Applique un statut LU chez le prestataire. Concordance exigée (référence, montant net, devise XAF)."""
    with transaction.atomic():
        demande, _affilie, comptes = _verrouiller(demande_id)
        if lu.statut is None:  # introuvable : ne prouve PAS la non-exécution
            if demande.statut == R.EN_ATTENTE:
                _passer(demande, R.INCERTAIN, motif="Opération introuvable chez le prestataire")
            ouvrir_incident(demande, TypeIncident.INCERTITUDE, "Opération introuvable chez le prestataire")
            return demande.statut
        if lu.reference_marchande != tentative_cle:  # une référence absente ou différente n'est jamais concordante
            ouvrir_incident(demande, TypeIncident.ECART, "Référence marchande discordante")
            return demande.statut
        if demande.statut in ETATS_FINAUX:
            # Événement tardif ou contradictoire sur un retrait CLOS : aucun mouvement, incident pour décision humaine.
            acceptables = {
                R.REUSSI: {adaptateurs.REUSSI},
                R.ECHEC: {adaptateurs.ECHOUE, adaptateurs.ANNULE},
            }.get(demande.statut, set())
            if (
                demande.statut == R.ECHEC
                and lu.statut == adaptateurs.REUSSI
                and lu.devise == demande.devise
                and lu.montant == demande.montant_net
                and _deja_regularise(demande)
            ):
                return demande.statut  # succès tardif déjà constaté et régularisé à quatre yeux : rien de nouveau
            if (
                lu.statut == adaptateurs.REUSSI
                and demande.statut == R.REUSSI
                and (lu.devise != demande.devise or lu.montant != demande.montant_net)
            ):
                ouvrir_incident(demande, TypeIncident.ECART, "Montant ou devise discordant sur un retrait réussi")
            elif lu.statut not in acceptables:
                ouvrir_incident(
                    demande, TypeIncident.CONTRADICTOIRE, f"Statut lu « {lu.statut} » sur retrait {demande.statut}"
                )
            return demande.statut
        if lu.statut == adaptateurs.EN_ATTENTE:
            if demande.statut == R.INCERTAIN:
                _passer(demande, R.EN_ATTENTE, motif="Opération retrouvée en attente")
            return demande.statut
        if lu.statut == adaptateurs.REUSSI:
            if lu.devise != demande.devise or lu.montant != demande.montant_net:
                if demande.statut != R.INCERTAIN:
                    _passer(demande, R.INCERTAIN, motif="Montant ou devise discordant : fonds conservés")
                ouvrir_incident(
                    demande,
                    TypeIncident.ECART,
                    f"Montant rapporté {lu.montant} {lu.devise} ≠ {demande.montant_net} XAF",
                )
                return demande.statut
            _regler(demande, comptes, motif="Succès vérifié auprès du prestataire")
            return demande.statut
        if lu.statut in (adaptateurs.ECHOUE, adaptateurs.ANNULE):
            _liberer(demande, comptes, R.ECHEC, motif=f"Échec définitif ({lu.statut}) lu chez le prestataire")
            return demande.statut
        ouvrir_incident(demande, TypeIncident.CONTRADICTOIRE, f"Statut inattendu « {lu.statut} »")
        return demande.statut


def traiter_callback(corps: bytes, entetes, *, adaptateur=None):
    """Callback authentifié : taille bornée, signature, horodatage (anti-rejeu), déduplication persistante, puis LECTURE
    serveur du statut. Retourne un code (jamais de détail interne) : ok, doublon, taille, signature, inconnu,
    invalide."""
    adaptateur = adaptateur or adaptateurs.adaptateur()
    if len(corps) > adaptateurs.TAILLE_MAX_NOTIFICATION:
        return "taille"
    if not adaptateur.verifier_signature(corps, entetes):
        journal.warning("callback de décaissement non authentifié ou hors fenêtre")
        return "signature"
    try:
        n = adaptateur.lire_notification(corps)
    except (ValueError, KeyError, TypeError):
        return "invalide"
    try:
        with transaction.atomic():
            evenement = EvenementRecu.objects.create(
                fournisseur=adaptateur.nom,
                cle_dedup=n.cle_dedup,
                reference_marchande=n.reference_marchande,
                type="statut",
                statut_annonce=n.statut,
                montant=n.montant,
                devise=n.devise,
            )
    except IntegrityError:
        return "doublon"
    tentative = TentativeVirement.objects.filter(cle=n.reference_marchande).select_related("demande").first()
    if tentative is None:
        EvenementRecu.objects.filter(pk=evenement.pk).update(traite_le=timezone.now(), resultat="inconnu")
        return "inconnu"
    # L'annonce n'est qu'un déclencheur : le statut appliqué est celui que le serveur LIT chez le prestataire.
    lu = adaptateur.consulter(cle=tentative.cle)
    if lu.statut is not None and lu.statut != n.statut:
        with transaction.atomic():
            demande, _a, _c = _verrouiller(tentative.demande_id)
            ouvrir_incident(demande, TypeIncident.CONTRADICTOIRE, f"Annonce « {n.statut} » ≠ lecture « {lu.statut} »")
    resultat = appliquer_statut(tentative.demande_id, lu, tentative_cle=tentative.cle)
    EvenementRecu.objects.filter(pk=evenement.pk).update(traite_le=timezone.now(), resultat=str(resultat))
    return "ok"


def reprendre_orphelines(*, maintenant=None):
    """Émissions « en cours » sans réponse enregistrée (crash après l'écriture de l'outbox) : issue INCONNUE, fonds
    conservés, incident ouvert. Jamais de ré-émission automatique."""
    maintenant = maintenant or timezone.now()
    seuil = maintenant - timedelta(minutes=ParametresRetrait.courants().delai_incertitude_minutes)
    n = 0
    for t in TentativeVirement.objects.filter(etat=EtatTentative.EN_COURS, cree_le__lt=seuil):
        _enregistrer_incertitude(t.pk, "Émission sans réponse enregistrée")
        n += 1
    return n


def interroger_en_cours(*, limite=200):
    """Interroge le prestataire pour les retraits en attente ou incertains (lecture seule côté prestataire)."""
    n = 0
    for d in DemandeRetrait.objects.filter(statut__in=[R.EN_ATTENTE, R.INCERTAIN]).order_by("maj_le", "pk")[:limite]:
        rafraichir(d.pk)
        DemandeRetrait.objects.filter(pk=d.pk).update(maj_le=timezone.now())  # tour de rôle : les plus anciens d'abord
        n += 1
    return n


# --- Incidents : résolution à quatre yeux ----------------------------------------------------------


def proposer_resolution(incident_id, *, acteur, issue, preuve):
    _exiger(acteur, PERM_INCIDENTS)
    preuve = _texte(preuve, 200)
    if issue not in ("verse", "non_execute", "classe", "regularise") or len(preuve) < 10:
        raise CommissionRefusee("preuve", _("Issue et référence de preuve (10 caractères minimum) obligatoires."))
    if issue == "regularise":
        # Lecture chez le prestataire AVANT toute transaction (jamais d'appel externe sous verrou) ;
        # l'état est revérifié sous verrou ci-dessous.
        i0 = IncidentRetrait.objects.select_related("demande").filter(pk=incident_id).first()
        if i0 is None or i0.demande is None or i0.demande.statut != R.ECHEC:
            raise CommissionRefusee("etat", _("Seul un échec définitif se régularise par un succès tardif."))
        _succes_tardif_prouve(i0.demande)
    with transaction.atomic():
        i = IncidentRetrait.objects.select_for_update().get(pk=incident_id)
        if i.clos_le or i.demande is None:
            raise CommissionRefusee("etat", _("Cet incident ne peut pas être résolu ainsi."))
        ouvert = i.demande.statut in (R.INCERTAIN, R.EN_ATTENTE, R.SOUMIS)
        # « classé » = retrait déjà clos : aucun mouvement. « régularisé » = succès TARDIF prouvé sur un échec : voir
        # `_succes_tardif_prouve` ; les fonds ne bougent qu'à la validation par une autre personne.
        if (issue in ("classe", "regularise")) == ouvert:
            raise CommissionRefusee("etat", _("Cette issue ne convient pas à l'état du retrait."))
        if issue == "regularise":
            if i.demande.statut != R.ECHEC:
                raise CommissionRefusee("etat", _("Seul un échec définitif se régularise par un succès tardif."))
        if i.issue_proposee:
            raise CommissionRefusee(
                "deja", _("Une résolution est déjà proposée : elle doit être validée ou l'incident repris.")
            )
        if _meme_personne(acteur, i.demande.affilie):
            raise CommissionRefusee("separation", _("Conflit d'intérêts : une autre personne doit décider."))
        i.issue_proposee, i.preuve, i.proposee_par, i.proposee_le = issue, preuve, acteur, timezone.now()
        i.save(update_fields=["issue_proposee", "preuve", "proposee_par", "proposee_le"])
    return i


def refuser_resolution(incident_id, *, acteur, motif):
    """Retire une proposition de résolution (par son auteur) ou la refuse (par une autre personne), motif et audit
    obligatoires : l'incident reste ouvert, l'affilié reste bloqué, mais la proposition n'est plus figée."""
    _exiger(acteur, PERM_INCIDENTS)
    motif = _texte(motif, 200)
    if len(motif) < 10:
        raise CommissionRefusee("motif", _("Motif obligatoire (10 caractères minimum)."))
    with transaction.atomic():
        i = IncidentRetrait.objects.select_for_update().get(pk=incident_id)
        if i.clos_le or not i.issue_proposee:
            raise CommissionRefusee("etat", _("Aucune proposition à refuser."))
        journaliser(
            AuditEvent.Action.COMMISSION,
            acteur=acteur,
            cible=i,
            operation="resolution_refusee",
            issue=i.issue_proposee,
            motif=motif,
        )
        i.issue_proposee, i.preuve, i.proposee_par, i.proposee_le = "", "", None, None
        i.save(update_fields=["issue_proposee", "preuve", "proposee_par", "proposee_le"])
    return i


def version_proposition(incident):
    """Empreinte de la proposition affichée : la validation doit porter celle que la personne a lue."""
    return f"{incident.issue_proposee}:{incident.proposee_le.timestamp() if incident.proposee_le else 0}"


def valider_resolution(incident_id, *, acteur, version=None):
    _exiger(acteur, PERM_INCIDENTS)
    avant = IncidentRetrait.objects.select_related("demande").filter(pk=incident_id).first()
    if avant is not None and avant.issue_proposee == "regularise" and avant.demande is not None:
        _succes_tardif_prouve(avant.demande)  # preuve RELUE hors de toute transaction, juste avant de verrouiller
    with transaction.atomic():
        i0 = IncidentRetrait.objects.select_related("demande").get(pk=incident_id)
        if i0.demande_id is None:
            raise CommissionRefusee("etat", _("Incident sans retrait : rien à résoudre ainsi."))
        demande, affilie, comptes = _verrouiller(i0.demande_id)
        i = IncidentRetrait.objects.select_for_update().get(pk=incident_id)
        if i.clos_le or not i.issue_proposee:
            raise CommissionRefusee("etat", _("Aucune résolution à valider."))
        if version is not None and version != version_proposition(i):
            raise CommissionRefusee("version", _("La proposition a changé depuis son affichage : relisez-la."))
        if _meme_agent(acteur, i.proposee_par_id):
            raise CommissionRefusee("separation", _("Quatre yeux : une autre personne valide la résolution."))
        if _meme_personne(acteur, affilie):
            raise CommissionRefusee("separation", _("Conflit d'intérêts : une autre personne doit décider."))
        if i.issue_proposee == "classe":
            pass  # retrait clos : l'incident est clos après décision à quatre yeux, sans mouvement de fonds
        elif i.issue_proposee == "regularise":
            if demande.statut != R.ECHEC:
                raise CommissionRefusee("etat", _("Seul un échec définitif se régularise par un succès tardif."))
            _regulariser(demande, comptes, acteur=acteur, motif=f"Succès tardif régularisé : {i.preuve}")
        elif demande.statut not in (R.INCERTAIN, R.EN_ATTENTE, R.SOUMIS):
            raise CommissionRefusee("etat", _("La demande n'est plus en attente d'issue."))
        elif i.issue_proposee == "verse":
            if demande.statut == R.SOUMIS:
                _passer(demande, R.EN_ATTENTE, motif="Résolution manuelle")
            _regler(demande, comptes, acteur=acteur, motif=f"Réglé sur preuve manuelle : {i.preuve}")
        else:
            if demande.statut == R.SOUMIS:
                _passer(demande, R.EN_ATTENTE, motif="Résolution manuelle")
            _liberer(demande, comptes, R.ECHEC, acteur=acteur, motif=f"Non exécuté, preuve : {i.preuve}")
        i.clos_par, i.clos_le, i.motif_cloture = acteur, timezone.now(), "Résolution validée à quatre yeux"
        i.save(update_fields=["clos_par", "clos_le", "motif_cloture"])
    return i


# --- Hypothèses configurables, versionnées et auditées (jamais rétroactives) ---------------------------------------


CHAMPS_PARAMETRES = (
    "frais_fixe",
    "frais_pour_dix_mille",
    "montant_minimum",
    "montant_maximum",
    "plafond_journalier",
    "delai_beneficiaire_heures",
    "delai_incertitude_minutes",
    "jours_reserve_ancienne",
)


# Bornes de sécurité : aucun garde-fou (délais de bénéficiaire et d'incertitude) ne peut être supprimé par un réglage.
BORNES_PARAMETRES = {
    "frais_fixe": (0, 100000),
    "frais_pour_dix_mille": (0, 3000),
    "montant_minimum": (1, 10**9),
    "montant_maximum": (1, 10**9),
    "plafond_journalier": (1, 10**9),
    "delai_beneficiaire_heures": (1, 720),
    "delai_incertitude_minutes": (5, 1440),
    "jours_reserve_ancienne": (1, 365),
}


def _valider_parametres(valeurs, courant):
    inconnus = set(valeurs) - set(CHAMPS_PARAMETRES)
    if inconnus or not valeurs:
        raise CommissionRefusee("champ", _("Paramètre inconnu ou absent."))
    for nom, v in valeurs.items():
        bas, haut = BORNES_PARAMETRES[nom]
        if isinstance(v, bool) or not isinstance(v, int) or not bas <= v <= haut:
            raise CommissionRefusee(nom, _("Valeur entière entre %(a)s et %(b)s attendue.") % {"a": bas, "b": haut})
    merged = {k: valeurs.get(k, getattr(courant, k)) for k in CHAMPS_PARAMETRES}
    if merged["frais_pour_dix_mille"] > 3000 or merged["montant_minimum"] <= merged["frais_fixe"]:
        raise CommissionRefusee("incoherent", _("Frais supérieurs à 30 % ou minimum inférieur aux frais fixes."))
    if (
        merged["montant_minimum"] > merged["montant_maximum"]
        or merged["montant_maximum"] > merged["plafond_journalier"]
    ):
        raise CommissionRefusee("incoherent", _("Minimum ≤ maximum par retrait ≤ plafond journalier."))


def expirer_propositions(maintenant=None):
    limite = (maintenant or timezone.now()) - ledger.delai_expiration()
    n = 0
    for pk in list(
        PropositionParametres.objects.filter(statut="demandee", demandee_le__lt=limite).values_list("pk", flat=True)
    ):
        with transaction.atomic():
            prop = PropositionParametres.objects.select_for_update().get(pk=pk)
            if prop.statut != "demandee":
                continue
            prop.statut = "expiree"
            prop.save(update_fields=["statut"])
            journaliser(AuditEvent.Action.COMMISSION, cible=prop, operation="retrait_parametres_expire")
            n += 1
    return n


def proposer_parametres(*, acteur, motif, **valeurs):
    """Proposition d'une nouvelle VERSION des hypothèses (Finance ou Direction). Elle ne change rien tant qu'une AUTRE
    personne (Direction) ne l'a pas approuvée."""
    if acteur is None or not (acteur.has_perm(PERM_REVOIR) or acteur.has_perm(PERM_APPROUVER)):
        raise CommissionRefusee("permission", _("Action non autorisée pour votre rôle."))
    ledger._identite(acteur)
    motif = _texte(motif, 200)
    if len(motif) < 15:
        raise CommissionRefusee("motif", _("Motif obligatoire (15 caractères minimum)."))
    courant = ParametresRetrait.courants()
    _valider_parametres(valeurs, courant)
    expirer_propositions()
    try:
        with transaction.atomic():
            prop = PropositionParametres.objects.create(
                valeurs=valeurs, version_vue=courant.version, motif=motif, demandee_par=acteur
            )
    except IntegrityError:
        raise CommissionRefusee("attente", _("Une proposition attend déjà une décision.")) from None
    journaliser(
        AuditEvent.Action.COMMISSION, acteur=acteur, cible=prop, operation="retrait_parametres_propose", valeurs=valeurs
    )
    return prop


def decider_parametres(proposition_id, *, acteur, approuver, motif=""):
    """Décision par une AUTRE personne : approuvée, la proposition devient la version suivante (jamais rétroactive : les
    demandes existantes gardent leurs frais et leur version) ; périmée ou sur des paramètres changés : refusée."""
    _exiger(acteur, PERM_APPROUVER)
    motif = _texte(motif, 200)
    if not approuver and len(motif) < 10:
        raise CommissionRefusee("motif", _("Motif de refus obligatoire (10 caractères minimum)."))
    expirer_propositions()
    with transaction.atomic():
        prop = PropositionParametres.objects.select_for_update().get(pk=proposition_id)
        if prop.statut == "expiree":
            raise CommissionRefusee("expiree", _("Proposition expirée : en déposer une nouvelle."))
        if prop.statut != "demandee":
            raise CommissionRefusee("etat", _("Proposition déjà décidée."))
        if _meme_agent(acteur, prop.demandee_par_id):
            raise CommissionRefusee("separation", _("Quatre yeux : le demandeur ne décide pas."))
        if approuver:
            p = ParametresRetrait.objects.select_for_update().get(pk=ParametresRetrait.courants().pk)
            if p.version != prop.version_vue:
                raise CommissionRefusee("version", _("Les paramètres ont changé depuis la proposition : la refaire."))
            _valider_parametres(prop.valeurs, p)
            avant = {k: getattr(p, k) for k in prop.valeurs}
            for k, v in prop.valeurs.items():
                setattr(p, k, v)
            p.version += 1
            p.save()
            journaliser(
                AuditEvent.Action.COMMISSION,
                acteur=acteur,
                cible=p,
                operation="retrait_parametres",
                version=p.version,
                avant=avant,
                apres=prop.valeurs,
                motif=prop.motif,
            )
        prop.statut = "approuvee" if approuver else "refusee"
        prop.decidee_par, prop.decidee_le, prop.motif_decision = acteur, timezone.now(), motif
        prop.save(update_fields=["statut", "decidee_par", "decidee_le", "motif_decision"])
        journaliser(
            AuditEvent.Action.COMMISSION,
            acteur=acteur,
            cible=prop,
            operation="retrait_parametres_approuve" if approuver else "retrait_parametres_refuse",
        )
    return prop


def proposition_en_attente():
    limite = timezone.now() - ledger.delai_expiration()
    return PropositionParametres.objects.filter(statut="demandee", demandee_le__gte=limite).first()
