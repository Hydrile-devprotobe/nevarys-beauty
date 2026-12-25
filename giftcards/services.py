"""Cartes cadeaux (D09) : achat numérique, activation au paiement vérifié, utilisation partielle sous verrou,
restitution si la commande n'aboutit pas. Aucun remboursement ni prélèvement automatique."""

import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser

from .models import (
    CarteCadeau,
    Denomination,
    MouvementCarte,
    Origine,
    StatutCarte,
    TypeMouvementCarte,
)

ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
CLAIR_JOURS = 7


class CarteRefusee(Exception):
    pass


def _ajouter_mois(date, mois):
    from loyalty.services import ajouter_mois

    return ajouter_mois(date, mois)


def normaliser(code):
    return "".join(c for c in (code or "").upper() if c.isalnum())


def empreinte(code, cle=None):
    return hmac.new((cle or settings.SECRET_KEY).encode(), normaliser(code).encode(), hashlib.sha256).hexdigest()


def generer_code():
    brut = "".join(secrets.choice(ALPHABET) for _i in range(16))
    return "-".join(brut[i : i + 4] for i in range(0, 16, 4))


def _reference():
    return "CC-" + "".join(secrets.choice(ALPHABET) for _i in range(6))


def _creer(montant, **champs):
    """Crée la carte et retourne (carte, code en clair). Le clair est conservé jusqu'à confirmation du propriétaire."""
    for _essai in range(10):
        code = generer_code()
        try:
            with transaction.atomic():
                carte = CarteCadeau.objects.create(
                    reference=_reference(),
                    empreinte=empreinte(code),
                    code_fin=normaliser(code)[-4:],
                    code_clair=code,
                    montant_initial=montant,
                    solde=montant,
                    **champs,
                )
            return carte, code
        except IntegrityError:
            continue
    raise RuntimeError("Impossible de générer une carte")


def _mouvement(carte, type_, montant, *, commande=None, motif="", acteur=None):
    return MouvementCarte.objects.create(
        carte=carte,
        type=type_,
        montant=montant,
        solde_apres=carte.solde,
        commande=commande,
        motif=motif[:200],
        acteur=acteur,
    )


def montants_proposes():
    return list(Denomination.objects.filter(actif=True).values_list("montant", flat=True))


# --- Lecture ----------------------------------------------------------------------------------------------------------


def trouver(code):
    normal = normaliser(code)
    if len(normal) != 16:
        return None
    cles = (None, *settings.NEVARYS_ANCIENNES_CLES_CARTES)  # None : la clé courante
    return CarteCadeau.objects.filter(empreinte__in=[empreinte(code, cle) for cle in cles]).first()


def utilisable(carte, maintenant=None):
    """Raison pour laquelle la carte n'est pas utilisable (chaîne vide : utilisable)."""
    maintenant = maintenant or timezone.now()
    if carte.statut == StatutCarte.EN_ATTENTE:
        return _("Cette carte n'est pas encore active.")
    if carte.statut in (StatutCarte.BLOQUEE, StatutCarte.ANNULEE):
        return _("Cette carte n'est pas utilisable.")
    if carte.statut == StatutCarte.EXPIREE or (carte.expire_le and carte.expire_le <= maintenant):
        return _("Cette carte a expiré.")
    if carte.solde <= 0:
        return _("Le solde de cette carte est épuisé.")
    return ""


def evaluer(code, a_payer):
    """Pour l'affichage du panier : (carte, montant applicable, erreur). N'écrit rien."""
    carte = trouver(code)
    if carte is None:
        return None, 0, _("Ce code de carte cadeau n'est pas valable.")
    raison = utilisable(carte)
    if raison:
        return carte, 0, raison
    return carte, min(carte.solde, max(0, a_payer)), ""


# --- Utilisation à la commande ----------------------------------------------------------------------------------------


def reserver(code, a_payer):
    """Sous la transaction de création de commande : verrouille la carte et retourne (carte, montant)."""
    carte = trouver(code)
    if carte is None:
        raise CarteRefusee(_("Ce code de carte cadeau n'est pas valable."))
    carte = CarteCadeau.objects.select_for_update().get(pk=carte.pk)
    raison = utilisable(carte)
    if raison:
        raise CarteRefusee(raison)
    return carte, min(carte.solde, max(0, a_payer))


def debiter(carte, montant, commande):
    if montant <= 0:
        return None
    carte.solde -= montant
    carte.save(update_fields=["solde"])
    return _mouvement(carte, TypeMouvementCarte.UTILISATION, -montant, commande=commande, motif=commande.reference)


def _deja_restitue(commande, carte):
    return (
        MouvementCarte.objects.filter(carte=carte, commande=commande, type=TypeMouvementCarte.RESTITUTION).aggregate(
            t=Sum("montant")
        )["t"]
        or 0
    )


def restituer(commande):
    """La commande n'aboutit pas (échec, expiration, annulation) : la part réglée par carte, **moins ce qui a déjà été
    restitué** (automatiquement ou à la main), revient sur la carte. Rejouable sans double restitution."""
    if not getattr(commande, "carte_cadeau", 0):
        return 0
    rendu = 0
    for mouvement in MouvementCarte.objects.select_for_update().filter(
        commande=commande, type=TypeMouvementCarte.UTILISATION
    ):
        carte = CarteCadeau.objects.select_for_update().get(pk=mouvement.carte_id)
        reste = -mouvement.montant - _deja_restitue(commande, carte)
        if reste <= 0:
            continue
        carte.solde = min(carte.montant_initial, carte.solde + reste)
        carte.save(update_fields=["solde"])
        _mouvement(carte, TypeMouvementCarte.RESTITUTION, reste, commande=commande, motif=commande.reference)
        rendu += reste
    return rendu


@transaction.atomic
def rembourser_sur_carte(commande, montant, acteur, motif):
    """Remboursement MANUEL de la part réglée par carte (retour, geste) : transactionnel, plafonné au montant
    réellement débité moins les restitutions déjà faites, verrouillé sur la commande et la carte, tracé.
    Aucun flux Mobile Money."""
    from orders.models import Commande

    if not (motif or "").strip():
        raise CarteRefusee(_("Le motif est obligatoire."))
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    mouvement = (
        MouvementCarte.objects.select_for_update()
        .filter(commande=commande, type=TypeMouvementCarte.UTILISATION)
        .select_related("carte")
        .first()
    )
    if mouvement is None:
        raise CarteRefusee(_("Cette commande n'a pas été réglée par carte cadeau."))
    carte = CarteCadeau.objects.select_for_update().get(pk=mouvement.carte_id)
    reste = -mouvement.montant - _deja_restitue(commande, carte)
    if montant <= 0 or montant > reste:
        raise CarteRefusee(_("Montant invalide : %(r)d FCFA au plus restent restituables sur la carte.") % {"r": reste})
    if carte.statut == StatutCarte.ANNULEE:
        raise CarteRefusee(_("Cette carte est annulée : décision manuelle de la Direction."))
    carte.solde = min(carte.montant_initial, carte.solde + montant)
    carte.save(update_fields=["solde"])
    _mouvement(carte, TypeMouvementCarte.RESTITUTION, montant, commande=commande, motif=motif, acteur=acteur)
    journaliser(
        AuditEvent.Action.CARTE_CADEAU,
        acteur=acteur,
        cible=carte,
        evenement="restitution_manuelle",
        montant=montant,
        commande=commande.reference,
    )
    return reste - montant


def restituable(commande):
    """Reste restituable sur la carte pour cette commande (0 si aucune carte)."""
    mouvement = MouvementCarte.objects.filter(commande=commande, type=TypeMouvementCarte.UTILISATION).first()
    if mouvement is None:
        return 0
    return max(0, -mouvement.montant - _deja_restitue(commande, mouvement.carte))


# --- Achat ----------------------------------------------------------------------------------------------------------


@transaction.atomic
def acheter(
    montant,
    coordonnees,
    operateur,
    *,
    client=None,
    destinataire_nom="",
    destinataire_email="",
    message="",
    cle_idempotence=None,
    empreinte_requete="",
):
    """Crée la carte (en attente) et la commande numérique payable. Retourne (commande, carte)."""
    from catalog.models import ZoneLivraison, marche_actif
    from orders import services as commandes
    from orders.models import Commande, StatutPaiement
    from payments.models import TentativePaiement

    if montant not in montants_proposes():
        raise CarteRefusee(_("Ce montant n'est pas proposé."))
    marche = marche_actif()
    nom = " ".join((coordonnees.nom or "").split())
    email = (coordonnees.email or "").strip().lower()
    telephone = commandes.telephone_e164(coordonnees.telephone, marche.code)
    erreurs = {}
    if len(nom) < 2:
        erreurs["nom"] = _("Indiquez votre nom complet.")
    if "@" not in email or "." not in email.split("@")[-1]:
        erreurs["email"] = _("Saisissez une adresse e-mail valide.")
    if not telephone:
        erreurs["telephone"] = _("Saisissez un numéro camerounais valide, par exemple 6 99 00 00 00.")
    if operateur not in marche.operateurs:
        erreurs["operateur"] = _("Choisissez MTN MoMo ou Orange Money.")
    if erreurs:
        raise CarteRefusee(erreurs)
    zone = ZoneLivraison.objects.filter(marche=marche).order_by("ordre", "pk").first()
    commande = Commande(
        reference=commandes._nouvelle_reference(),
        jeton_sel=secrets.token_hex(12),
        canal="web",
        marche=marche,
        pays=marche.code,
        devise=marche.devise,
        nom=nom,
        telephone=telephone,
        email=email,
        zone=zone,
        zone_libelle=_("Carte cadeau numérique"),
        quartier="—",
        operateur=operateur,
        sous_total=montant,
        frais_livraison=0,
        total=montant,
        numerique=True,
        cgv_acceptees_le=timezone.now(),
        politique_version=commandes.politique_version(marche),
        reservation_expire_le=timezone.now() + timedelta(minutes=settings.NEVARYS_RESERVATION_MINUTES),
        client=client,
        cle_idempotence=cle_idempotence,
        empreinte_requete=empreinte_requete,
    )
    commande.jeton_empreinte = commandes.empreinte_jeton(commandes.jeton_de(commande))
    commande.save()
    TentativePaiement.objects.create(
        commande=commande,
        reference_marchande=f"{commande.reference}-P1",
        fournisseur=settings.NEVARYS_PAIEMENT_ADAPTATEUR,
        operateur=operateur,
        montant=montant,
    )
    carte, _code = _creer(
        montant,
        origine=Origine.ACHAT,
        acheteur=client,
        acheteur_email=email,
        proprietaire=client,
        destinataire_nom=" ".join(destinataire_nom.split())[:80],
        destinataire_email=(destinataire_email or "").strip().lower()[:120],
        message=" ".join((message or "").split())[:300],
        commande=commande,
    )
    commandes.evenement(commande, "commande_creee", _("Carte cadeau %(r)s commandée") % {"r": carte.reference})
    assert commande.statut_paiement == StatutPaiement.EN_ATTENTE
    return commande, carte


def activer(commande):
    """Paiement vérifié : les cartes de la commande deviennent actives (idempotent)."""
    for carte in CarteCadeau.objects.select_for_update().filter(commande=commande, statut=StatutCarte.EN_ATTENTE):
        carte.statut = StatutCarte.ACTIVE
        carte.activee_le = timezone.now()
        carte.expire_le = _ajouter_mois(carte.activee_le, settings.NEVARYS_CARTE_VALIDITE_MOIS)
        carte.save(update_fields=["statut", "activee_le", "expire_le"])
        _mouvement(
            carte, TypeMouvementCarte.ACTIVATION, carte.montant_initial, commande=commande, motif=commande.reference
        )
        journaliser(AuditEvent.Action.CARTE_CADEAU, cible=carte, evenement="activee", commande=commande.reference)


@transaction.atomic
def annuler_si_rembourse(commande):
    """Achat remboursé : la carte est annulée si elle n'a pas été utilisée ; sinon décision manuelle de la Direction."""
    if not getattr(commande, "numerique", False):
        return None
    for carte in CarteCadeau.objects.select_for_update().filter(commande=commande, statut=StatutCarte.ACTIVE):
        if carte.solde == carte.montant_initial:
            carte.statut, carte.solde = StatutCarte.ANNULEE, 0
            carte.save(update_fields=["statut", "solde"])
            _mouvement(
                carte,
                TypeMouvementCarte.ANNULATION,
                -carte.montant_initial,
                commande=commande,
                motif=_("Achat remboursé"),
            )
        else:
            carte.statut = StatutCarte.BLOQUEE
            carte.save(update_fields=["statut"])
            journaliser(
                AuditEvent.Action.CARTE_CADEAU,
                cible=carte,
                evenement="bloquee_apres_remboursement_partiellement_utilisee",
            )


# --- Propriétaire ---------------------------------------------------------------------------------------------------


def rattacher(client, code):
    """Ajoute la carte au compte (une carte sans propriétaire, ou déjà au même compte)."""
    carte = trouver(code)
    if carte is None:
        raise CarteRefusee(_("Ce code de carte cadeau n'est pas valable."))
    with transaction.atomic():
        carte = CarteCadeau.objects.select_for_update().get(pk=carte.pk)
        if carte.proprietaire_id and carte.proprietaire_id != client.pk:
            raise CarteRefusee(_("Cette carte est déjà associée à un autre compte."))
        carte.proprietaire = client
        carte.save(update_fields=["proprietaire"])
    return carte


def confirmer_notee(carte):
    CarteCadeau.objects.filter(pk=carte.pk).update(code_clair="")


def effacer_codes_anciens(maintenant=None):
    """Tâche : un code en clair non confirmé disparaît après `CLAIR_JOURS` jours."""
    maintenant = maintenant or timezone.now()
    return (
        CarteCadeau.objects.exclude(code_clair="")
        .filter(cree_le__lte=maintenant - timedelta(days=CLAIR_JOURS))
        .update(code_clair="")
    )


def expirer(maintenant=None):
    """Tâche idempotente : les cartes échues passent « expirée » (le solde est conservé, sous réserve juridique)."""
    maintenant = maintenant or timezone.now()
    nombre = CarteCadeau.objects.filter(statut=StatutCarte.ACTIVE, expire_le__lte=maintenant).update(
        statut=StatutCarte.EXPIREE
    )
    return {"cartes_expirees": nombre, "codes_effaces": effacer_codes_anciens(maintenant)}


# --- Direction ------------------------------------------------------------------------------------------------------


@transaction.atomic
def offrir(montant, acteur, motif, *, destinataire_nom="", destinataire_email="", message="", mois=None):
    """Carte offerte par la Direction : active immédiatement. Retourne (carte, code en clair)."""
    if not motif.strip():
        raise CarteRefusee(_("Le motif est obligatoire."))
    if montant < 1000 or montant > 500000:
        raise CarteRefusee(_("Montant invalide (de 1 000 à 500 000 FCFA)."))
    maintenant = timezone.now()
    carte, code = _creer(
        montant,
        origine=Origine.DIRECTION,
        statut=StatutCarte.ACTIVE,
        activee_le=maintenant,
        expire_le=_ajouter_mois(maintenant, mois or settings.NEVARYS_CARTE_VALIDITE_MOIS),
        destinataire_nom=" ".join(destinataire_nom.split())[:80],
        destinataire_email=(destinataire_email or "").strip().lower()[:120],
        message=" ".join((message or "").split())[:300],
        motif=motif[:200],
        cree_par=acteur,
    )
    _mouvement(carte, TypeMouvementCarte.ACTIVATION, montant, motif=motif, acteur=acteur)
    journaliser(AuditEvent.Action.CARTE_CADEAU, acteur=acteur, cible=carte, evenement="offerte", montant=montant)
    return carte, code


@transaction.atomic
def ajuster(carte, montant, motif, acteur):
    carte = CarteCadeau.objects.select_for_update().get(pk=carte.pk)
    if not motif.strip():
        raise CarteRefusee(_("Le motif est obligatoire."))
    if montant == 0:
        raise CarteRefusee(_("Indiquez un montant non nul."))
    nouveau = carte.solde + montant
    if nouveau < 0 or nouveau > carte.montant_initial:
        raise CarteRefusee(_("Le solde doit rester compris entre 0 et le montant initial."))
    carte.solde = nouveau
    carte.save(update_fields=["solde"])
    _mouvement(carte, TypeMouvementCarte.AJUSTEMENT, montant, motif=motif, acteur=acteur)
    journaliser(AuditEvent.Action.CARTE_CADEAU, acteur=acteur, cible=carte, evenement="ajustee", montant=montant)


@transaction.atomic
def changer_statut(carte, nouveau, acteur, motif=""):
    carte = CarteCadeau.objects.select_for_update().get(pk=carte.pk)
    permis = {
        StatutCarte.ACTIVE: (StatutCarte.BLOQUEE,),
        StatutCarte.BLOQUEE: (StatutCarte.ACTIVE,),
        StatutCarte.EXPIREE: (StatutCarte.ACTIVE,),
    }
    if nouveau not in permis.get(carte.statut, ()):
        raise CarteRefusee(_("Changement d'état impossible."))
    if not motif.strip():
        raise CarteRefusee(_("Le motif est obligatoire."))
    carte.statut = nouveau
    update = ["statut"]
    if nouveau == StatutCarte.ACTIVE and carte.expire_le and carte.expire_le <= timezone.now():
        carte.expire_le = _ajouter_mois(timezone.now(), 1)  # réactivation : un mois de grâce, à prolonger si besoin
        update.append("expire_le")
    carte.save(update_fields=update)
    journaliser(
        AuditEvent.Action.CARTE_CADEAU, acteur=acteur, cible=carte, evenement=f"statut_{nouveau}", motif=motif[:200]
    )


@transaction.atomic
def regenerer_code(carte, acteur):
    """Code perdu : l'ancien code est invalidé, le nouveau est montré une seule fois à la Direction."""
    carte = CarteCadeau.objects.select_for_update().get(pk=carte.pk)
    if carte.statut not in (StatutCarte.ACTIVE, StatutCarte.BLOQUEE):
        raise CarteRefusee(_("Seule une carte active ou bloquée peut recevoir un nouveau code."))
    for _essai in range(10):
        code = generer_code()
        if not CarteCadeau.objects.filter(empreinte=empreinte(code)).exists():
            break
    carte.empreinte, carte.code_fin, carte.code_clair = empreinte(code), normaliser(code)[-4:], ""
    carte.save(update_fields=["empreinte", "code_fin", "code_clair"])
    journaliser(AuditEvent.Action.CARTE_CADEAU, acteur=acteur, cible=carte, evenement="code_regenere")
    return code
