"""Services de stock : seul point d'écriture du stock physique.

La variante est verrouillée (SELECT … FOR UPDATE) pendant une transaction
courte ; le mouvement et le nouveau stock sont écrits ensemble.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext as _

from catalog.models import Variante

from .models import LotFournisseur, MouvementStock, TypeMouvement


def _libelle(auteur, libelle):
    return libelle or (auteur.get_username() if getattr(auteur, "pk", None) else "")


@transaction.atomic
def ajuster(variante_id, quantite, type_mouvement, motif, *, auteur=None, auteur_libelle="", lot=None):
    motif = (motif or "").strip()
    if not motif:
        raise ValidationError(_("Le motif est obligatoire."))
    if quantite == 0:
        raise ValidationError(_("La quantité doit être différente de zéro."))
    if type_mouvement not in TypeMouvement.values:
        raise ValidationError(_("Type de mouvement inconnu."))
    variante = Variante.objects.select_for_update().get(pk=variante_id)
    nouveau = variante.stock_physique + quantite
    if nouveau < variante.stock_reserve:
        raise ValidationError(
            _("Stock insuffisant : %(dispo)d disponible(s), %(reserve)d réservé(s).")
            % {"dispo": variante.disponible, "reserve": variante.stock_reserve}
        )
    variante.stock_physique = nouveau
    variante.save(update_fields=["stock_physique"])
    return MouvementStock.objects.create(
        variante=variante,
        type=type_mouvement,
        quantite=quantite,
        stock_apres=nouveau,
        motif=motif[:200],
        lot=lot,
        auteur=auteur if getattr(auteur, "pk", None) else None,
        auteur_libelle=_libelle(auteur, auteur_libelle),
    )


@transaction.atomic
def recevoir_lot(variante_id, numero, quantite, fournisseur, *, peremption=None, auteur=None):
    if quantite <= 0:
        raise ValidationError(_("La quantité reçue doit être positive."))
    variante = Variante.objects.select_for_update().get(pk=variante_id)
    if LotFournisseur.objects.filter(variante=variante, numero=numero).exists():
        raise ValidationError(_("Ce numéro de lot existe déjà pour ce SKU."))
    lot = LotFournisseur.objects.create(
        variante=variante,
        numero=numero,
        fournisseur=fournisseur,
        quantite_recue=quantite,
        quantite_restante=quantite,
        peremption=peremption,
    )
    ajuster(variante.pk, quantite, TypeMouvement.RECEPTION, f"Lot {numero} — {fournisseur}", auteur=auteur, lot=lot)
    return lot


def coherent(variante):
    """Le stock physique égale la somme du journal."""
    total = sum(variante.mouvements.values_list("quantite", flat=True))
    return total == Variante.objects.get(pk=variante.pk).stock_physique
