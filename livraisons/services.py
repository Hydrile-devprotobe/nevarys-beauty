"""Services de livraison et d'encaissement à la livraison simulé (LOT 03, phase E).

Contrôles serveur systématiques : permission, état sous verrou, idempotence, séparation des personnes.
Ordre des verrous : Commande → Livraison → Encaissement → CorrectionEncaissement (→ Variante via inventory).
"""

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser
from orders import services as commandes
from orders.models import Canal, Commande, StatutLogistique, StatutPaiement

from .models import (
    CorrectionEncaissement,
    Coursier,
    Encaissement,
    Livraison,
    ModeDeclare,
    NatureEcart,
    Preuve,
    ResolutionEcart,
    Resultat,
    StatutCorrection,
    StatutEncaissement,
    StatutLivraison,
    TentativeLivraison,
)

# LOT 05 (R-51, revue M-8) : borne des montants saisis (évite un dépassement d'entier PostgreSQL, erreur 500).
MONTANT_MAX = 1_000_000_000

TENTATIVES_MAX = 3  # hypothèse pilote configurable en code, à valider par la logistique


class LivraisonRefusee(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def simulation_active():
    return bool(settings.NEVARYS_COD_SIMULATION)


def _exiger(acteur, perm):
    if not acteur.has_perm(perm):
        raise LivraisonRefusee("permission", _("Action non autorisée pour votre rôle."))
    from accounts import personnes

    try:
        personnes.exiger_identite(acteur)  # LOT 07 (R-63) : mode strict, compte rattaché à une personne
    except personnes.IdentiteRefusee as e:
        raise LivraisonRefusee(e.code, e.message) from None


def _dans(acteur, ids):
    """LOT 07 (R-63) : l'acteur est-il la même PERSONNE (pas seulement le même compte) qu'un des comptes de `ids` ?"""
    from accounts import personnes

    return any(personnes.memes_personnes(acteur.pk, i) for i in ids if i is not None)


def _texte(valeur, maximum):
    return " ".join((valeur or "").split())[:maximum]


def _verrouiller(commande_id):
    """Commande puis livraison (créée au besoin), dans l'ordre global."""
    commande = Commande.objects.select_for_update().get(pk=commande_id)
    livraison, _cree = Livraison.objects.get_or_create(commande=commande)
    livraison = Livraison.objects.select_for_update().get(pk=livraison.pk)
    return commande, livraison


def cod_attendu(commande):
    """Commande non payée issue d'une réservation : seul cas où un encaissement à la livraison est simulé."""
    return (
        simulation_active()
        and commande.canal == Canal.RESA
        and commande.statut_paiement == StatutPaiement.EN_ATTENTE
        and not commande.annulee_le
    )


def _evenement(commande, type_evt, libelle, acteur):
    commandes.evenement(commande, type_evt, libelle, acteur.get_username())


# --- Préparation ------------------------------------------------------------------------------------------


def verifier_articles(commande_id, *, acteur):
    _exiger(acteur, "accounts.traiter_expeditions")
    with transaction.atomic():
        commande, livraison = _verrouiller(commande_id)
        if commande.annulee_le or commande.statut_logistique != StatutLogistique.EN_PREPARATION:
            raise LivraisonRefusee("etat", _("Vérification possible seulement pendant la préparation."))
        if livraison.articles_verifies_le:
            return livraison
        livraison.articles_verifies_le, livraison.articles_verifies_par = timezone.now(), acteur
        livraison.save(update_fields=["articles_verifies_le", "articles_verifies_par", "maj_le"])
        _evenement(commande, "articles_verifies", _("Articles vérifiés"), acteur)
        journaliser(AuditEvent.Action.LIVRAISON, acteur=acteur, cible=commande, operation="articles_verifies")
    return livraison


def emballer(commande_id, *, acteur):
    _exiger(acteur, "accounts.traiter_expeditions")
    with transaction.atomic():
        commande, livraison = _verrouiller(commande_id)
        if commande.annulee_le or commande.statut_logistique != StatutLogistique.EN_PREPARATION:
            raise LivraisonRefusee("etat", _("Emballage possible seulement pendant la préparation."))
        if not livraison.articles_verifies_le:
            raise LivraisonRefusee("ordre", _("Vérifiez d'abord les articles."))
        if livraison.emballee_le:
            return livraison
        livraison.emballee_le, livraison.emballee_par = timezone.now(), acteur
        livraison.save(update_fields=["emballee_le", "emballee_par", "maj_le"])
        _evenement(commande, "emballee", _("Colis emballé"), acteur)
        journaliser(AuditEvent.Action.LIVRAISON, acteur=acteur, cible=commande, operation="emballee")
    return livraison


def affecter_coursier(commande_id, *, acteur, coursier_id):
    _exiger(acteur, "accounts.livrer_commandes")
    with transaction.atomic():
        commande, livraison = _verrouiller(commande_id)
        if commande.annulee_le or commande.statut_logistique not in (
            StatutLogistique.EN_PREPARATION,
            StatutLogistique.EXPEDIEE,
        ):
            raise LivraisonRefusee("etat", _("Affectation possible pendant la préparation ou la livraison."))
        if livraison.statut in (StatutLivraison.LIVREE, StatutLivraison.RETOUR, StatutLivraison.RETOURNEE):
            raise LivraisonRefusee("etat", _("Livraison terminée : aucune nouvelle affectation."))
        coursier = Coursier.objects.filter(pk=coursier_id, actif=True).first()
        if coursier is None:
            raise LivraisonRefusee("coursier", _("Livreur inconnu ou inactif."))
        avant = livraison.coursier.libelle if livraison.coursier else ""
        livraison.coursier, livraison.affectee_le = coursier, timezone.now()
        livraison.save(update_fields=["coursier", "affectee_le", "maj_le"])
        _evenement(commande, "coursier", _("Livreur affecté : %(c)s") % {"c": coursier.libelle}, acteur)
        journaliser(
            AuditEvent.Action.LIVRAISON,
            acteur=acteur,
            cible=commande,
            operation="coursier",
            avant=avant,
            apres=coursier.libelle,
        )
    return livraison


def pret_a_expedier(commande):
    """Lecture seule pour l'affichage ; l'expédition historique reste le point de contrôle (workshop/commandes)."""
    livraison = getattr(commande, "livraison", None)
    return bool(livraison and livraison.articles_verifies_le and livraison.emballee_le)


def controler_expedition(commande):
    """Sous le verrou de la Commande, avant l'expédition historique. Commande attendue en encaissement simulé :
    articles vérifiés, colis emballé et livreur affecté sont exigés (aucune remise d'argent sans traçabilité).
    Commande déjà payée : comportement historique inchangé (checklist facultative décidée par la Direction)."""
    if not cod_attendu(commande):
        return
    livraison = Livraison.objects.select_for_update().filter(commande=commande).first()
    if not pret_a_expedier(commande) or livraison is None or livraison.coursier_id is None:
        raise LivraisonRefusee(
            "preparation", _("Encaissement à la livraison : vérifiez les articles, emballez et affectez un livreur.")
        )


def controler_livraison_historique(commande):
    """« Marquer livrée » (écran historique) n'est admis que pour une livraison en cours sans encaissement à
    percevoir : après un échec, un retour ou pour un encaissement simulé, la remise passe par l'écran Livraisons."""
    livraison = Livraison.objects.select_for_update().filter(commande=commande).first()
    if livraison and livraison.statut != StatutLivraison.EN_COURS:
        raise LivraisonRefusee("etat", _("Livraison en échec ou en retour : utilisez l'écran Livraisons."))
    if Encaissement.objects.filter(commande=commande).exists():
        raise LivraisonRefusee(
            "etat", _("Encaissement à la livraison : enregistrez la remise depuis l'écran Livraisons.")
        )


def clore_livraison_historique(commande):
    Livraison.objects.filter(commande=commande, statut=StatutLivraison.EN_COURS).update(
        statut=StatutLivraison.LIVREE, maj_le=timezone.now()
    )


def noter_expedition(commande):
    """Appelé dans la transaction de l'expédition historique (Commande déjà verrouillée)."""
    livraison, _cree = Livraison.objects.get_or_create(commande=commande)
    Livraison.objects.filter(pk=livraison.pk).update(statut=StatutLivraison.EN_COURS, maj_le=timezone.now())
    if cod_attendu(commande):
        Encaissement.objects.get_or_create(commande=commande, defaults={"montant_du": commande.total})


# --- Tentatives, retour ------------------------------------------------------------------------------------


def enregistrer_tentative(commande_id, *, acteur, resultat, cle, preuve="", commentaire=""):
    """Une tentative par clé (double clic, réseau instable) ; le rejeu renvoie la tentative existante."""
    _exiger(acteur, "accounts.livrer_commandes")
    if resultat not in Resultat.values:
        raise LivraisonRefusee("resultat", _("Résultat inconnu."))
    if resultat == Resultat.LIVREE and preuve not in Preuve.values:
        raise LivraisonRefusee("preuve", _("Indiquez la preuve minimale de remise."))
    cle = _texte(cle, 64)
    if not cle:
        raise LivraisonRefusee("cle", _("Requête incomplète : rechargez la page."))
    with transaction.atomic():
        commande, livraison = _verrouiller(commande_id)
        existante = TentativeLivraison.objects.filter(cle_idempotence=cle).first()
        if existante:
            if existante.livraison_id != livraison.pk or existante.resultat != resultat:
                raise LivraisonRefusee("rejeu", _("Cette action a déjà été enregistrée différemment."))
            return existante
        if commande.annulee_le or commande.statut_logistique != StatutLogistique.EXPEDIEE:
            raise LivraisonRefusee("etat", _("Tentative possible seulement pour une commande expédiée."))
        if livraison.statut not in (StatutLivraison.EN_COURS, StatutLivraison.ECHEC):
            raise LivraisonRefusee("etat", _("Livraison déjà terminée ou en retour."))
        if livraison.coursier_id is None:
            raise LivraisonRefusee("coursier", _("Affectez d'abord un livreur."))
        numero = livraison.tentatives.count() + 1
        if numero > TENTATIVES_MAX:
            raise LivraisonRefusee("max", _("Nombre maximal de tentatives atteint : organisez le retour."))
        encaissement = Encaissement.objects.select_for_update().filter(commande=commande).first()
        paye = commande.statut_paiement == StatutPaiement.PAYE
        if resultat == Resultat.LIVREE and not paye and encaissement is None:
            # Ni paiement confirmé ni encaissement simulé : la livraison historique exige toujours le paiement.
            raise LivraisonRefusee("paiement", _("Remise impossible : paiement non confirmé."))
        tentative = TentativeLivraison.objects.create(
            livraison=livraison,
            numero=numero,
            resultat=resultat,
            preuve=preuve if resultat == Resultat.LIVREE else "",
            commentaire=_texte(commentaire, 120),
            par=acteur,
            cle_idempotence=cle,
        )
        if resultat == Resultat.LIVREE:
            if encaissement and encaissement.statut == StatutEncaissement.REFUSE:
                # Refus à une tentative précédente puis remise réussie : l'encaissement redevient dû, tracé.
                encaissement.statut = StatutEncaissement.DU
                encaissement.save(update_fields=["statut", "maj_le"])
                journaliser(
                    AuditEvent.Action.ENCAISSEMENT,
                    acteur=acteur,
                    cible=commande,
                    operation="refus_leve",
                    avant=StatutEncaissement.REFUSE,
                    apres=StatutEncaissement.DU,
                )
            livraison.statut = StatutLivraison.LIVREE
            commande.statut_logistique, commande.livree_le = StatutLogistique.LIVREE, timezone.now()
            commande.save(update_fields=["statut_logistique", "livree_le", "maj_le"])
            if paye:
                # Commande payée : effets historiques de la livraison (messages, points, parrainage).
                from loyalty import parrainage
                from loyalty import services as fidelite
                from operations.outbox import mettre_en_file

                mettre_en_file("livraison", f"livraison:{commande.pk}", commande.email, commande=str(commande.pk))
                fidelite.crediter_livraison(commande)
                parrainage.convertir(commande)
            # Non payée (simulation) : aucun point, aucune récompense, statut de paiement inchangé.
        else:
            livraison.statut = StatutLivraison.ECHEC
            if resultat == Resultat.REFUS and encaissement and encaissement.statut == StatutEncaissement.DU:
                encaissement.statut = StatutEncaissement.REFUSE
                encaissement.save(update_fields=["statut", "maj_le"])
        livraison.save(update_fields=["statut", "maj_le"])
        _evenement(
            commande,
            f"tentative_{resultat}",
            _("Tentative %(n)d : %(r)s") % {"n": numero, "r": tentative.get_resultat_display()},
            acteur,
        )
        journaliser(
            AuditEvent.Action.LIVRAISON, acteur=acteur, cible=commande, operation="tentative", resultat=resultat
        )
    return tentative


def organiser_retour(commande_id, *, acteur, motif):
    _exiger(acteur, "accounts.livrer_commandes")
    motif = _texte(motif, 200)
    if len(motif) < 5:
        raise LivraisonRefusee("motif", _("Indiquez le motif du retour."))
    with transaction.atomic():
        commande, livraison = _verrouiller(commande_id)
        if livraison.statut != StatutLivraison.ECHEC:
            raise LivraisonRefusee("etat", _("Retour possible seulement après une tentative échouée."))
        livraison.statut = StatutLivraison.RETOUR
        livraison.save(update_fields=["statut", "maj_le"])
        Encaissement.objects.filter(
            commande=commande, statut__in=[StatutEncaissement.DU, StatutEncaissement.REFUSE]
        ).update(statut=StatutEncaissement.RETOURNE, maj_le=timezone.now())
        _evenement(commande, "retour", _("Retour vers le dépôt : %(m)s") % {"m": motif[:120]}, acteur)
        journaliser(AuditEvent.Action.LIVRAISON, acteur=acteur, cible=commande, operation="retour", motif=motif)
    return livraison


def recevoir_retour(commande_id, *, acteur, conforme, motif):
    """Colis revenu au dépôt. Remise en stock seulement après contrôle conforme, motivée et tracée ;
    jamais automatique, jamais de remboursement automatique."""
    _exiger(acteur, "accounts.traiter_expeditions")
    motif = _texte(motif, 200)
    if len(motif) < 5:
        raise LivraisonRefusee("motif", _("Indiquez le résultat du contrôle."))
    from inventory import services as stock
    from inventory.models import TypeMouvement

    with transaction.atomic():
        commande, livraison = _verrouiller(commande_id)
        if livraison.statut != StatutLivraison.RETOUR:
            raise LivraisonRefusee("etat", _("Aucun retour en cours pour cette commande."))
        livraison.statut = StatutLivraison.RETOURNEE
        livraison.retour_recu_le, livraison.retour_recu_par = timezone.now(), acteur
        livraison.retour_remis_en_stock = bool(conforme)
        livraison.save(update_fields=["statut", "retour_recu_le", "retour_recu_par", "retour_remis_en_stock", "maj_le"])
        # R-49 : la commande ne reste plus « Expédiée » : elle est « Retournée au dépôt ». Ce changement ne touche NI le
        # paiement, NI un remboursement (axes séparés) ; aucune réexpédition de la même commande (le stock affecté a
        # été consommé à l'expédition) : un nouvel envoi passe par une nouvelle commande, décision de l'équipe.
        if commande.statut_logistique == StatutLogistique.EXPEDIEE:
            commande.statut_logistique = StatutLogistique.RETOURNEE
            commande.save(update_fields=["statut_logistique", "maj_le"])
        if conforme:
            for variante_id, quantite in _besoins(commande):
                stock.ajuster(
                    variante_id,
                    quantite,
                    TypeMouvement.RETOUR_INSPECTE,
                    f"Retour livraison {commande.reference} : {motif}",
                    auteur=acteur,
                )
        _evenement(
            commande,
            "retour_recu",
            _("Colis revenu : %(e)s") % {"e": _("remis en stock") if conforme else _("non remis en stock")},
            acteur,
        )
        journaliser(
            AuditEvent.Action.LIVRAISON,
            acteur=acteur,
            cible=commande,
            operation="retour_recu",
            conforme=bool(conforme),
            motif=motif,
        )
    return livraison


def _besoins(commande):
    """Unités physiques de toute la commande (coffret → composants), triées par variante : ordre des verrous."""
    from collections import Counter

    total = Counter()
    for ligne in commande.lignes.select_related("variante__produit"):
        total.update(commandes.besoins_de(ligne.variante, ligne.quantite, ligne.selection))
    return sorted(total.items())


# --- Encaissement simulé -----------------------------------------------------------------------------------


def _exiger_simulation():
    if not simulation_active():
        raise LivraisonRefusee("desactive", _("Paiement à la livraison non activé (décision B-16 en attente)."))


def _verrouiller_encaissement(commande_id):
    commande, livraison = _verrouiller(commande_id)
    encaissement = Encaissement.objects.select_for_update().filter(commande=commande).first()
    if encaissement is None:
        raise LivraisonRefusee("absent", _("Aucun encaissement à la livraison pour cette commande."))
    return commande, livraison, encaissement


def declarer(commande_id, *, acteur, montant, mode, reference="", cle):
    """Le livreur (ou la logistique) déclare ce qu'il a encaissé. Déclaration ≠ paiement : rien n'est marqué payé."""
    _exiger_simulation()
    _exiger(acteur, "accounts.declarer_encaissements")
    if mode not in ModeDeclare.values:
        raise LivraisonRefusee("mode", _("Mode d'encaissement inconnu."))
    if not isinstance(montant, int) or not 0 < montant <= MONTANT_MAX:
        raise LivraisonRefusee("montant", _("Montant entier en FCFA, supérieur à zéro et plausible."))
    cle = _texte(cle, 64)
    if not cle:
        raise LivraisonRefusee("cle", _("Requête incomplète : rechargez la page."))
    with transaction.atomic():
        commande, livraison, encaissement = _verrouiller_encaissement(commande_id)
        if encaissement.cle_declaration:
            if encaissement.cle_declaration == cle and encaissement.montant_declare == montant:
                return encaissement  # rejeu exact : aucun double encaissement
            raise LivraisonRefusee("double", _("Encaissement déjà déclaré : toute modification passe par la Finance."))
        if encaissement.statut != StatutEncaissement.DU:
            raise LivraisonRefusee(
                "etat", _("Rien à déclarer dans l'état « %(e)s ».") % {"e": encaissement.get_statut_display()}
            )
        if livraison.statut != StatutLivraison.LIVREE:
            raise LivraisonRefusee("livraison", _("Déclaration possible seulement après la remise au client."))
        encaissement.montant_declare, encaissement.mode_declare = montant, mode
        encaissement.reference_declaree = _texte(reference, 60)
        encaissement.declare_par, encaissement.declare_le = acteur, timezone.now()
        encaissement.cle_declaration = cle
        encaissement.statut = StatutEncaissement.DECLARE
        try:
            with transaction.atomic():
                encaissement.save()
        except IntegrityError as exc:
            raise LivraisonRefusee("double", _("Cette déclaration a déjà été utilisée.")) from exc
        _evenement(commande, "encaissement_declare", _("Encaissement déclaré (simulation, non vérifié)"), acteur)
        journaliser(
            AuditEvent.Action.ENCAISSEMENT,
            acteur=acteur,
            cible=commande,
            operation="declaration",
            montant=montant,
            mode=mode,
            simulation=True,
        )
    return encaissement


def _statut_selon_montants(encaissement, apres_correction=False):
    """Vérification : reçu = dû = déclaré. Après une correction approuvée (double validation, motif conservé),
    seul reçu = dû compte : une déclaration erronée du livreur reste tracée mais ne bloque plus l'encaissement."""
    if encaissement.montant_recu == encaissement.montant_du and (
        apres_correction or encaissement.montant_recu == encaissement.montant_declare
    ):
        return StatutEncaissement.VERIFIE
    return StatutEncaissement.ECART


def verifier(commande_id, *, acteur, montant_recu):
    """La Finance constate les fonds remis (caisse). Personne ne vérifie sa propre déclaration."""
    _exiger_simulation()
    _exiger(acteur, "accounts.gerer_encaissements")
    if not isinstance(montant_recu, int) or not 0 <= montant_recu <= MONTANT_MAX:
        raise LivraisonRefusee("montant", _("Montant entier en FCFA, plausible."))
    with transaction.atomic():
        commande, _l, encaissement = _verrouiller_encaissement(commande_id)
        if encaissement.statut != StatutEncaissement.DECLARE:
            raise LivraisonRefusee("etat", _("Vérification possible seulement pour un encaissement déclaré."))
        if _dans(acteur, [encaissement.declare_par_id]):
            raise LivraisonRefusee(
                "separation",
                _("Séparation des tâches : la personne qui a déclaré ne vérifie pas. Opération suspendue."),
            )
        encaissement.montant_recu = montant_recu
        encaissement.verifie_par, encaissement.verifie_le = acteur, timezone.now()
        encaissement.statut = _statut_selon_montants(encaissement)
        encaissement.save()
        _evenement(
            commande,
            "encaissement_verifie",
            _("Encaissement vérifié (simulation)")
            if encaissement.statut == StatutEncaissement.VERIFIE
            else _("Écart constaté à la vérification (simulation)"),
            acteur,
        )
        journaliser(
            AuditEvent.Action.ENCAISSEMENT,
            acteur=acteur,
            cible=commande,
            operation="verification",
            montant_recu=montant_recu,
            statut=encaissement.statut,
            simulation=True,
        )
    return encaissement


def rapprocher(commande_id, *, acteur, reference):
    """Rapprochement : une troisième personne (ni déclarant, ni vérificateur). Ne marque jamais la commande payée."""
    _exiger_simulation()
    _exiger(acteur, "accounts.gerer_encaissements")
    reference = _texte(reference, 60)
    if not reference:
        raise LivraisonRefusee("reference", _("Indiquez la référence du relevé ou du bordereau de caisse."))
    with transaction.atomic():
        commande, _l, encaissement = _verrouiller_encaissement(commande_id)
        if encaissement.statut != StatutEncaissement.VERIFIE:
            raise LivraisonRefusee("etat", _("Rapprochement possible seulement après vérification sans écart."))
        corrections = encaissement.corrections.filter(statut=StatutCorrection.APPROUVEE)
        exclus = {encaissement.declare_par_id, encaissement.verifie_par_id}
        exclus |= set(corrections.values_list("demandee_par_id", flat=True))
        exclus |= set(corrections.values_list("decidee_par_id", flat=True))  # le correcteur ne se rapproche pas
        if _dans(acteur, exclus):
            raise LivraisonRefusee(
                "separation",
                _("Séparation des tâches : le rapprochement revient à une autre personne. Opération suspendue."),
            )
        encaissement.rapproche_par, encaissement.rapproche_le = acteur, timezone.now()
        encaissement.reference_rapprochement = reference
        encaissement.statut = StatutEncaissement.RAPPROCHE
        encaissement.save()
        _evenement(commande, "encaissement_rapproche", _("Encaissement rapproché (simulation)"), acteur)
        journaliser(
            AuditEvent.Action.ENCAISSEMENT, acteur=acteur, cible=commande, operation="rapprochement", simulation=True
        )
    return encaissement


def demander_correction(commande_id, *, acteur, apres, motif):
    _exiger_simulation()
    _exiger(acteur, "accounts.gerer_encaissements")
    motif = _texte(motif, 200)
    if len(motif) < 10:
        raise LivraisonRefusee("motif", _("Motif détaillé obligatoire (10 caractères minimum)."))
    if not isinstance(apres, int) or not 0 <= apres <= MONTANT_MAX:
        raise LivraisonRefusee("montant", _("Montant entier en FCFA."))
    with transaction.atomic():
        commande, _l, encaissement = _verrouiller_encaissement(commande_id)
        if encaissement.statut not in (StatutEncaissement.ECART, StatutEncaissement.VERIFIE):
            raise LivraisonRefusee("etat", _("Correction possible sur un encaissement vérifié ou en écart."))
        if encaissement.corrections.filter(statut=StatutCorrection.DEMANDEE).exists():
            raise LivraisonRefusee("attente", _("Une correction attend déjà une décision."))
        if encaissement.resolutions.filter(statut=StatutCorrection.DEMANDEE).exists():
            raise LivraisonRefusee("attente", _("Une résolution d'écart attend déjà une décision."))
        if _dans(acteur, [encaissement.declare_par_id]):
            raise LivraisonRefusee(
                "separation",
                _("Séparation des tâches : le déclarant ne corrige pas son encaissement. Opération suspendue."),
            )
        correction = CorrectionEncaissement.objects.create(
            encaissement=encaissement, avant=encaissement.montant_recu, apres=apres, motif=motif, demandee_par=acteur
        )
        journaliser(
            AuditEvent.Action.ENCAISSEMENT,
            acteur=acteur,
            cible=commande,
            operation="correction_demandee",
            avant=encaissement.montant_recu,
            apres=apres,
            motif=motif,
        )
    return correction


def decider_correction(correction_id, *, acteur, approuver):
    _exiger_simulation()
    _exiger(acteur, "accounts.approuver_corrections")
    with transaction.atomic():
        commande_id = CorrectionEncaissement.objects.values_list("encaissement__commande_id", flat=True).get(
            pk=correction_id
        )
        commande, _l, encaissement = _verrouiller_encaissement(commande_id)
        correction = CorrectionEncaissement.objects.select_for_update().get(pk=correction_id)
        if correction.statut != StatutCorrection.DEMANDEE:
            raise LivraisonRefusee("etat", _("Correction déjà décidée."))
        if _dans(acteur, (correction.demandee_par_id, encaissement.declare_par_id, encaissement.verifie_par_id)):
            raise LivraisonRefusee(
                "separation",
                _("Séparation des tâches : demandeur, déclarant ou vérificateur ne décide pas. Opération suspendue."),
            )
        correction.decidee_par, correction.decidee_le = acteur, timezone.now()
        if approuver:
            if encaissement.statut not in (StatutEncaissement.ECART, StatutEncaissement.VERIFIE):
                raise LivraisonRefusee("etat", _("L'encaissement n'est plus corrigeable (écart clos ou rapproché)."))
            if encaissement.montant_recu != correction.avant:
                raise LivraisonRefusee("concurrence", _("Le montant a changé depuis la demande : refaites-la."))
            correction.statut = StatutCorrection.APPROUVEE
            encaissement.montant_recu = correction.apres
            encaissement.statut = _statut_selon_montants(encaissement, apres_correction=True)
            encaissement.save()
        else:
            correction.statut = StatutCorrection.REFUSEE
        correction.save()
        journaliser(
            AuditEvent.Action.ENCAISSEMENT,
            acteur=acteur,
            cible=commande,
            operation="correction_approuvee" if approuver else "correction_refusee",
            avant=correction.avant,
            apres=correction.apres,
        )
    return correction


# --- R-48 : résolution motivée des écarts (simulation) ------------------------------------------------------------


def demander_resolution_ecart(commande_id, *, acteur, nature, motif):
    """Demande de clôture d'un écart. Rien n'est marqué payé, aucune dette ni aucun remboursement n'est créé."""
    _exiger_simulation()
    _exiger(acteur, "accounts.gerer_encaissements")
    motif = _texte(motif, 200)
    if len(motif) < 20:
        raise LivraisonRefusee("motif", _("Motif détaillé obligatoire (20 caractères minimum)."))
    if nature not in NatureEcart.values:
        raise LivraisonRefusee("nature", _("Nature de résolution inconnue."))
    with transaction.atomic():
        commande, _l, encaissement = _verrouiller_encaissement(commande_id)
        if encaissement.statut != StatutEncaissement.ECART:
            raise LivraisonRefusee("etat", _("Résolution possible seulement pour un écart à traiter."))
        if encaissement.corrections.filter(statut=StatutCorrection.DEMANDEE).exists():
            raise LivraisonRefusee("attente", _("Une correction attend déjà une décision."))
        if encaissement.resolutions.filter(statut=StatutCorrection.DEMANDEE).exists():
            raise LivraisonRefusee("attente", _("Une résolution attend déjà une décision."))
        ecart = encaissement.ecart
        if not ecart:
            raise LivraisonRefusee("etat", _("Aucun écart à résoudre."))
        if nature == NatureEcart.EXCEDENT_A_RENDRE and ecart < 0:
            raise LivraisonRefusee("nature", _("Un manquant ne peut pas être traité comme un excédent."))
        if nature != NatureEcart.EXCEDENT_A_RENDRE and ecart > 0:
            raise LivraisonRefusee("nature", _("Un excédent se résout par une restitution manuelle."))
        if _dans(acteur, [encaissement.declare_par_id]):
            raise LivraisonRefusee(
                "separation",
                _("Séparation des tâches : le déclarant ne résout pas son écart. Opération suspendue."),
            )
        resolution = ResolutionEcart.objects.create(
            encaissement=encaissement, nature=nature, ecart=ecart, motif=motif, demandee_par=acteur
        )
        journaliser(
            AuditEvent.Action.ENCAISSEMENT,
            acteur=acteur,
            cible=commande,
            operation="resolution_demandee",
            nature=nature,
            ecart=ecart,
            motif=motif,
        )
    return resolution


def decider_resolution_ecart(resolution_id, *, acteur, approuver):
    _exiger_simulation()
    _exiger(acteur, "accounts.approuver_corrections")
    with transaction.atomic():
        commande_id = ResolutionEcart.objects.values_list("encaissement__commande_id", flat=True).get(pk=resolution_id)
        commande, _l, encaissement = _verrouiller_encaissement(commande_id)
        resolution = ResolutionEcart.objects.select_for_update().get(pk=resolution_id)
        if resolution.statut != StatutCorrection.DEMANDEE:
            raise LivraisonRefusee("etat", _("Résolution déjà décidée."))
        interdits = {resolution.demandee_par_id, encaissement.declare_par_id, encaissement.verifie_par_id}
        if _dans(acteur, interdits):
            raise LivraisonRefusee(
                "separation",
                _("Séparation des tâches : demandeur, déclarant ou vérificateur ne décide pas. Opération suspendue."),
            )
        resolution.decidee_par, resolution.decidee_le = acteur, timezone.now()
        if approuver:
            if encaissement.statut != StatutEncaissement.ECART or encaissement.ecart != resolution.ecart:
                raise LivraisonRefusee("concurrence", _("L'écart a changé depuis la demande : refaites-la."))
            resolution.statut = StatutCorrection.APPROUVEE
            encaissement.statut = StatutEncaissement.ECART_CLOS
            encaissement.save()
            _evenement(
                commande,
                "ecart_resolu",
                _("Écart d'encaissement résolu (simulation) : %(n)s") % {"n": resolution.get_nature_display()},
                acteur,
            )
        else:
            resolution.statut = StatutCorrection.REFUSEE
        resolution.save()
        journaliser(
            AuditEvent.Action.ENCAISSEMENT,
            acteur=acteur,
            cible=commande,
            operation="resolution_approuvee" if approuver else "resolution_refusee",
            nature=resolution.nature,
            ecart=resolution.ecart,
        )
    return resolution


# --- R-50 : la séparation des tâches peut-elle s'appliquer ? ----------------------------------------------------


def _comptes_autorises(permission):
    """Identifiants des comptes actifs ayant la permission (une requête par permission, pas par compte)."""
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Permission
    from django.db.models import Q

    app, _point, code = permission.partition(".")
    perm = Permission.objects.filter(content_type__app_label=app, codename=code)
    modele = get_user_model()
    return set(
        modele.objects.filter(is_active=True)
        .filter(Q(is_superuser=True) | Q(user_permissions__in=perm) | Q(groups__permissions__in=perm))
        .values_list("pk", flat=True)
    )


def personnes_distinctes(encaissement, permission, exclus):
    """Nombre de comptes actifs, autres que ceux déjà intervenus, qui ont la permission : 0 = opération suspendue
    faute de personnes distinctes (R-50). Aucun contrôle compensatoire n'est appliqué sans autorisation explicite."""
    from accounts import personnes

    # LOT 07 (R-63) : on compte des PERSONNES (deux comptes d'une même personne n'en font qu'une).
    interdites = {personnes.cle_personne(e) for e in exclus if e}
    return len({personnes.cle_personne(c) for c in _comptes_autorises(permission)} - interdites)


def diagnostic_separation(encaissement):
    """Pour l'écran Finance : ce qui est suspendu faute de personnes distinctes, sans rien contourner."""
    d, v = encaissement.declare_par_id, encaissement.verifie_par_id
    if encaissement.statut == StatutEncaissement.DECLARE:
        return personnes_distinctes(encaissement, "accounts.gerer_encaissements", [d]) == 0 and "verification"
    if encaissement.statut == StatutEncaissement.VERIFIE:
        exclus = {d, v}
        exclus |= set(
            encaissement.corrections.filter(statut=StatutCorrection.APPROUVEE).values_list("demandee_par_id", flat=True)
        )
        exclus |= set(
            encaissement.corrections.filter(statut=StatutCorrection.APPROUVEE).values_list("decidee_par_id", flat=True)
        )
        return personnes_distinctes(encaissement, "accounts.gerer_encaissements", exclus) == 0 and "rapprochement"
    if encaissement.statut == StatutEncaissement.ECART:
        return personnes_distinctes(encaissement, "accounts.approuver_corrections", [d, v]) == 0 and "decision"
    return False
