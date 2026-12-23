"""Règles des avis : éligibilité, dépôt, modération, réponse, moyenne."""

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count
from django.utils import timezone
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser
from orders.models import StatutLogistique, StatutPaiement

from .models import Avis, StatutAvis


class AvisRefuse(Exception):
    pass


def commande_evaluable(commande):
    """Preuve d'achat : commande payée ET livrée. Aucune autre commande ne peut recevoir d'avis."""
    return commande.statut_paiement == StatutPaiement.PAYE and commande.statut_logistique == StatutLogistique.LIVREE


def etat_des_lignes(commande):
    """[(ligne, avis|None, peut_deposer)] pour la page de suivi."""
    evaluable = commande_evaluable(commande)
    lignes = list(commande.lignes.select_related("avis").all())
    resultat = []
    for ligne in lignes:
        avis = getattr(ligne, "avis", None)
        resultat.append((ligne, avis, evaluable and avis is None))
    return resultat


def auteur_affiche(commande):
    """Prénom et initiale du nom (« Aïcha N. ») : jamais le nom complet, ni l'e-mail, ni le téléphone."""
    mots = commande.nom.split()
    if len(mots) >= 2:
        return f"{mots[0]} {mots[-1][0].upper()}."
    return mots[0] if mots else _("Client")


def deposer(ligne, note, titre="", texte="", client=None):
    commande = ligne.commande
    if not commande_evaluable(commande):
        raise AvisRefuse(_("Vous pourrez donner votre avis une fois la commande livrée."))
    if not 1 <= int(note) <= 5:
        raise AvisRefuse(_("Choisissez une note de 1 à 5."))
    try:
        with transaction.atomic():
            return Avis.objects.create(
                ligne=ligne,
                produit=ligne.variante.produit,
                client=client if (client is not None and commande.client_id == client.pk) else commande.client,
                auteur=auteur_affiche(commande),
                note=int(note),
                titre=" ".join(titre.split())[:80],
                texte=texte.strip()[:1500],
            )
    except IntegrityError:
        raise AvisRefuse(_("Un avis existe déjà pour cet article.")) from None


def publier(avis, utilisateur):
    avis.statut, avis.motif = StatutAvis.PUBLIE, ""
    avis.modere_le, avis.modere_par = timezone.now(), utilisateur
    avis.save(update_fields=["statut", "motif", "modere_le", "modere_par"])
    journaliser(
        AuditEvent.Action.AVIS_MODERE, acteur=utilisateur, cible=avis, decision="publie", produit=avis.produit_id
    )


def refuser(avis, utilisateur, motif, retrait=False):
    motif = " ".join((motif or "").split())[:200]
    if not motif:
        raise AvisRefuse(_("Indiquez le motif."))
    avis.statut = StatutAvis.RETIRE if retrait else StatutAvis.REFUSE
    avis.motif, avis.modere_le, avis.modere_par = motif, timezone.now(), utilisateur
    avis.save(update_fields=["statut", "motif", "modere_le", "modere_par"])
    journaliser(
        AuditEvent.Action.AVIS_MODERE, acteur=utilisateur, cible=avis, decision=avis.statut, produit=avis.produit_id
    )


def repondre(avis, utilisateur, texte):
    texte = (texte or "").strip()
    if avis.statut != StatutAvis.PUBLIE:
        raise AvisRefuse(_("On ne répond qu'à un avis publié."))
    if not texte:
        raise AvisRefuse(_("Saisissez la réponse."))
    avis.reponse, avis.reponse_le, avis.reponse_par = texte[:800], timezone.now(), utilisateur
    avis.save(update_fields=["reponse", "reponse_le", "reponse_par"])
    journaliser(AuditEvent.Action.AVIS_REPONDU, acteur=utilisateur, cible=avis, produit=avis.produit_id)


def resume(produit):
    """(moyenne arrondie à 0,1 ou None, nombre d'avis publiés). La moyenne n'est montrée qu'à partir du minimum."""
    donnees = Avis.objects.filter(produit=produit, statut=StatutAvis.PUBLIE).aggregate(m=Avg("note"), n=Count("id"))
    n = donnees["n"]
    moyenne = (
        round(donnees["m"], 1) if donnees["m"] is not None and n >= settings.NEVARYS_AVIS_MINIMUM_MOYENNE else None
    )
    return moyenne, n


def noter(produits):
    """Pose nb_avis et note_moyenne (None sous le minimum) sur une liste de produits, en une seule requête."""
    produits = list(produits)
    lignes = (
        Avis.objects.filter(produit__in=produits, statut=StatutAvis.PUBLIE)
        .values("produit_id")
        .annotate(m=Avg("note"), n=Count("id"))
        .order_by()
    )
    resumes = {ligne["produit_id"]: ligne for ligne in lignes}
    for p in produits:
        ligne = resumes.get(p.pk)
        p.nb_avis = ligne["n"] if ligne else 0
        p.note_moyenne = round(ligne["m"], 1) if p.nb_avis >= settings.NEVARYS_AVIS_MINIMUM_MOYENNE else None
        p.note_etoiles = round(p.note_moyenne) if p.note_moyenne else 0
    return produits


def produits_bien_notes(minimum):
    """Identifiants des produits dont la moyenne est affichée (assez d'avis) et atteint le minimum demandé."""
    return list(
        Avis.objects.filter(statut=StatutAvis.PUBLIE)
        .values("produit_id")
        .annotate(m=Avg("note"), n=Count("id"))
        .filter(n__gte=settings.NEVARYS_AVIS_MINIMUM_MOYENNE, m__gte=minimum)
        .order_by()
        .values_list("produit_id", flat=True)
    )


def publies(produit, limite=20):
    return list(Avis.objects.filter(produit=produit, statut=StatutAvis.PUBLIE)[:limite])
