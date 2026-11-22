"""Cycle de vie d'une campagne : brouillon → programmée → en cours → terminée,
ou retirée. Chaque programmation, publication et retrait est journalisé.

Affichage public : ``campagne_affichee`` renvoie la campagne en cours de
l'emplacement seulement si sa destination est toujours éligible et son
visuel toujours publié ; sinon BEAUTY affiche le contenu permanent. Aucun
cache serveur : la requête est indexée et un cache par processus Gunicorn
ne pourrait pas être invalidé dans les autres workers à la publication ou
au retrait. La bascule a donc lieu exactement à l'heure prévue.
"""

from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from catalog import vitrine
from catalog.models import Produit, Statut, marche_actif
from operations.models import AuditEvent, journaliser

from .models import Campagne, Emplacement, StatutCampagne


class CampagneRefusee(ValidationError):
    def __init__(self, raisons):
        self.raisons = list(raisons)
        super().__init__(self.raisons)


def destination_eligible(campagne, marche=None):
    marche = marche or marche_actif()
    if campagne.collection_id:
        collection = campagne.collection
        if collection.statut != Statut.PUBLIE:
            return False
        _obj, produits = vitrine.collection(marche, collection.slug)
        return bool(produits)
    return Produit.objects.vendus(marche).filter(pk=campagne.produit_id).exists()


def chevauchements(campagne):
    return (
        Campagne.objects.filter(
            emplacement=campagne.emplacement,
            statut=StatutCampagne.PROGRAMMEE,
            debut__lt=campagne.fin,
            fin__gt=campagne.debut,
        )
        .exclude(pk=campagne.pk)
        .order_by("debut")
    )


def controles(campagne, maintenant=None):
    """Raisons qui empêchent la programmation (liste vide si conforme)."""
    maintenant = maintenant or timezone.now()
    raisons = []
    if not campagne.titre.strip():
        raisons.append(_("Titre éditorial manquant."))
    if campagne.visuel_id is None:
        raisons.append(_("Visuel manquant."))
    elif not campagne.visuel.utilisable_en_campagne:
        raisons.append(_("Visuel non conforme : texte alternatif, source, droits et usage « campagnes » requis."))
    if not (campagne.collection_id or campagne.produit_id):
        raisons.append(_("Destination manquante."))
    elif not destination_eligible(campagne):
        raisons.append(
            _("Destination non éligible : la collection doit être publiée avec au moins un produit en vente.")
            if campagne.collection_id
            else _("Destination non éligible : le produit doit être publié et vendu au Cameroun.")
        )
    if campagne.debut and campagne.fin:
        if campagne.fin <= campagne.debut:
            raisons.append(_("La fin doit être après le début."))
        elif campagne.fin <= maintenant:
            raisons.append(_("La période est déjà terminée."))
        else:
            for autre in chevauchements(campagne):
                raisons.append(
                    _("Chevauchement avec « %(nom)s » (%(debut)s → %(fin)s, heure de Douala).")
                    % {
                        "nom": autre.nom,
                        "debut": timezone.localtime(autre.debut).strftime("%d/%m/%Y %H:%M"),
                        "fin": timezone.localtime(autre.fin).strftime("%d/%m/%Y %H:%M"),
                    }
                )
    return raisons


def programmer(campagne, acteur, *, maintenant=None):
    """Programme la période saisie ; le visuel est publié s'il ne l'est pas."""
    from media.services import publier

    maintenant = maintenant or timezone.now()
    try:
        with transaction.atomic():
            campagne = (
                Campagne.objects.select_for_update(of=("self",))
                .select_related("visuel", "collection")
                .get(pk=campagne.pk)
            )
            if campagne.statut != StatutCampagne.BROUILLON:
                raise CampagneRefusee([_("Seule une campagne en brouillon peut être programmée.")])
            raisons = controles(campagne, maintenant)
            if raisons:
                raise CampagneRefusee(raisons)
            publier(campagne.visuel, acteur)
            campagne.statut = StatutCampagne.PROGRAMMEE
            campagne.programmee_le = maintenant
            campagne.save(update_fields=["statut", "programmee_le", "maj_le"])
            en_cours = campagne.debut <= maintenant
            journaliser(
                AuditEvent.Action.CAMPAGNE_PUBLIEE if en_cours else AuditEvent.Action.CAMPAGNE_PROGRAMMEE,
                acteur=acteur,
                cible=campagne,
                debut=campagne.debut.isoformat(),
                fin=campagne.fin.isoformat(),
                emplacement=campagne.emplacement,
                visuel=str(campagne.visuel.cle),
                destination=campagne.chemin_destination(),
            )
    except IntegrityError as exc:  # course entre deux programmations : contrainte d'exclusion
        raise CampagneRefusee([_("Chevauchement avec une autre campagne programmée sur cet emplacement.")]) from exc
    return campagne


def publier_maintenant(campagne, acteur, *, maintenant=None):
    """Avance le début à maintenant puis programme : l'accueil change aussitôt."""
    maintenant = (maintenant or timezone.now()).replace(microsecond=0)
    if campagne.statut != StatutCampagne.BROUILLON:
        raise CampagneRefusee([_("Seule une campagne en brouillon peut être publiée.")])
    if campagne.debut > maintenant:
        Campagne.objects.filter(pk=campagne.pk).update(debut=maintenant)
        campagne.debut = maintenant
    return programmer(campagne, acteur, maintenant=maintenant)


@transaction.atomic
def deprogrammer(campagne, acteur, *, maintenant=None):
    """Campagne à venir repassée en brouillon pour modification."""
    maintenant = maintenant or timezone.now()
    campagne = Campagne.objects.select_for_update().get(pk=campagne.pk)
    if campagne.statut != StatutCampagne.PROGRAMMEE or campagne.debut <= maintenant:
        raise CampagneRefusee([_("Seule une campagne pas encore commencée peut être déprogrammée.")])
    campagne.statut = StatutCampagne.BROUILLON
    campagne.save(update_fields=["statut", "maj_le"])
    journaliser(AuditEvent.Action.CAMPAGNE_MODIFIEE, acteur=acteur, cible=campagne, etape="deprogrammee")
    return campagne


@transaction.atomic
def retirer(campagne, acteur, motif, *, maintenant=None):
    """Retrait immédiat : l'accueil revient au contenu permanent."""
    maintenant = maintenant or timezone.now()
    motif = (motif or "").strip()
    if not motif:
        raise CampagneRefusee([_("Indiquez le motif du retrait.")])
    campagne = Campagne.objects.select_for_update().get(pk=campagne.pk)
    if campagne.statut != StatutCampagne.PROGRAMMEE or campagne.fin <= maintenant:
        raise CampagneRefusee([_("Seule une campagne programmée ou en cours peut être retirée.")])
    etait_en_cours = campagne.debut <= maintenant
    campagne.statut = StatutCampagne.RETIREE
    campagne.retiree_le = maintenant
    campagne.motif_retrait = motif[:300]
    champs = ["statut", "retiree_le", "motif_retrait", "maj_le"]
    if etait_en_cours:
        campagne.fin = max(maintenant, campagne.debut + timedelta(seconds=1))
        champs.append("fin")
    campagne.save(update_fields=champs)
    journaliser(
        AuditEvent.Action.CAMPAGNE_RETIREE,
        acteur=acteur,
        cible=campagne,
        motif=campagne.motif_retrait,
        etait_en_cours=etait_en_cours,
    )
    return campagne


def campagne_en_periode(maintenant=None, emplacement=Emplacement.ACCUEIL):
    maintenant = maintenant or timezone.now()
    return (
        Campagne.objects.filter(
            emplacement=emplacement, statut=StatutCampagne.PROGRAMMEE, debut__lte=maintenant, fin__gt=maintenant
        )
        .select_related("visuel", "collection", "produit")
        .first()
    )


def campagne_affichee(maintenant=None, emplacement=Emplacement.ACCUEIL):
    """Campagne visible sur BEAUTY, ou None : repli sur le contenu permanent."""
    campagne = campagne_en_periode(maintenant, emplacement)
    if campagne is None:
        return None
    visuel = campagne.visuel
    if not (visuel.est_publie and visuel.publiable) or not destination_eligible(campagne):
        return None
    return campagne


def prochaine_transition(maintenant=None, emplacement=Emplacement.ACCUEIL):
    """Prochain changement d'affichage prévu (fin en cours ou prochain début)."""
    maintenant = maintenant or timezone.now()
    actives = Campagne.objects.filter(emplacement=emplacement, statut=StatutCampagne.PROGRAMMEE)
    fins = actives.filter(debut__lte=maintenant, fin__gt=maintenant).values_list("fin", flat=True)
    debuts = actives.filter(debut__gt=maintenant).order_by("debut").values_list("debut", flat=True)[:1]
    candidats = [*fins, *debuts]
    return min(candidats) if candidats else None
