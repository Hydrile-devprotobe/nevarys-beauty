"""Règles de diffusion des visuels.

BEAUTY : un dérivé n'est servi que si le visuel illustre un produit vendu
sur le marché actif ou une collection publiée. Tout le reste répond 404,
brouillons compris. WORKSHOP : l'équipe catalogue voit tous les visuels.
"""

from catalog.models import Collection, Produit, Statut, marche_actif


def visible_sur_beauty(media):
    marche = marche_actif()
    if Produit.objects.vendus(marche).filter(images__media=media).exists():
        return True
    return Collection.objects.filter(statut=Statut.PUBLIE, visuel=media).exists()


def visible_sur_workshop(user):
    return user.has_perm("accounts.gerer_catalogue") or user.has_perm("accounts.gerer_medias")
