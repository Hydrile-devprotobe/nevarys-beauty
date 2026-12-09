"""Services transactionnels des demandes de réservation (LOT 02, phase C).

ORDRE GLOBAL DES VERROUS (R-34 — docs/lot02/A_INVENTAIRE_VERROUS.md), respecté par tous les chemins :
  LimiteAbus → DemandeReservation → TentativePaiement → Commande → orders.Reservation
  → DetentionDemande (variante_id croissant) → Variante (pk croissant) → Promotion → CarteCadeau.

Règles :
- aucun appel externe (réseau, e-mail, prestataire) sous verrou : les messages passent par l'outbox,
  écrite dans la même transaction et envoyée après commit par le processus de tâches ;
- chaque détention est posée et libérée exactement une fois (changement d'état conditionnel) ;
- un écart de stock n'est jamais réparé silencieusement : il lève `IncoherenceStock` ;
- aucun paiement n'est créé par une demande.
"""

import hashlib
import json
import logging
import re
import secrets
from dataclasses import dataclass, field
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import F, Q, Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from catalog.models import ClasseFiscale, ComposantVariante, Marche, Nature, Prix, Statut, Variante, ZoneLivraison
from catalog.templatetags.catalogue import fcfa
from orders.models import (
    Canal,
    Commande,
    LigneCommande,
    Reservation,
    StatutLogistique,
    StatutPaiement,
    StatutReservation,
)
from orders.services import CommandeRefusee, _normaliser_texte, besoins_de, telephone_e164

from . import securite
from .models import (
    ETATS_ACTIFS,
    AffectationCommande,
    AlerteLocale,
    CanalEntree,
    DemandeReservation,
    DetentionDemande,
    Etat,
    EvenementDemande,
    HistoriqueParametres,
    JetonSuivi,
    LigneDemande,
    LimiteAbus,
    LimiteProduit,
    NiveauAlerte,
    Origine,
    ParametresReservation,
    RemiseDemande,
    StatutDetention,
)

journal = logging.getLogger("nevarys.reservations")
PERM_TRAITER = "demandes_resa.traiter_demandes"
PERM_REGLER = "demandes_resa.regler_reservations"
PERM_CONVERTIR = "demandes_resa.convertir_demandes"
ETATS_NON_VERIFIES = (Etat.RECUE, Etat.RAPPELEE)
ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
MOTIF_CLE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
MOTIF_NOM = re.compile(r"^[^\W\d_]+(?:[ '’-][^\W\d_]+)*$")  # lettres (accents compris), espaces, apostrophes, tirets


class DemandeRefusee(Exception):
    """Refus métier compréhensible. `champs` associe un champ de formulaire à son message."""

    def __init__(self, code, message, champs=None):
        super().__init__(message)
        self.code, self.message, self.champs = code, message, champs or {}


class IncoherenceStock(Exception):
    """Écart entre détentions et stock réservé : jamais corrigé automatiquement."""


class ConversionNonAutorisee(DemandeRefusee):
    pass


@dataclass
class DonneesDemande:
    sku: str
    quantite: int
    prenom: str
    nom: str
    telephone: str
    ville: str
    quartier: str
    email: str = ""
    prix_attendu: int | None = None
    promotions_attendues: str | None = None  # identifiants des promotions affichées au client (« 3,7 » ou « »)
    origine: str = Origine.FICHE_PRODUIT
    code_attribution: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class Resultat:
    demande: DemandeReservation
    jeton: str | None  # jeton brut, rendu une seule fois (None lors d'un rejeu sans renouvellement)
    rejoue: bool = False


# --- Validation ---------------------------------------------------------------------------------


def _texte(valeur, maximum):
    return " ".join((valeur or "").split())[:maximum]


def marche_principal():
    return Marche.objects.filter(actif=True).order_by("pk").first()


def zones_desservies(marche):
    return list(ZoneLivraison.objects.livrables(marche))


def _valider(d: DonneesDemande, marche, parametres, derogation=False):
    erreurs = {}
    prenom, nom = _texte(d.prenom, 60), _texte(d.nom, 60)
    if not prenom or not MOTIF_NOM.match(prenom):
        erreurs["prenom"] = _("Indiquez votre prénom (lettres uniquement).")
    if not nom or not MOTIF_NOM.match(nom):
        erreurs["nom"] = _("Indiquez votre nom (lettres uniquement).")
    telephone = telephone_e164(d.telephone, marche.code)
    if not telephone:
        erreurs["telephone"] = _("Numéro camerounais invalide. Exemple : 6 99 00 00 00.")
    ville_saisie = _texte(d.ville, 80)
    zone = None
    if ville_saisie:
        cible = _normaliser_texte(ville_saisie)
        for z in zones_desservies(marche):
            if cible in (_normaliser_texte(z.libelle), _normaliser_texte(z.slug)):
                zone = z
                break
    if len(ville_saisie) < 2:
        erreurs["ville"] = _("Indiquez votre ville.")
    quartier = _texte(d.quartier, 80)
    if len(quartier) < 2:
        erreurs["quartier"] = _("Indiquez votre quartier.")
    email = (d.email or "").strip().lower()
    if email:
        try:
            validate_email(email)
        except ValidationError:
            erreurs["email"] = _("Adresse e-mail invalide. Vous pouvez aussi laisser ce champ vide.")
        if len(email) > 120:
            erreurs["email"] = _("Adresse e-mail trop longue.")
    plafond_quantite = 99 if derogation else parametres.quantite_max
    if not isinstance(d.quantite, int) or not 1 <= d.quantite <= plafond_quantite:
        erreurs["quantite"] = _("Quantité entre 1 et %(n)d.") % {"n": plafond_quantite}
    if d.origine not in Origine.values:
        erreurs["origine"] = _("Origine inconnue.")
    if erreurs:
        raise DemandeRefusee("saisie", _("Vérifiez les champs signalés."), erreurs)
    return {
        "prenom": prenom,
        "nom": nom,
        "telephone": telephone,
        "zone": zone,
        "ville": zone.libelle if zone else ville_saisie,
        "quartier": quartier,
        "email": email,
        "sku": (d.sku or "").strip().upper(),
        "quantite": d.quantite,
        "origine": d.origine,
        "code_attribution": _texte(d.code_attribution, 40),
    }


def empreinte_requete(propres):
    canon = {k: (v.pk if hasattr(v, "pk") else v) for k, v in propres.items()}
    return hashlib.sha256(json.dumps(canon, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _variante_vendable(variante, marche, parametres):
    produit = variante.produit
    if not variante.actif or produit.statut != Statut.PUBLIE:
        raise DemandeRefusee("indisponible", _("Cet article n'est plus proposé."))
    if produit.nature == Nature.BOX:
        raise DemandeRefusee("indisponible", _("Les Box personnalisées ne se réservent pas : passez par la boutique."))
    if produit.nature == Nature.COFFRET and not parametres.coffrets_reservables:
        raise DemandeRefusee("indisponible", _("Ce coffret ne se réserve pas encore : passez par la boutique."))
    prix = Prix.objects.filter(variante=variante, marche=marche).values_list("montant", flat=True).first()
    if not prix:
        raise DemandeRefusee("indisponible", _("Cet article n'est plus proposé."))
    return prix


def reservable(variante, parametres=None, marche=None):
    """Lecture seule, sans exception : le bouton « Réserver » est-il proposé pour cette variante ?

    N'est jamais un contrôle de sécurité : `creer_demande` revérifie tout sous verrou.
    """
    parametres = parametres or ParametresReservation.courant()
    if not parametres.mode_actif or not securite.configuration_complete() or variante is None:
        return False
    marche = marche or marche_principal()
    try:
        _variante_vendable(variante, marche, parametres)
    except DemandeRefusee:
        return False
    return variante.disponible > 0


# --- Prix et promotions (DEC-297) -----------------------------------------------------------------------


def _evaluer_promotions(variante, sous_total, verrou=False, maintenant=None):
    """Promotions publiques éligibles selon les règles serveur existantes (promotions.services), sans code."""
    from promotions import services as promos

    return promos.evaluer(
        [{"variante": variante, "total": sous_total}], maintenant=maintenant, verrou=verrou, publiques_seulement=True
    )


def _signature_promotions(evaluation, quantite, total):
    """Ce que le client a vu : promotions retenues, quantité affichée et montant affiché (« ids|quantité|total »)."""
    ids = ",".join(str(p.pk) for p, _m in sorted(evaluation.appliquees, key=lambda x: x[0].pk))
    return f"{ids}|{quantite}|{total}"


def _offre_conforme(vue, evaluation, quantite, total):
    """Le montant enregistré est-il celui que le client a vu ? Soit la signature correspond exactement à cette
    quantité, soit le client a vu l'offre pour une autre quantité (par défaut 1) avec les mêmes promotions et le
    montant enregistré est exactement proportionnel (aucun plafond ni seuil n'a joué). Sinon : refus explicite."""
    if vue == _signature_promotions(evaluation, quantite, total):
        return True
    try:
        ids, q_vue, t_vu = vue.split("|")
        q_vue, t_vu = int(q_vue), int(t_vu)
    except ValueError:
        return False
    attendu_ids = _signature_promotions(evaluation, quantite, total).split("|")[0]
    return q_vue > 0 and ids == attendu_ids and t_vu * quantite == total * q_vue


def offre_affichee(variante, prix, quantite=1):
    """Ce que voit le client avant d'envoyer (lecture seule) : même calcul que l'enregistrement."""
    evaluation = _evaluer_promotions(variante, prix * quantite)
    total = prix * quantite - evaluation.remise
    return {
        "quantite": quantite,
        "sous_total": prix * quantite,
        "remise": evaluation.remise,
        "total": total,
        "promotions": [p for p, _m in evaluation.appliquees],
        "signature": _signature_promotions(evaluation, quantite, total),
    }


# --- R-45 : disponibilité et activité inhabituelle ----------------------------------------------------------


def _controler_part_non_verifiee(besoins, verrouillees, parametres):
    """Sous verrou des variantes. Les demandes en ligne non encore confirmées ne retiennent qu'une part du stock
    physique ; petits stocks : au moins une unité reste réservable (une seule demande non vérifiée peut retenir
    la dernière unité, bornée par la détention et le plafond par numéro)."""
    retenues = dict(
        DetentionDemande.objects.filter(
            variante_id__in=list(besoins),
            statut=StatutDetention.ACTIVE,
            demande__etat__in=ETATS_NON_VERIFIES,
            demande__canal=CanalEntree.EN_LIGNE,
        )
        .values("variante_id")
        .annotate(n=Sum("quantite"))
        .values_list("variante_id", "n")
    )
    for variante_id, unites in besoins.items():
        plafond = max(1, verrouillees[variante_id].stock_physique * parametres.part_non_verifiee_pct // 100)
        if retenues.get(variante_id, 0) + unites > plafond:
            raise DemandeRefusee(
                "saturation",
                _(
                    "Beaucoup de demandes attendent déjà notre appel pour cet article. Réessayez plus tard "
                    "ou contactez-nous."
                ),
            )


def limite_reseau(reseau_hmac, parametres, maintenant=None):
    """Limite horaire adaptative par réseau : un réseau partagé dont des demandes ont été confirmées par
    l'équipe (clients réels) gagne autant de demandes que de confirmations sur 24 h, jusqu'au double."""
    base = parametres.demandes_par_heure_reseau
    if not reseau_hmac:
        return base
    maintenant = maintenant or timezone.now()
    confirmees = DemandeReservation.objects.filter(
        reseau_hmac=reseau_hmac, confirmee_le__gte=maintenant - timedelta(hours=24)
    ).count()
    return base + min(base, confirmees)


def alerter(type_alerte, cle, message, niveau=NiveauAlerte.ATTENTION):
    """Alerte locale dédupliquée par `cle` (R-37) : écrite en base, journalisée, jamais envoyée à l'extérieur."""
    with transaction.atomic():
        alerte, creee = AlerteLocale.objects.get_or_create(
            cle=cle[:120], defaults={"type": type_alerte, "niveau": niveau, "message": str(message)[:240]}
        )
        if not creee:
            AlerteLocale.objects.filter(pk=alerte.pk).update(occurrences=F("occurrences") + 1)
    (journal.error if niveau == NiveauAlerte.CRITIQUE else journal.warning)("alerte %s : %s", type_alerte, message)
    return alerte


def alertes_ouvertes():
    return AlerteLocale.objects.filter(acquittee_le__isnull=True)


def acquitter_alerte(alerte_id, *, acteur):
    n = AlerteLocale.objects.filter(pk=alerte_id, acquittee_le__isnull=True).update(
        acquittee_le=timezone.now(), acquittee_par=acteur
    )
    return bool(n)


def surveiller_activite(parametres, maintenant=None):
    """Volume horaire des demandes en ligne au-delà du seuil : alerte (jamais de blocage global)."""
    maintenant = maintenant or timezone.now()
    n = DemandeReservation.objects.filter(
        canal=CanalEntree.EN_LIGNE, cree_le__gte=maintenant - timedelta(hours=1)
    ).count()
    if n >= parametres.seuil_alerte_demandes_heure:
        alerter(
            "activite",
            f"activite:{maintenant:%Y%m%d%H}",
            _("Activité inhabituelle : %(n)d demandes en ligne sur la dernière heure.") % {"n": n},
        )
    return n


# --- Limiteurs persistants (LimiteAbus) -------------------------------------------------------------


def _ligne_limite(cle, portee):
    """Ligne unique créée de façon sûre puis verrouillée (première demande simultanée comprise)."""
    for _essai in range(3):
        LimiteAbus.objects.bulk_create(
            [LimiteAbus(cle=cle, portee=portee, debut=timezone.now())], ignore_conflicts=True
        )  # INSERT … ON CONFLICT DO NOTHING
        ligne = LimiteAbus.objects.select_for_update().filter(cle=cle).first()
        if ligne is not None:
            return ligne
    raise DemandeRefusee("occupe", _("Service momentanément occupé. Réessayez dans un instant."))


def compter_fenetre(portee, valeur, maximum, fenetre):
    """Compteur à fenêtre fixe, persistant et partagé. Retourne False si la limite est dépassée."""
    cle = securite.empreinte(portee, valeur)
    with transaction.atomic():
        ligne = _ligne_limite(cle, portee)
        maintenant = timezone.now()
        if maintenant - ligne.debut > fenetre:
            ligne.compteur, ligne.debut = 0, maintenant
        ligne.compteur += 1
        ligne.save(update_fields=["compteur", "debut", "maj_le"])
        return ligne.compteur <= maximum


def purger_limites(maintenant=None):
    """Supprime les compteurs échus et les lignes de verrou des numéros sans demande active."""
    maintenant = maintenant or timezone.now()
    courts = LimiteAbus.objects.exclude(portee__in=["tel", "email"])
    n, _d = courts.filter(maj_le__lt=maintenant - timedelta(hours=2)).delete()
    # Quota d'accusés : fenêtre de 24 h, conservé 25 h.
    e, _d = LimiteAbus.objects.filter(portee="email", maj_le__lt=maintenant - timedelta(hours=25)).delete()
    actifs = DemandeReservation.objects.filter(etat__in=ETATS_ACTIFS).values("telephone_hmac")
    m, _d = (
        LimiteAbus.objects.filter(portee="tel", maj_le__lt=maintenant - timedelta(days=1))
        .exclude(cle__in=actifs)
        .delete()
    )
    return n + e + m


# --- Création ----------------------------------------------------------------------------------------


def _reference():
    return "R" + "".join(secrets.choice(ALPHABET) for _ in range(9))


def _evenement(demande, type_evt, de="", vers="", acteur=None, libelle="", detail=""):
    EvenementDemande.objects.create(
        demande=demande,
        type=type_evt,
        de_etat=de,
        vers_etat=vers,
        acteur=acteur if getattr(acteur, "pk", None) else None,
        acteur_libelle=(libelle or (acteur.get_username() if getattr(acteur, "pk", None) else ""))[:40],
        detail=detail[:200],
    )


def emettre_jeton(demande):
    brut = securite.nouveau_jeton()
    JetonSuivi.objects.create(
        demande=demande, empreinte=securite.empreinte("jeton", brut), expire_le=securite.expiration_jeton(demande)
    )
    return brut


def creer_demande(
    donnees: DonneesDemande,
    *,
    canal=CanalEntree.EN_LIGNE,
    cle_idempotence=None,
    reseau="",
    secret_appareil="",
    acteur=None,
    derogation_motif="",
):
    """Crée une demande, retient le stock et émet un jeton de suivi. Idempotent par `cle_idempotence`.

    `derogation_motif` (saisie assistée, Direction habilitée) : lève le plafond par numéro et les limites de
    quantité, motif tracé ; ne lève JAMAIS le contrôle du stock disponible.

    Portée de l'idempotence : la clé (aléatoire, émise avec le formulaire) est unique sur toute la base,
    sans expiration. Même clé et même contenu : même demande, aucun stock retenu deux fois. Même clé et
    contenu différent : refus. Un rejeu émet un nouveau jeton de suivi (l'ancien reste valide).
    """
    parametres = ParametresReservation.courant()
    if not securite.configuration_complete():
        raise DemandeRefusee("configuration", _("Les réservations sont momentanément indisponibles."))
    if not parametres.mode_actif:
        raise DemandeRefusee("desactive", _("Les réservations ne sont pas ouvertes pour le moment."))
    if cle_idempotence is not None and not MOTIF_CLE.match(cle_idempotence):
        raise DemandeRefusee("saisie", _("Formulaire expiré : rechargez la page."))
    marche = marche_principal()
    if marche is None:
        raise DemandeRefusee("configuration", _("Les réservations sont momentanément indisponibles."))
    derogation_motif = _texte(derogation_motif, 200)
    if derogation_motif and (
        canal != CanalEntree.ASSISTEE or not getattr(acteur, "has_perm", lambda _p: False)(PERM_REGLER)
    ):
        raise DemandeRefusee("derogation", _("Dérogation réservée à la Direction, en saisie assistée."))
    propres = _valider(donnees, marche, parametres, derogation=bool(derogation_motif))
    empreinte = empreinte_requete(propres)
    tel_hmac = securite.empreinte("tel", propres["telephone"])
    propres_creation = {
        "reseau_hmac": securite.empreinte("reseau", reseau) if reseau else "",
        "derogation": derogation_motif,
    }

    deja = DemandeReservation.objects.filter(cle_idempotence=cle_idempotence).first() if cle_idempotence else None
    # Le rejeu passe aussi par le limiteur : chaque rejeu émet un jeton de suivi (table bornée par la limite).
    if reseau and canal == CanalEntree.EN_LIGNE:
        limite = limite_reseau(propres_creation["reseau_hmac"], parametres)
        if not compter_fenetre("reseau", reseau, limite, timedelta(hours=1)):
            alerter(
                "reseau_limite",
                f"reseau:{propres_creation['reseau_hmac'][:16]}:{timezone.now():%Y%m%d%H}",
                _("Limite horaire atteinte pour un réseau (%(n)d demandes) : activité à surveiller.") % {"n": limite},
            )
            raise DemandeRefusee("limite", _("Trop de demandes depuis votre connexion. Réessayez plus tard."))
    if deja is not None:
        return _rejeu(deja, empreinte)
    # Accusé de réception : adresse non vérifiée, donc quota par adresse (la demande, elle, n'est pas refusée).
    propres["envoyer_accuse"] = bool(propres["email"]) and (
        canal != CanalEntree.EN_LIGNE
        or compter_fenetre("email", propres["email"].lower(), settings.NEVARYS_RESA_ACCUSES_PAR_JOUR, timedelta(days=1))
    )

    try:
        with transaction.atomic():
            resultat = _creer_sous_verrous(
                propres,
                empreinte,
                tel_hmac,
                marche,
                parametres,
                canal,
                cle_idempotence,
                secret_appareil,
                acteur,
                donnees.prix_attendu,
                donnees.promotions_attendues,
                propres_creation,
            )
    except DemandeRefusee as refus:
        if refus.code == "saturation":  # alerte écrite hors de la transaction annulée
            alerter(
                "saturation",
                f"saturation:{propres['sku']}:{timezone.now():%Y%m%d%H}",
                _("Part du stock non vérifié atteinte sur %(s)s : demandes en ligne refusées.") % {"s": propres["sku"]},
            )
        raise
    except IntegrityError:
        # Course sur la même clé d'idempotence avec un autre numéro : la clé est déjà prise.
        deja = DemandeReservation.objects.filter(cle_idempotence=cle_idempotence).first() if cle_idempotence else None
        if deja is None:
            raise
        return _rejeu(deja, empreinte)
    if canal == CanalEntree.EN_LIGNE:
        surveiller_activite(parametres)
    return resultat


def _rejeu(demande, empreinte):
    if not securite.egal(demande.empreinte_requete, empreinte):
        raise DemandeRefusee("idempotence", _("Cette demande a déjà été envoyée avec d'autres informations."))
    with transaction.atomic():
        jeton = emettre_jeton(demande) if demande.active else None
    return Resultat(demande, jeton, rejoue=True)


def _creer_sous_verrous(
    propres, empreinte, tel_hmac, marche, parametres, canal, cle, secret_appareil, acteur, attendu, promos_vues, extra
):
    # 1. Ligne de verrou du numéro (LimiteAbus), même s'il n'a jamais fait de demande.
    _ligne_limite(tel_hmac, "tel")
    if cle:
        deja = DemandeReservation.objects.filter(cle_idempotence=cle).first()
        if deja is not None:  # rejeu concurrent sérialisé par le verrou du numéro
            raise _RejeuDetecte(deja)
    # Toutes les clés acceptées : une rotation de clé HMAC ne remet pas le plafond par numéro à zéro.
    empreintes_tel = securite.empreintes_acceptees("tel", propres["telephone"])
    actives = DemandeReservation.objects.filter(telephone_hmac__in=empreintes_tel, etat__in=ETATS_ACTIFS).count()
    if actives >= parametres.max_actives_par_numero and not extra["derogation"]:
        raise DemandeRefusee(
            "plafond",
            _("Ce numéro a déjà %(n)d demande(s) en cours. Attendez notre appel ou annulez une demande.")
            % {"n": actives},
        )
    # 2. Variante demandée et composants, verrouillés par pk croissant.
    variante = Variante.objects.select_related("produit").filter(sku=propres["sku"]).first()
    if variante is None:
        raise DemandeRefusee("indisponible", _("Cet article n'est plus proposé."))
    composants = set(ComposantVariante.objects.filter(parent=variante).values_list("composant_id", flat=True))
    verrouillees = {
        v.pk: v
        for v in Variante.objects.select_for_update()
        .filter(pk__in={variante.pk} | composants)
        .select_related("produit")
        .order_by("pk")
    }
    variante = verrouillees[variante.pk]
    prix = _variante_vendable(variante, marche, parametres)
    if attendu is not None and attendu != prix:
        raise DemandeRefusee("prix", _("Le prix a changé : %(p)s FCFA.") % {"p": f"{prix:,}".replace(",", " ")})
    limite_produit = LimiteProduit.objects.filter(variante=variante).values_list("quantite_max", flat=True).first()
    if limite_produit and propres["quantite"] > limite_produit and not extra["derogation"]:
        raise DemandeRefusee(
            "saisie",
            _("Vérifiez les champs signalés."),
            {"quantite": _("Quantité maximale pour cet article : %(n)d.") % {"n": limite_produit}},
        )
    try:
        besoins = besoins_de(variante, propres["quantite"])
    except CommandeRefusee as refus:
        raise DemandeRefusee("indisponible", str(refus)) from refus
    for variante_id, unites in besoins.items():
        if verrouillees[variante_id].disponible < unites:  # aucune dérogation ne lève ce contrôle
            raise DemandeRefusee(
                "stock", _("Stock insuffisant pour cette quantité."), {"quantite": _("Stock insuffisant.")}
            )
    if canal == CanalEntree.EN_LIGNE:
        _controler_part_non_verifiee(besoins, verrouillees, parametres)
    sous_total = prix * propres["quantite"]
    evaluation = _evaluer_promotions(variante, sous_total, verrou=True)
    if promos_vues is not None and not _offre_conforme(
        promos_vues, evaluation, propres["quantite"], sous_total - evaluation.remise
    ):
        raise DemandeRefusee(
            "prix",
            _(
                "Montant à vérifier : pour %(q)d article(s), le total est de %(t)s FCFA (promotions appliquées selon "
                "les règles en vigueur). Vérifiez puis renvoyez."
            )
            % {"q": propres["quantite"], "t": fcfa(sous_total - evaluation.remise)},
        )

    maintenant = timezone.now()
    plafond = maintenant + timedelta(minutes=parametres.plafond_absolu_minutes)
    detention = min(maintenant + timedelta(minutes=parametres.detention_minutes), plafond)
    for _essai in range(5):
        reference = _reference()
        if not DemandeReservation.objects.filter(reference=reference).exists():
            break
    demande = DemandeReservation.objects.create(
        reference=reference,
        canal=canal,
        origine=propres["origine"],
        code_attribution=propres["code_attribution"],
        marche=marche,
        prenom=propres["prenom"],
        nom=propres["nom"],
        telephone=propres["telephone"],
        telephone_hmac=tel_hmac,
        zone=propres["zone"],
        ville=propres["ville"],
        quartier=propres["quartier"],
        email=propres["email"],
        cle_idempotence=cle or None,
        empreinte_requete=empreinte,
        appareil_hmac=securite.empreinte("appareil", secret_appareil) if secret_appareil else "",
        sous_total=sous_total,
        remise=evaluation.remise,
        devise=marche.devise,
        total=sous_total - evaluation.remise,
        reseau_hmac=extra["reseau_hmac"],
        verification_renforcee=propres["quantite"] >= parametres.quantite_verification_renforcee,
        derogation_motif=extra["derogation"],
        detention_jusqu_a=detention,
        plafond_absolu_le=plafond,
        cree_par=acteur if getattr(acteur, "pk", None) else None,
    )
    LigneDemande.objects.create(
        demande=demande,
        variante=variante,
        sku=variante.sku,
        produit_nom=variante.produit.nom,
        variante_libelle=variante.libelle,
        quantite=propres["quantite"],
        prix_unitaire=prix,
        total=sous_total,
    )
    for promotion, montant in evaluation.appliquees:
        RemiseDemande.objects.create(demande=demande, promotion=promotion, nom=promotion.nom[:120], montant=montant)
    # 3. Détentions (une par variante réellement consommée) puis stock réservé, sur des lignes déjà verrouillées.
    for variante_id in sorted(besoins):
        DetentionDemande.objects.create(demande=demande, variante_id=variante_id, quantite=besoins[variante_id])
        Variante.objects.filter(pk=variante_id).update(stock_reserve=F("stock_reserve") + besoins[variante_id])
    _evenement(demande, "creee", "", Etat.RECUE, acteur=acteur, libelle="client" if acteur is None else "")
    if extra["derogation"]:
        _evenement(demande, "derogation", Etat.RECUE, Etat.RECUE, acteur=acteur, detail=extra["derogation"])
    jeton = emettre_jeton(demande)
    _notifier(demande, "resa_nouvelle", accuse=propres["envoyer_accuse"])
    return Resultat(demande, jeton)


class _RejeuDetecte(IntegrityError):
    def __init__(self, demande):
        super().__init__("rejeu")
        self.demande = demande


def _notifier(demande, type_message, accuse=True):
    """Intentions de messages dans la même transaction (outbox) : envoi après commit, reprises bornées."""
    from operations.outbox import mettre_en_file

    equipe = settings.NEVARYS_RESA_EMAIL_EQUIPE
    if equipe:
        mettre_en_file(type_message, f"{type_message}:{demande.pk}", equipe, demande=str(demande.pk))
    if demande.email and type_message == "resa_nouvelle" and accuse:
        mettre_en_file("resa_accuse", f"resa_accuse:{demande.pk}", demande.email, demande=str(demande.pk))


# --- Transitions -------------------------------------------------------------------------------------


def _verrouiller(demande_id):
    return DemandeReservation.objects.select_for_update().get(pk=demande_id)


def _liberer_detentions(demande):
    """Détentions → Variantes (ordre global). Chaque unité est rendue une seule fois."""
    detentions = list(
        demande.detentions.select_for_update().filter(statut=StatutDetention.ACTIVE).order_by("variante_id")
    )
    if not detentions:
        return 0
    list(Variante.objects.select_for_update().filter(pk__in=[d.variante_id for d in detentions]).order_by("pk"))
    maintenant = timezone.now()
    for d in detentions:
        n = Variante.objects.filter(pk=d.variante_id, stock_reserve__gte=d.quantite).update(
            stock_reserve=F("stock_reserve") - d.quantite
        )
        if n != 1:
            raise IncoherenceStock(f"variante {d.variante_id} : stock réservé inférieur à la détention {d.pk}")
        d.statut, d.terminee_le = StatutDetention.LIBEREE, maintenant
        d.save(update_fields=["statut", "terminee_le"])
    return len(detentions)


def _terminer(demande, etat, motif, acteur=None, libelle=""):
    de = demande.etat
    _liberer_detentions(demande)
    demande.etat, demande.terminee_le, demande.motif_fin = etat, timezone.now(), motif[:200]
    demande.save(update_fields=["etat", "terminee_le", "motif_fin", "maj_le"])
    JetonSuivi.objects.filter(demande=demande, revoque_le__isnull=True).update(
        expire_le=securite.expiration_jeton(demande)
    )
    _evenement(demande, etat, de, etat, acteur=acteur, libelle=libelle, detail=motif)


def annuler(demande_id, *, motif, acteur=None, par_client=False):
    """Annulation (client sur son appareil d'origine, ou équipe habilitée avec motif). Idempotente.
    Une demande dont l'échéance est passée est expirée (pas annulée) : état et statistiques restent justes."""
    with transaction.atomic():
        demande = _verrouiller(demande_id)
        if demande.etat == Etat.ANNULEE:
            return demande, False
        if not _expirer_si_echue(demande):
            if demande.etat not in ETATS_ACTIFS:
                message = _("Cette demande est déjà terminée (%(e)s).") % {"e": demande.get_etat_display()}
                raise DemandeRefusee("etat", message)
            motif = _texte(motif, 200)
            if not par_client and not motif:
                raise DemandeRefusee("motif", _("Le motif est obligatoire."), {"motif": _("Indiquez un motif.")})
            libelle = "client" if par_client else ""
            _terminer(demande, Etat.ANNULEE, motif or _("Annulée par le client"), acteur, libelle)
            return demande, True
    raise _refus_expiree()


def _echue(demande, maintenant):
    return demande.etat in ETATS_ACTIFS and demande.detention_jusqu_a <= maintenant


def expirer_une(demande_id, maintenant=None):
    """Expiration paresseuse (filet) : appelée à la lecture si l'échéance est passée."""
    maintenant = maintenant or timezone.now()
    with transaction.atomic():
        demande = DemandeReservation.objects.select_for_update(skip_locked=True).filter(pk=demande_id).first()
        if demande is None or not _echue(demande, maintenant):
            return False
        _terminer(demande, Etat.EXPIREE, _("Délai de détention écoulé"), libelle="systeme")
        return True


def expirer(maintenant=None, lot=100):
    """Passe d'expiration indépendante, idempotente et par lots (processus de tâches).

    Chaque demande est traitée dans sa propre transaction (SKIP LOCKED : une demande en cours de
    traitement par l'équipe est reprise au passage suivant). Reprise après arrêt : l'état en base suffit.
    """
    maintenant = maintenant or timezone.now()
    ids = list(
        DemandeReservation.objects.filter(etat__in=ETATS_ACTIFS, detention_jusqu_a__lte=maintenant)
        .order_by("detention_jusqu_a")
        .values_list("pk", flat=True)[:lot]
    )
    expirees = erreurs = 0
    for pk in ids:
        try:  # une demande en erreur (ex. IncoherenceStock) ne bloque jamais l'expiration des autres
            expirees += bool(expirer_une(pk, maintenant))
        except Exception:  # noqa: BLE001 — journalisée en ERROR, reprise au passage suivant, jamais corrigée en silence
            erreurs += 1
            journal.exception("expiration impossible pour la demande %s", pk)
    return {"resa_expirees": expirees, "resa_expiration_erreurs": erreurs}


def retard_expiration(maintenant=None):
    """Âge (secondes) de la plus ancienne demande active échue. 0 si la passe est à jour."""
    maintenant = maintenant or timezone.now()
    plus_ancienne = (
        DemandeReservation.objects.filter(etat__in=ETATS_ACTIFS, detention_jusqu_a__lte=maintenant)
        .order_by("detention_jusqu_a")
        .values_list("detention_jusqu_a", flat=True)
        .first()
    )
    return int((maintenant - plus_ancienne).total_seconds()) if plus_ancienne else 0


def cycle(maintenant=None):
    """Appelé à chaque passage de `nevarys_taches` : expiration, purge, alerte de retard (R-37)."""
    maintenant = maintenant or timezone.now()
    bilan = expirer(maintenant)
    bilan["resa_limites_purgees"] = purger_limites(maintenant)
    retard = retard_expiration(maintenant)
    bilan["resa_retard_s"] = retard
    if retard > settings.NEVARYS_RESA_ALERTE_RETARD_SECONDES:
        alerter(
            "expiration_retard",
            f"expiration_retard:{maintenant:%Y%m%d%H}",
            _("Expiration des réservations en retard de %(s)d s : stock immobilisé.") % {"s": retard},
            NiveauAlerte.CRITIQUE,
        )
    if bilan.get("resa_expiration_erreurs"):
        alerter(
            "expiration_erreur",
            f"expiration_erreur:{maintenant:%Y%m%d%H}",
            _("%(n)d demande(s) impossible(s) à expirer : voir le journal.") % {"n": bilan["resa_expiration_erreurs"]},
            NiveauAlerte.CRITIQUE,
        )
    bilan.update(surveiller_affectations(maintenant))
    from .canal_alertes import signaler  # B-15 : e-mail interne dédupliqué (file locale), désactivé sans adresse

    bilan["resa_alertes_signalees"] = signaler()
    return bilan


def _expirer_si_echue(demande):
    """Sous verrou : termine la demande si son échéance est passée. Le refus est levé APRÈS le commit,
    sinon l'exception annulerait l'expiration (et le message « stock libéré » serait faux)."""
    if not _echue(demande, timezone.now()):
        return False
    _terminer(demande, Etat.EXPIREE, _("Délai de détention écoulé"), libelle="systeme")
    return True


def _refus_expiree():
    return DemandeRefusee("expiree", _("Cette demande a expiré : le stock a été libéré."))


def noter_rappel(demande_id, *, acteur, joint, note=""):
    with transaction.atomic():
        demande = _verrouiller(demande_id)
        if not _expirer_si_echue(demande):
            if demande.etat not in (Etat.RECUE, Etat.RAPPELEE):
                raise DemandeRefusee(
                    "etat", _("Rappel impossible dans l'état « %(e)s ».") % {"e": demande.get_etat_display()}
                )
            de = demande.etat
            demande.etat, demande.rappelee_le = Etat.RAPPELEE, timezone.now()
            demande.tentatives_rappel = F("tentatives_rappel") + 1
            demande.save(update_fields=["etat", "rappelee_le", "tentatives_rappel", "maj_le"])
            demande.refresh_from_db(fields=["tentatives_rappel"])
            joignable = _("client joint") if joint else _("client injoignable")
            detail = joignable + (f" — {_texte(note, 120)}" if note else "")
            _evenement(demande, "rappel", de, Etat.RAPPELEE, acteur=acteur, detail=detail)
            return demande
    raise _refus_expiree()


def confirmer(demande_id, *, acteur, verification_attestee=False):
    """Confirmation par l'équipe : le stock reste retenu jusqu'au plafond absolu, jamais au-delà.

    Vérification renforcée (grande quantité) : l'agent atteste avoir vérifié la demande par téléphone
    (identité cohérente, quantité confirmée). Aucun compte ni SMS n'est exigé du client."""
    with transaction.atomic():
        demande = _verrouiller(demande_id)
        if not _expirer_si_echue(demande):
            if demande.etat not in (Etat.RECUE, Etat.RAPPELEE):
                message = _("Confirmation impossible dans l'état « %(e)s ».") % {"e": demande.get_etat_display()}
                raise DemandeRefusee("etat", message)
            if demande.verification_renforcee and not verification_attestee:
                raise DemandeRefusee(
                    "verification",
                    _("Vérification renforcée : attestez la vérification téléphonique avant de confirmer."),
                )
            de = demande.etat
            demande.etat, demande.confirmee_le, demande.confirmee_par = Etat.CONFIRMEE, timezone.now(), acteur
            demande.detention_jusqu_a = demande.plafond_absolu_le
            champs = ["etat", "confirmee_le", "confirmee_par", "detention_jusqu_a", "maj_le"]
            if demande.verification_renforcee:
                demande.verification_attestee_le = demande.confirmee_le
                champs.append("verification_attestee_le")
            demande.save(update_fields=champs)
            _evenement(
                demande,
                "confirmee",
                de,
                Etat.CONFIRMEE,
                acteur=acteur,
                detail=_("vérification renforcée attestée") if demande.verification_renforcee else "",
            )
            return demande
    raise _refus_expiree()


def convertible(demande):
    """Lecture seule (affichage du bouton) : jamais un contrôle de sécurité, le service revérifie sous verrou."""
    return demande.etat == Etat.CONFIRMEE and demande.detention_jusqu_a > timezone.now()


def convertir_en_commande(demande_id, *, acteur, zone_id, accord_client, repere=""):
    """Conversion demande confirmée → commande (DEC-274 approuvé, docs/lot02/A_DOSSIER_ALTERFIELD_DEC274.md).

    - une commande au plus par demande (OneToOne + clé d'idempotence `resa-<demande>`) ; un second appel rend
      la même commande, sans rien recréer ;
    - prix convenu préservé (instantané de la demande, remise comprise) ; frais de livraison de la zone choisie,
      montrés à l'agent et acceptés explicitement par le client (trace) ;
    - transfert atomique des détentions en réservations de commande : `stock_reserve` inchangé, aucune
      déduction ; le stock sera consommé une fois à l'expédition ou libéré une fois à l'annulation ;
    - aucune tentative de paiement, aucun opérateur, aucun message envoyé au client.
    Ordre des verrous : DemandeReservation → Commande (créée) → orders.Reservation → DetentionDemande → Variante.
    """
    if not getattr(acteur, "has_perm", lambda _p: False)(PERM_CONVERTIR):
        raise ConversionNonAutorisee("permission", _("Vous n'êtes pas habilité à convertir une demande."))
    if not accord_client:
        raise DemandeRefusee(
            "accord",
            _("Confirmez que le client a accepté le total, livraison comprise."),
            {"accord_client": _("Accord du client requis.")},
        )
    with transaction.atomic():
        demande = _verrouiller(demande_id)
        if demande.etat == Etat.CONVERTIE:
            return demande.commande, False  # rejeu (double clic, réseau) : même commande
        if not _expirer_si_echue(demande):
            if demande.etat != Etat.CONFIRMEE:
                raise DemandeRefusee(
                    "etat",
                    _("Seule une demande confirmée peut devenir une commande (état : %(e)s).")
                    % {"e": demande.get_etat_display()},
                )
            commande = _creer_commande_depuis_demande(demande, acteur, zone_id, repere)
            return commande, True
    raise _refus_expiree()


def _creer_commande_depuis_demande(demande, acteur, zone_id, repere):
    from orders import services as commandes
    from promotions.models import UtilisationPromotion

    zone = ZoneLivraison.objects.livrables(demande.marche).filter(pk=zone_id).first()
    if zone is None:
        raise DemandeRefusee(
            "zone", _("Choisissez une ville desservie."), {"zone": _("Ville non desservie ou inconnue.")}
        )
    lignes = list(demande.lignes.select_related("variante__produit"))
    detentions = list(
        demande.detentions.select_for_update().filter(statut=StatutDetention.ACTIVE).order_by("variante_id")
    )
    if not lignes or not detentions:
        raise IncoherenceStock(f"demande {demande.pk} confirmée sans détention active")
    variantes = {
        v.pk: v
        for v in Variante.objects.select_for_update()
        .filter(pk__in=[d.variante_id for d in detentions])
        .select_related("produit")
        .order_by("pk")
    }
    for d in detentions:
        if variantes[d.variante_id].stock_reserve < d.quantite:
            raise IncoherenceStock(f"variante {d.variante_id} : stock réservé inférieur à la détention {d.pk}")
    for concerne in {lg.variante.produit for lg in lignes} | {v.produit for v in variantes.values()}:
        autorisees = list(concerne.zones_autorisees.values_list("pk", flat=True))
        if autorisees and zone.pk not in autorisees:
            raise DemandeRefusee(
                "zone",
                _("%(p)s ne peut pas être livré à %(z)s.") % {"p": concerne.nom, "z": zone.libelle},
                {"zone": _("Zone non autorisée pour cet article.")},
            )
    taux = dict(ClasseFiscale.objects.filter(marche=demande.marche).values_list("code", "taux_pb"))
    reste_remise, taxes, calculs = demande.remise, 0, []
    for i, lg in enumerate(lignes):
        part = reste_remise if i == len(lignes) - 1 else demande.remise * lg.total // max(demande.sous_total, 1)
        reste_remise -= part
        taux_pb = taux.get(lg.variante.produit.code_fiscal, 0)
        taxe = round((lg.total - part) * taux_pb / (10000 + taux_pb))
        taxes += taxe
        calculs.append((lg, taux_pb, taxe))
    parametres = ParametresReservation.courant()
    echeance = timezone.now() + timedelta(hours=parametres.reexamen_heures)
    plafond_affectation = echeance + timedelta(hours=parametres.prolongation_heures * parametres.prolongations_max)
    commande = Commande(
        reference=commandes._nouvelle_reference(),
        jeton_sel=secrets.token_hex(12),
        cle_idempotence=f"resa-{demande.pk}",
        canal=Canal.RESA,
        marche=demande.marche,
        pays=demande.marche.code,
        devise=demande.devise,
        statut_paiement=StatutPaiement.EN_ATTENTE,
        statut_logistique=StatutLogistique.A_PREPARER,
        nom=f"{demande.prenom} {demande.nom}"[:96],
        telephone=demande.telephone,
        email=demande.email,
        zone=zone,
        zone_libelle=zone.libelle,
        quartier=demande.quartier,
        repere=_texte(repere, 96),
        operateur="",
        sous_total=demande.sous_total,
        remise=demande.remise,
        frais_livraison=zone.frais,
        taxes_incluses=taxes,
        total=demande.sous_total - demande.remise + zone.frais,
        # Plafond de l'affectation (pas celui, déjà proche, de la demande) ; aucune tentative de paiement n'existe,
        # donc aucun traitement d'impayé ne s'applique à cette commande (jamais d'annulation pour seul non-paiement).
        reservation_expire_le=plafond_affectation,
    )
    commande.jeton_empreinte = commandes.empreinte_jeton(commandes.jeton_de(commande))
    commande.save()
    for lg, taux_pb, taxe in calculs:
        LigneCommande.objects.create(
            commande=commande,
            variante=lg.variante,
            sku=lg.sku,
            produit_nom=lg.produit_nom,
            variante_libelle=lg.variante_libelle,
            quantite=lg.quantite,
            prix_unitaire=lg.prix_unitaire,
            taux_taxe_pb=taux_pb,
            taxe_incluse=taxe,
            total=lg.total,
        )
    maintenant = timezone.now()
    for d in detentions:  # transfert : les unités restent comptées une fois dans stock_reserve
        Reservation.objects.create(commande=commande, variante_id=d.variante_id, quantite=d.quantite)
        d.statut, d.terminee_le = StatutDetention.TRANSFEREE, maintenant
        d.save(update_fields=["statut", "terminee_le"])
    for remise in demande.remises.select_related("promotion"):
        UtilisationPromotion.objects.create(commande=commande, promotion=remise.promotion, montant=remise.montant)
    AffectationCommande.objects.create(
        demande=demande, commande=commande, echeance_reexamen=echeance, plafond_le=plafond_affectation
    )
    de = demande.etat
    demande.etat, demande.commande, demande.terminee_le = Etat.CONVERTIE, commande, maintenant
    demande.motif_fin = _("Convertie en commande %(r)s") % {"r": commande.reference}
    demande.save(update_fields=["etat", "commande", "terminee_le", "motif_fin", "maj_le"])
    _evenement(demande, "convertie", de, Etat.CONVERTIE, acteur=acteur, detail=commande.reference)
    acteur_nom = acteur.get_username()
    commandes.evenement(
        commande,
        "commande_creee",
        _("Commande créée depuis la réservation %(r)s : stock affecté, aucun paiement lancé")
        % {"r": demande.reference},
        acteur_nom,
    )
    commandes.evenement(
        commande,
        "accord_client",
        _("Total accepté par le client : %(t)s dont livraison %(l)s")
        % {"t": fcfa(commande.total), "l": fcfa(zone.frais)},
        acteur_nom,
    )
    _figer_attribution_affilie(demande, commande)
    return commande


def _figer_attribution_affilie(demande, commande):
    """LOT 04 : l'attribution éventuelle de la demande suit la commande et est figée (aucun effet sur le prix, le
    stock, le paiement ni la livraison). Point de sauvegarde : une erreur d'attribution n'annule pas la vente."""
    from affiliation import attribution
    from affiliation.models import TypeAnomalie

    try:
        with transaction.atomic():
            attribution.lier_commande(demande, commande)
    except Exception:  # noqa: BLE001
        logging.getLogger("nevarys.affiliation").exception("attribution : liaison à la commande impossible")
        try:  # trace en base HORS du point de sauvegarde annulé : l'échec reste visible à la revue
            with transaction.atomic():
                attribution._anomalie(
                    TypeAnomalie.ATTRIBUTION_ECHEC,
                    demande=demande,
                    note="liaison à la commande à reprendre",
                    une_par_jour=False,
                )
        except Exception:  # noqa: BLE001
            logging.getLogger("nevarys.affiliation").exception("attribution : anomalie non enregistrée")


# --- Stock affecté après conversion (DEC-274 §3) -------------------------------------------------------------


ETATS_LOGISTIQUES_AFFECTES = (StatutLogistique.A_PREPARER, StatutLogistique.EN_PREPARATION)


def prolonger_affectation(demande_id, *, acteur, motif, prolongations_vues=None):
    """Prolongation motivée et plafonnée de l'échéance de réexamen. Ne crée jamais d'immobilisation indéfinie.

    `prolongations_vues` (nombre affiché au moment du clic) rend l'action idempotente : un double clic ou un
    rejeu réseau ne consomme pas une deuxième prolongation."""
    if not getattr(acteur, "has_perm", lambda _p: False)(PERM_CONVERTIR):
        raise DemandeRefusee("permission", _("Prolongation réservée aux personnes habilitées à convertir."))
    motif = _texte(motif, 200)
    if not motif:
        raise DemandeRefusee("motif", _("Le motif est obligatoire."), {"motif": _("Indiquez un motif.")})
    with transaction.atomic():
        demande = _verrouiller(demande_id)
        affectation = AffectationCommande.objects.select_for_update().filter(demande=demande).first()
        if affectation is None:
            raise DemandeRefusee("etat", _("Aucune commande issue de cette demande."))
        commande = Commande.objects.select_for_update().get(pk=affectation.commande_id)
        if commande.annulee_le or commande.statut_logistique not in ETATS_LOGISTIQUES_AFFECTES:
            raise DemandeRefusee("etat", _("La commande n'immobilise plus de stock : rien à prolonger."))
        if prolongations_vues is not None and affectation.prolongations != prolongations_vues:
            raise DemandeRefusee("rejeu", _("Prolongation déjà enregistrée : rechargez la fiche."))
        parametres = ParametresReservation.courant()
        if affectation.prolongations >= parametres.prolongations_max or affectation.echeance_reexamen >= (
            affectation.plafond_le
        ):
            raise DemandeRefusee(
                "plafond", _("Plafond des prolongations atteint : expédiez ou annulez la commande (motif tracé).")
            )
        base = max(timezone.now(), affectation.echeance_reexamen)
        affectation.echeance_reexamen = min(
            base + timedelta(hours=parametres.prolongation_heures), affectation.plafond_le
        )
        affectation.prolongations += 1
        affectation.alerte_echeance_le = None
        affectation.save(update_fields=["echeance_reexamen", "prolongations", "alerte_echeance_le"])
        detail = _("échéance prolongée au %(d)s : %(m)s") % {
            "d": timezone.localtime(affectation.echeance_reexamen).strftime("%d/%m/%Y %H:%M"),
            "m": motif,
        }
        _evenement(demande, "prolongation", demande.etat, demande.etat, acteur=acteur, detail=detail)
        from orders.services import evenement as evenement_commande

        evenement_commande(commande, "prolongation", detail[:200], acteur.get_username())
        return affectation


def surveiller_affectations(maintenant=None):
    """Alerte (sans annuler) les commandes issues de réservation dont le réexamen ou le plafond est dépassé."""
    maintenant = maintenant or timezone.now()
    en_cours = AffectationCommande.objects.filter(
        commande__annulee_le__isnull=True, commande__statut_logistique__in=ETATS_LOGISTIQUES_AFFECTES
    ).select_related("commande")
    echeances = plafonds = 0
    for a in en_cours.filter(echeance_reexamen__lte=maintenant, alerte_echeance_le__isnull=True):
        with transaction.atomic():  # drapeau et alerte ensemble : jamais de drapeau posé sans alerte
            # Échéance revérifiée dans l'UPDATE : une prolongation validée entre-temps n'est pas signalée à tort.
            if not AffectationCommande.objects.filter(
                pk=a.pk, alerte_echeance_le__isnull=True, echeance_reexamen__lte=maintenant
            ).update(alerte_echeance_le=maintenant):
                continue
            echeances += 1
            alerter(
                "reexamen",
                f"reexamen:{a.pk}:{a.prolongations}",
                _("Commande %(r)s (réservation) : réexamen dû, stock immobilisé.") % {"r": a.commande.reference},
            )
    for a in en_cours.filter(plafond_le__lte=maintenant, alerte_plafond_le__isnull=True):
        with transaction.atomic():
            if not AffectationCommande.objects.filter(pk=a.pk, alerte_plafond_le__isnull=True).update(
                alerte_plafond_le=maintenant
            ):
                continue
            plafonds += 1
            alerter(
                "plafond_affectation",
                f"plafond:{a.pk}",
                _("Commande %(r)s : plafond dépassé, décision requise (expédier ou annuler).")
                % {"r": a.commande.reference},
                NiveauAlerte.CRITIQUE,
            )
    return {"resa_reexamens_dus": echeances, "resa_plafonds_depasses": plafonds}


def affectations_a_reexaminer(maintenant=None):
    maintenant = maintenant or timezone.now()
    return AffectationCommande.objects.filter(
        commande__annulee_le__isnull=True,
        commande__statut_logistique__in=ETATS_LOGISTIQUES_AFFECTES,
        echeance_reexamen__lte=maintenant,
    )


# --- Suivi privé -------------------------------------------------------------------------------------


def jeton_valide(jeton):
    """JetonSuivi actif (non révoqué, non expiré) correspondant au jeton brut, ou None."""
    if not securite.configuration_complete() or not securite.jeton_bien_forme(jeton):
        return None
    return (
        JetonSuivi.objects.filter(empreinte__in=securite.empreintes_acceptees("jeton", jeton))
        .filter(revoque_le__isnull=True, expire_le__gt=timezone.now())
        .first()
    )


def demande_par_jeton(jeton):
    """Lecture seule. Jeton inconnu, révoqué ou expiré : None (réponse neutre côté vue)."""
    trouve = jeton_valide(jeton)
    return _demande_du_jeton(trouve.pk) if trouve else None


def _demande_du_jeton(jeton_id):
    """Demande d'un JetonSuivi encore actif, par sa clé (la session ne garde que cette clé, jamais le jeton)."""
    if not securite.configuration_complete() or not isinstance(jeton_id, int):
        return None
    maintenant = timezone.now()
    trouve = (
        JetonSuivi.objects.select_related("demande")
        .filter(pk=jeton_id, revoque_le__isnull=True, expire_le__gt=maintenant)
        .first()
    )
    if trouve is None:
        return None
    JetonSuivi.objects.filter(pk=trouve.pk).update(dernier_usage_le=maintenant)
    demande = trouve.demande
    if _echue(demande, maintenant) and expirer_une(demande.pk, maintenant):
        demande.refresh_from_db()
    return demande


def demande_par_jeton_id(jeton_id):
    return _demande_du_jeton(jeton_id)


def appareil_d_origine(demande, secret_appareil):
    if not demande.appareil_hmac or not secret_appareil:
        return False
    return any(
        securite.egal(demande.appareil_hmac, e) for e in securite.empreintes_acceptees("appareil", secret_appareil)
    )


@transaction.atomic
def renouveler_jeton(demande_id, *, acteur):
    """Rotation : révoque les jetons en cours et en émet un nouveau (lien perdu ou divulgué)."""
    demande = _verrouiller(demande_id)
    JetonSuivi.objects.filter(demande=demande, revoque_le__isnull=True).update(revoque_le=timezone.now())
    jeton = emettre_jeton(demande)
    _evenement(demande, "jeton_renouvele", demande.etat, demande.etat, acteur=acteur)
    return jeton


# --- Invariants ---------------------------------------------------------------------------------------


def verifier_invariants(variantes=None):
    """Retourne les écarts (sans rien corriger) : stock_reserve = réservations de commande actives
    + détentions de demande actives, et 0 <= stock_reserve <= stock_physique."""
    qs = Variante.objects.all() if variantes is None else Variante.objects.filter(pk__in=variantes)
    commandes = dict(
        Reservation.objects.filter(statut=StatutReservation.ACTIVE)
        .values("variante_id")
        .annotate(n=Sum("quantite"))
        .values_list("variante_id", "n")
    )
    demandes = dict(
        DetentionDemande.objects.filter(statut=StatutDetention.ACTIVE)
        .values("variante_id")
        .annotate(n=Sum("quantite"))
        .values_list("variante_id", "n")
    )
    ecarts = []
    for v in qs.filter(Q(stock_reserve__gt=0) | Q(pk__in=list(commandes) + list(demandes))).only(
        "pk", "sku", "stock_reserve", "stock_physique"
    ):
        attendu = commandes.get(v.pk, 0) + demandes.get(v.pk, 0)
        if v.stock_reserve != attendu or not 0 <= v.stock_reserve <= v.stock_physique:
            ecarts.append({"variante": v.pk, "sku": v.sku, "reserve": v.stock_reserve, "attendu": attendu})
    return ecarts


CHAMPS_PARAMETRES = (
    "mode_actif",
    "coffrets_reservables",
    "detention_minutes",
    "plafond_absolu_minutes",
    "max_actives_par_numero",
    "objectif_rappel_minutes",
    "quantite_max",
    "demandes_par_heure_reseau",
    "part_non_verifiee_pct",
    "quantite_verification_renforcee",
    "seuil_alerte_demandes_heure",
    "reexamen_heures",
    "prolongation_heures",
    "prolongations_max",
    "telephone_contact",
    "whatsapp_contact",
    "message_horaires",
)


def _instantane(parametres):
    return {c: getattr(parametres, c) for c in CHAMPS_PARAMETRES}


@transaction.atomic
def modifier_parametres(valeurs, *, acteur):
    """Modifie les paramètres sous verrou et historise avant/après. Les contraintes en base restent l'arbitre."""
    inconnus = set(valeurs) - set(CHAMPS_PARAMETRES)
    if inconnus:
        raise ValueError(f"paramètres inconnus : {sorted(inconnus)}")
    ParametresReservation.courant()
    parametres = ParametresReservation.objects.select_for_update().get(pk=1)
    avant = _instantane(parametres)
    for champ, valeur in valeurs.items():
        setattr(parametres, champ, valeur)
    apres = _instantane(parametres)
    if apres == avant:
        return parametres, False
    parametres.modifie_par = acteur
    parametres.full_clean()
    parametres.save()
    HistoriqueParametres.objects.create(avant=avant, apres=apres, auteur=acteur)
    journal.info("paramètres de réservation modifiés : %s", sorted(k for k in apres if apres[k] != avant[k]))
    return parametres, True


def etat_retour_arriere():
    return {
        "mode_actif": ParametresReservation.courant().mode_actif,
        "demandes_actives": DemandeReservation.objects.filter(etat__in=ETATS_ACTIFS).count(),
        "detentions_actives": DetentionDemande.objects.filter(statut=StatutDetention.ACTIVE).count(),
        "ecarts": verifier_invariants(),
    }


def retour_arriere(*, acteur=None, motif="Retour arrière technique du parcours de réservation"):
    """Désactive le parcours puis rend tout le stock détenu, demande par demande (une transaction chacune).

    Préalable obligatoire à `migrate demandes_resa zero` : sans lui, les unités détenues resteraient comptées
    dans `stock_reserve` après suppression des tables. Les demandes et leur historique sont conservés.
    """
    modifier_parametres({"mode_actif": False}, acteur=acteur)
    terminees = 0
    for pk in DemandeReservation.objects.filter(etat__in=ETATS_ACTIFS).values_list("pk", flat=True).iterator():
        with transaction.atomic():
            demande = _verrouiller(pk)
            if demande.etat in ETATS_ACTIFS:
                _terminer(demande, Etat.ANNULEE, motif, acteur, "retour arrière")
                terminees += 1
    etat = etat_retour_arriere()
    etat["terminees"] = terminees
    return etat
