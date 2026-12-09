"""Parrainage en points (D08) : 200 points au parrain et 200 au filleul (valeurs de recette), à la première commande
payée ET livrée du filleul. Anti-fraude : pas d'auto-parrainage, un seul parrain par filleul, première commande
uniquement, signaux de comptes multiples (téléphone ou e-mail communs) mis en examen par la Direction, plafond annuel
par parrain, annulation au remboursement. Les récompenses sont des points D07 (lots expirables)."""

import logging
import re
import secrets

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from customers.models import Client
from operations.models import AuditEvent, journaliser
from orders.models import Commande, StatutPaiement

from .models import CodeParrainage, ParametresFidelite, Parrainage, StatutParrainage, TransactionPoints, TypeTransaction
from .services import LOTS, _absorber_dettes, _verrouiller, ajouter_mois, client_de

ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
FORMAT = re.compile(r"^[A-Z0-9]{6,12}$")


def code_de(client):
    """Code de parrainage stable du client (créé à la première demande)."""
    existant = CodeParrainage.objects.filter(client=client).first()
    if existant:
        return existant.code
    for _essai in range(20):
        code = "".join(secrets.choice(ALPHABET) for _ in range(8))
        try:
            with transaction.atomic():
                return CodeParrainage.objects.create(client=client, code=code).code
        except IntegrityError:
            existant = CodeParrainage.objects.filter(client=client).first()
            if existant:
                return existant.code
    raise RuntimeError("Impossible de générer un code de parrainage")


def code_valide(brut):
    code = (brut or "").strip().upper()
    return code if FORMAT.match(code) and CodeParrainage.objects.filter(code=code).exists() else ""


def _chiffres(telephone):
    return re.sub(r"\D", "", telephone or "")[-9:]


def rattacher(email, code):
    """À l'inscription : relie le nouveau compte à son parrain. Silencieux si le code est invalide ou refusé."""
    if not ParametresFidelite.charger().parrainage_actif:
        return None
    code = code_valide(code)
    filleul = Client.objects.filter(email__iexact=email, supprime_le__isnull=True).first()
    if not code or filleul is None:
        return None
    parrain = CodeParrainage.objects.select_related("client").get(code=code).client
    if parrain.pk == filleul.pk or parrain.supprime_le or parrain.email.lower() == filleul.email.lower():
        return None
    try:
        with transaction.atomic():
            parrainage = Parrainage.objects.create(parrain=parrain, filleul=filleul)
    except IntegrityError:  # un seul parrain par filleul
        return None
    journaliser(AuditEvent.Action.FIDELITE, cible=filleul, evenement="parrainage_cree", parrain=parrain.pk)
    return parrainage


def _signaux(parrainage, commande):
    """Indices de comptes multiples : téléphone ou e-mail de commande communs avec le parrain."""
    parrain, signaux = parrainage.parrain, []
    cible = _chiffres(commande.telephone)
    numeros = {_chiffres(parrain.telephone)}
    numeros |= {
        _chiffres(t) for t in Commande.objects.filter(email__iexact=parrain.email).values_list("telephone", flat=True)
    }
    numeros.discard("")
    if cible and cible in numeros:
        signaux.append(_("téléphone identique à celui du parrain"))
    if _chiffres(parrainage.filleul.telephone) in numeros:
        signaux.append(_("téléphone du compte identique à celui du parrain"))
    if commande.email and commande.email.lower() == parrain.email.lower():
        signaux.append(_("e-mail de commande identique à celui du parrain"))
    return list(dict.fromkeys(signaux))


def _recompenses_de_l_annee(parrain, maintenant):
    return Parrainage.objects.filter(
        parrain=parrain,
        statut=StatutParrainage.CONVERTI,
        points_parrain__gt=0,
        converti_le__gte=ajouter_mois(maintenant, -12),
    ).count()


def _lot(client, points, parrainage, motif, parametres):
    if points <= 0:
        return None
    lot = TransactionPoints.objects.create(
        client=client,
        type=TypeTransaction.PARRAINAGE,
        points=points,
        restant=points,
        expire_le=ajouter_mois(timezone.now(), parametres.validite_mois),
        parrainage=parrainage,
        motif=motif,
    )
    _absorber_dettes(client, lot)
    return lot


def _crediter(parrainage, commande, acteur=None):
    parametres = ParametresFidelite.charger()
    maintenant = timezone.now()
    plafonne = _recompenses_de_l_annee(parrainage.parrain, maintenant) >= parametres.parrainage_max_an
    pts_parrain = 0 if plafonne else parametres.points_parrain
    parrain, filleul = _verrouiller(parrainage.parrain), _verrouiller(parrainage.filleul)
    _lot(filleul, parametres.points_filleul, parrainage, _("Bienvenue : première commande livrée"), parametres)
    _lot(parrain, pts_parrain, parrainage, _("Parrainage : première commande de votre filleul"), parametres)
    parrainage.statut = StatutParrainage.CONVERTI
    parrainage.commande = commande
    parrainage.points_filleul, parrainage.points_parrain = parametres.points_filleul, pts_parrain
    parrainage.plafond_atteint = plafonne
    parrainage.converti_le = maintenant
    if acteur:
        parrainage.decide_par = acteur
    parrainage.save()
    journaliser(
        AuditEvent.Action.FIDELITE,
        acteur=acteur,
        cible=parrainage.filleul,
        evenement="parrainage_converti",
        parrain=pts_parrain,
        filleul=parametres.points_filleul,
        plafond=plafonne,
    )


@transaction.atomic
def convertir(commande):
    """À la livraison de la commande du filleul. Idempotent."""
    parametres = ParametresFidelite.charger()
    if not (parametres.actif and parametres.parrainage_actif):
        return None
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    if (
        commande.numerique
        or commande.statut_paiement != StatutPaiement.PAYE
        or commande.annulee_le
        or not commande.livree_le
    ):
        return None
    filleul = client_de(commande)
    if filleul is None:
        return None
    parrainage = (
        Parrainage.objects.select_for_update()
        .select_related("parrain", "filleul")
        .filter(filleul=filleul, statut=StatutParrainage.EN_ATTENTE)
        .first()
    )
    if parrainage is None:
        return None
    from affiliation import attribution as attribution_affilie

    if not attribution_affilie.parrainage_cumulable(commande):
        # LOT 04 (DEC-233) : l'affiliation commerciale est prioritaire ; pas de cumul de rémunération. Le rattachement
        # de parrainage et son historique sont conservés tels quels ; seule la récompense n'est pas créditée.
        from affiliation.models import TypeAnomalie

        try:  # trace isolée : une erreur d'affiliation ne doit pas annuler l'enregistrement de la livraison
            with transaction.atomic():
                attribution_affilie._anomalie(
                    TypeAnomalie.PARRAINAGE_NON_CUMULE, code=commande.reference[:12], note=commande.reference
                )  # une seule trace par commande et par jour (la clé de limite contient la référence)
        except Exception:  # noqa: BLE001
            logging.getLogger("nevarys.affiliation").exception("parrainage : anomalie de non-cumul non enregistrée")
        return None
    avant = (
        Commande.objects.filter(email__iexact=filleul.email, statut_paiement=StatutPaiement.PAYE)
        .exclude(pk=commande.pk)
        .filter(paye_le__lt=parrainage.cree_le)
        .exists()
    )
    if avant:
        parrainage.statut, parrainage.motif = (
            StatutParrainage.REFUSE,
            _("Le filleul avait déjà acheté avant son inscription."),
        )
        parrainage.save()
        return parrainage
    signaux = _signaux(parrainage, commande)
    if signaux:
        parrainage.statut, parrainage.commande = StatutParrainage.SUSPECT, commande
        parrainage.motif = ("; ".join(str(s) for s in signaux))[:200]
        parrainage.save()
        journaliser(AuditEvent.Action.FIDELITE, cible=filleul, evenement="parrainage_suspect", signaux=parrainage.motif)
        return parrainage
    _crediter(parrainage, commande)
    return parrainage


@transaction.atomic
def decider(parrainage, accepter, acteur, motif=""):
    """Décision de la Direction sur un parrainage « à examiner »."""
    parrainage = Parrainage.objects.select_for_update().select_related("parrain", "filleul").get(pk=parrainage.pk)
    if parrainage.statut != StatutParrainage.SUSPECT:
        return parrainage
    if accepter:
        _crediter(parrainage, parrainage.commande, acteur=acteur)
    else:
        parrainage.statut, parrainage.motif, parrainage.decide_par = (
            StatutParrainage.REFUSE,
            (motif or _("Refusé"))[:200],
            acteur,
        )
        parrainage.save()
        journaliser(AuditEvent.Action.FIDELITE, acteur=acteur, cible=parrainage.filleul, evenement="parrainage_refuse")
    return parrainage


def _prelever(client, points, parrainage, motif):
    """Retire `points` des lots du client ; la part non couvrie devient une dette absorbée par les gains suivants."""
    if points <= 0:
        return
    reste = points
    for lot in TransactionPoints.objects.filter(
        client=client, type__in=LOTS, restant__gt=0, expire_le__gt=timezone.now()
    ).order_by("-expire_le", "-id"):
        part = min(lot.restant, reste)
        lot.restant -= part
        lot.save(update_fields=["restant"])
        reste -= part
        if not reste:
            break
    TransactionPoints.objects.create(
        client=client,
        type=TypeTransaction.RETRAIT,
        points=-points,
        dette=reste,
        parrainage=parrainage,
        motif=motif[:200],
    )


@transaction.atomic
def annuler_si_rembourse(commande):
    """Remboursement intégral de la commande qui a déclenché la récompense : les deux récompenses sont retirées."""
    from payments import services as paiements

    parrainage = (
        Parrainage.objects.select_for_update()
        .select_related("parrain", "filleul")
        .filter(commande=commande, statut=StatutParrainage.CONVERTI)
        .first()
    )
    if parrainage is None:
        return None
    tentative = paiements.tentative_payee(commande)
    paye = tentative.montant if tentative else commande.total
    if paiements.montant_rembourse(commande) < paye:
        return None
    motif = _("Parrainage annulé : commande %(r)s remboursée") % {"r": commande.reference}
    _prelever(_verrouiller(parrainage.filleul), parrainage.points_filleul, parrainage, motif)
    _prelever(_verrouiller(parrainage.parrain), parrainage.points_parrain, parrainage, motif)
    parrainage.statut, parrainage.motif = StatutParrainage.ANNULE, motif[:200]
    parrainage.save()
    journaliser(AuditEvent.Action.FIDELITE, cible=parrainage.filleul, evenement="parrainage_annule")
    return parrainage


def resume(client, maintenant=None):
    maintenant = maintenant or timezone.now()
    parametres = ParametresFidelite.charger()
    liste = Parrainage.objects.filter(parrain=client)
    convertis = liste.filter(statut=StatutParrainage.CONVERTI)
    utilisees = _recompenses_de_l_annee(client, maintenant)
    return {
        "invites": liste.count(),
        "convertis": convertis.count(),
        "en_attente": liste.filter(statut=StatutParrainage.EN_ATTENTE).count(),
        "points_gagnes": sum(p.points_parrain for p in convertis),
        "recompenses_annee": utilisees,
        "restantes": max(0, parametres.parrainage_max_an - utilisees),
    }
