"""Cycle de vie des abonnements à renouvellement manuel (D05).

Principes : le stock se réserve seulement quand l'échéance devient une commande (réservation transactionnelle
existante, expiration et libération en cas d'échec) ; le client paie lui-même ; rien n'est jamais prélevé seul.
"""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Prefetch
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _l

from catalog.models import Nature, marche_actif
from core import verrous
from operations.models import AuditEvent, journaliser
from operations.outbox import mettre_en_file
from orders import apres_vente
from orders import services as commandes
from orders.models import Commande

from .models import Abonnement, Echeance, StatutAbonnement, ajouter_mois


class AbonnementRefuse(Exception):
    """Refus métier sans effet de bord (message affichable)."""


def variante_de(formule):
    variante = formule.box.variantes.filter(actif=True).order_by("ordre", "id").first()
    if variante is None:
        raise AbonnementRefuse(_l("Cette Box n'est plus proposée."))
    return variante


def verifier_formule(formule, selection=()):
    box = formule.box
    if not formule.actif or box.nature != Nature.BOX or box.statut != "publie":
        raise AbonnementRefuse(_l("Cette formule n'est plus proposée."))
    variante = variante_de(formule)
    try:
        commandes.besoins_de(variante, 1, selection)
    except commandes.CommandeRefusee as refus:
        raise AbonnementRefuse(refus.message) from refus
    return variante


def _numero_suivant(abonnement):
    dernier = abonnement.echeances.order_by("-numero").first()
    return (dernier.numero + 1) if dernier else 1


@transaction.atomic
def generer_commande(echeance, *, fournisseur=None):
    """Transforme l'échéance en commande payable (réserve le stock). Lève AbonnementRefuse en cas de refus."""
    # La ligne de l'échéance est verrouillée : deux demandes simultanées obtiennent la même commande à payer.
    # Lue après le verrou, sans jointure : PostgreSQL ne relirait pas la commande jointe écrite entre-temps.
    echeance.commande = Echeance.objects.select_for_update().get(pk=echeance.pk).commande
    abonnement = echeance.abonnement
    if not abonnement.ouvert or abonnement.statut == StatutAbonnement.SUSPENDU:
        raise AbonnementRefuse(_l("Cet abonnement n'est pas actif."))
    existante = echeance.commande
    if (
        existante is not None
        and existante.statut_paiement in ("en_attente", "a_verifier", "paye")
        and not existante.annulee_le
    ):
        return existante
    variante = verifier_formule(abonnement.formule, abonnement.selection)
    marche = marche_actif()
    try:
        commande = commandes.creer_commande(
            marche,
            [commandes.LigneDemandee(variante.sku, 1, None, tuple(abonnement.selection), abonnement.personnalisation)],
            commandes.Coordonnees(
                abonnement.nom,
                abonnement.telephone,
                abonnement.client.email,
                abonnement.zone.slug,
                abonnement.quartier,
                abonnement.repere,
            ),
            abonnement.operateur,
            "web",
            fournisseur=fournisseur or settings.NEVARYS_PAIEMENT_ADAPTATEUR,
            cgv=True,
        )
    except commandes.CommandeRefusee as refus:
        raise AbonnementRefuse(refus.message) from refus
    Commande.objects.filter(pk=commande.pk).update(client=abonnement.client)
    commande.client = abonnement.client
    echeance.commande = commande
    echeance.save(update_fields=["commande"])
    commandes.evenement(
        commande, "abonnement", _l("Échéance %(n)d de l'abonnement %(a)d") % {"n": echeance.numero, "a": abonnement.pk}
    )
    return commande


@transaction.atomic
def souscrire(client, formule, selection, personnalisation, adresse, operateur):
    """Crée l'abonnement (en attente) et sa première échéance, immédiate.

    `adresse` : dict nom, telephone, zone, quartier, repere."""
    # Deux souscriptions simultanées à la même Box ne passent jamais toutes les deux le contrôle de doublon.
    verrous.verrouiller("abonnement", f"{client.pk}:{formule.box_id}")
    if not client.verifie:
        raise AbonnementRefuse(_l("Confirmez votre adresse e-mail avant de vous abonner."))
    verifier_formule(formule, selection)
    marche = marche_actif()
    if operateur not in marche.operateurs:
        raise AbonnementRefuse(_l("Choisissez MTN MoMo ou Orange Money."))
    if (
        Abonnement.objects.filter(client=client, formule__box=formule.box)
        .exclude(statut=StatutAbonnement.RESILIE)
        .exists()
    ):
        raise AbonnementRefuse(_l("Vous avez déjà un abonnement à cette Box."))
    abonnement = Abonnement.objects.create(
        client=client,
        formule=formule,
        selection=list(dict.fromkeys(selection or ())),
        personnalisation=commandes.nettoyer_personnalisation(personnalisation),
        operateur=operateur,
        **adresse,
    )
    echeance = Echeance.objects.create(abonnement=abonnement, numero=1, date_echeance=timezone.localdate())
    generer_commande(echeance)
    journaliser(AuditEvent.Action.ABONNEMENT, acteur_libelle="client", cible=abonnement, operation="souscription")
    return abonnement, echeance


# --- Synchronisation avec les paiements --------------------------------------------------------------------


def _vient_d_etre_payee(echeance):
    return echeance.payee_le is None and echeance.statut == "payee"


def _premier_paiement_perdu(abonnement, echeance):
    return (
        echeance.numero == 1
        and abonnement.statut == StatutAbonnement.EN_ATTENTE
        and echeance.statut in ("impayee", "annulee")
    )


def liste_synchronisee(client):
    """Les abonnements du client, à jour, en un nombre constant de requêtes (R-150).

    `synchroniser` (verrous et écritures) n'est appelé que pour ceux dont un paiement a changé l'état."""
    echeances = Prefetch("echeances", queryset=Echeance.objects.select_related("commande"))
    requete = (
        Abonnement.objects.filter(client=client).select_related("formule__box", "zone").prefetch_related(echeances)
    )
    liste = list(requete)
    a_traiter = [
        a for a in liste if any(_vient_d_etre_payee(e) or _premier_paiement_perdu(a, e) for e in a.echeances.all())
    ]
    for abonnement in a_traiter:
        synchroniser(abonnement)
    return list(requete.all()) if a_traiter else liste


@transaction.atomic
def synchroniser(abonnement):
    """Fait avancer l'abonnement d'après l'état réel des commandes. Idempotent."""
    abonnement = Abonnement.objects.select_for_update().get(pk=abonnement.pk)
    for echeance in abonnement.echeances.select_for_update(of=("self",)).select_related("commande").order_by("numero"):
        if _vient_d_etre_payee(echeance):
            echeance.payee_le = timezone.now()
            echeance.save(update_fields=["payee_le"])
            if abonnement.statut == StatutAbonnement.EN_ATTENTE:
                abonnement.statut = StatutAbonnement.ACTIF
            if abonnement.statut == StatutAbonnement.ACTIF:
                prochaine = ajouter_mois(echeance.date_echeance, abonnement.formule.mois)
                while prochaine <= timezone.localdate():  # échéance payée en retard : on repart de la période suivante
                    prochaine = ajouter_mois(prochaine, abonnement.formule.mois)
                abonnement.prochaine_echeance = prochaine
                if not abonnement.echeances.filter(numero__gt=echeance.numero).exists():
                    Echeance.objects.create(
                        abonnement=abonnement, numero=_numero_suivant(abonnement), date_echeance=prochaine
                    )
                mettre_en_file(
                    "abonnement_paye",
                    f"abonnement-paye:{echeance.pk}",
                    abonnement.client.email,
                    abonnement=abonnement.pk,
                    echeance=echeance.pk,
                )
        elif _premier_paiement_perdu(abonnement, echeance):
            abonnement.statut, abonnement.resilie_le = StatutAbonnement.RESILIE, timezone.now()
            abonnement.motif_fin = "Premier paiement non abouti"
    abonnement.save()
    return abonnement


# --- Actions du client ---------------------------------------------------------------------------------------


def _annuler_echeances_ouvertes(abonnement):
    for echeance in abonnement.echeances.select_related("commande"):
        if echeance.payee_le is not None or echeance.annulee_le is not None or echeance.statut == "payee":
            continue
        c = echeance.commande
        if c is not None and c.statut_paiement in ("en_attente",) and not c.annulee_le:
            try:
                apres_vente.annuler(c, par="client", motif="Abonnement suspendu ou résilié")
            except apres_vente.ApresVenteRefuse:
                pass  # paiement déjà en cours : il suivra son cours, l'échéance reste visible
        echeance.annulee_le = timezone.now()
        echeance.save(update_fields=["annulee_le"])


@transaction.atomic
def suspendre(abonnement, motif="Suspendu à la demande du client", par="client"):
    abonnement = Abonnement.objects.select_for_update().get(pk=abonnement.pk)
    if abonnement.statut != StatutAbonnement.ACTIF:
        raise AbonnementRefuse(_l("Seul un abonnement actif peut être suspendu."))
    _annuler_echeances_ouvertes(abonnement)
    abonnement.statut, abonnement.suspendu_le, abonnement.motif_fin = (
        StatutAbonnement.SUSPENDU,
        timezone.now(),
        motif[:120],
    )
    abonnement.prochaine_echeance = None
    abonnement.save()
    journaliser(AuditEvent.Action.ABONNEMENT, acteur_libelle=par, cible=abonnement, operation="suspension")
    mettre_en_file(
        "abonnement_suspendu",
        f"abonnement-suspendu:{abonnement.pk}:{timezone.now():%Y%m%d%H%M}",
        abonnement.client.email,
        abonnement=abonnement.pk,
    )
    return abonnement


@transaction.atomic
def reprendre(abonnement):
    """Reprise : une nouvelle échéance, due aujourd'hui, que le client règle. Aucun prélèvement."""
    abonnement = Abonnement.objects.select_for_update().get(pk=abonnement.pk)
    if abonnement.statut != StatutAbonnement.SUSPENDU:
        raise AbonnementRefuse(_l("Seul un abonnement suspendu peut être repris."))
    verifier_formule(abonnement.formule, abonnement.selection)
    abonnement.statut, abonnement.suspendu_le, abonnement.motif_fin = StatutAbonnement.ACTIF, None, ""
    abonnement.prochaine_echeance = timezone.localdate()
    abonnement.save()
    echeance = Echeance.objects.create(
        abonnement=abonnement, numero=_numero_suivant(abonnement), date_echeance=timezone.localdate()
    )
    journaliser(AuditEvent.Action.ABONNEMENT, acteur_libelle="client", cible=abonnement, operation="reprise")
    return abonnement, echeance


@transaction.atomic
def resilier(abonnement, motif="Résilié à la demande du client", par="client"):
    abonnement = Abonnement.objects.select_for_update().get(pk=abonnement.pk)
    if abonnement.statut == StatutAbonnement.RESILIE:
        raise AbonnementRefuse(_l("Cet abonnement est déjà résilié."))
    _annuler_echeances_ouvertes(abonnement)
    abonnement.statut, abonnement.resilie_le, abonnement.motif_fin = (
        StatutAbonnement.RESILIE,
        timezone.now(),
        motif[:120],
    )
    abonnement.prochaine_echeance = None
    abonnement.save()
    journaliser(AuditEvent.Action.ABONNEMENT, acteur_libelle=par, cible=abonnement, operation="resiliation")
    mettre_en_file(
        "abonnement_resilie", f"abonnement-resilie:{abonnement.pk}", abonnement.client.email, abonnement=abonnement.pk
    )
    return abonnement


@transaction.atomic
def modifier(abonnement, *, selection=None, adresse=None, operateur=None, formule=None):
    """Modification pour les échéances à venir (jamais pour une commande déjà créée)."""
    abonnement = Abonnement.objects.select_for_update().get(pk=abonnement.pk)
    if not abonnement.ouvert:
        raise AbonnementRefuse(_l("Cet abonnement est résilié."))
    nouvelle_formule = formule or abonnement.formule
    if formule is not None and formule.box_id != abonnement.formule.box_id:
        raise AbonnementRefuse(_l("Formule invalide pour cette Box."))
    nouvelle_selection = list(dict.fromkeys(selection)) if selection is not None else abonnement.selection
    verifier_formule(nouvelle_formule, nouvelle_selection)
    if operateur is not None:
        if operateur not in marche_actif().operateurs:
            raise AbonnementRefuse(_l("Choisissez MTN MoMo ou Orange Money."))
        abonnement.operateur = operateur
    if adresse:
        for champ, valeur in adresse.items():
            setattr(abonnement, champ, valeur)
    abonnement.formule, abonnement.selection = nouvelle_formule, nouvelle_selection
    abonnement.save()
    journaliser(AuditEvent.Action.ABONNEMENT, acteur_libelle="client", cible=abonnement, operation="modification")
    return abonnement


def renouveler(abonnement):
    """Le client règle l'échéance en cours : retourne la commande (création si besoin)."""
    abonnement = synchroniser(abonnement)
    if abonnement.statut not in (StatutAbonnement.ACTIF, StatutAbonnement.EN_ATTENTE):
        raise AbonnementRefuse(_l("Cet abonnement n'est pas actif."))
    echeance = abonnement.echeances.filter(payee_le__isnull=True, annulee_le__isnull=True).order_by("numero").first()
    if echeance is None:
        raise AbonnementRefuse(_l("Aucune échéance à régler pour le moment."))
    if echeance.date_echeance - timedelta(days=abonnement.formule.rappel_jours) > timezone.localdate():
        raise AbonnementRefuse(
            _l("La prochaine échéance est le %(d)s : vous pourrez la régler à partir de %(j)d jours avant.")
            % {"d": echeance.date_echeance.strftime("%d/%m/%Y"), "j": abonnement.formule.rappel_jours}
        )
    return generer_commande(echeance)


# --- Tâche périodique : rappels et suspension des impayés ---------------------------------------------------------


def lien_renouvellement(abonnement):
    return settings.NEVARYS_BEAUTY_URL + reverse(
        "compte_abonnement", urlconf="nevarys.urls_beauty", args=[abonnement.pk]
    )


def cycle(aujourdhui=None):
    """Passage idempotent : synchronise, envoie les rappels dus, suspend les abonnements restés impayés."""
    aujourdhui = aujourdhui or timezone.localdate()
    bilan = {"rappels": 0, "suspensions": 0}
    for abonnement in Abonnement.objects.filter(statut__in=[StatutAbonnement.EN_ATTENTE, StatutAbonnement.ACTIF]):
        abonnement = synchroniser(abonnement)
        if abonnement.statut != StatutAbonnement.ACTIF:
            continue
        for echeance in abonnement.echeances.filter(
            payee_le__isnull=True, annulee_le__isnull=True, rappel_envoye_le__isnull=True
        ):
            if (
                echeance.date_echeance - timedelta(days=abonnement.formule.rappel_jours) <= aujourdhui
                and echeance.statut != "payee"
            ):
                mettre_en_file(
                    "abonnement_rappel",
                    f"abonnement-rappel:{echeance.pk}",
                    abonnement.client.email,
                    abonnement=abonnement.pk,
                    echeance=echeance.pk,
                )
                echeance.rappel_envoye_le = timezone.now()
                echeance.save(update_fields=["rappel_envoye_le"])
                bilan["rappels"] += 1
        limite = aujourdhui - timedelta(days=settings.NEVARYS_ABONNEMENT_GRACE_JOURS)
        en_retard = abonnement.echeances.filter(
            payee_le__isnull=True, annulee_le__isnull=True, date_echeance__lt=limite
        )
        if any(e.statut_au(aujourdhui) in ("en_retard", "impayee", "en_cours") for e in en_retard):
            try:
                suspendre(abonnement, "Échéance impayée", par="système")
                bilan["suspensions"] += 1
            except AbonnementRefuse:
                pass
    return bilan
