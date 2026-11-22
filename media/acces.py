"""Règles de diffusion des visuels.

BEAUTY : un dérivé n'est servi que si le visuel est publié, toujours
documenté (droits non expirés) et rattaché à un contenu en ligne : produit
vendu sur le marché actif, collection publiée ou campagne d'accueil en cours.
Tout le reste répond 404, brouillons compris.
WORKSHOP : l'équipe catalogue et médias voit tous les visuels (aperçus).
"""

from catalog.models import Collection, Produit, Statut, marche_actif


def visible_sur_beauty(media):
    if not (media.est_publie and media.publiable):
        return False
    marche = marche_actif()
    if Produit.objects.vendus(marche).filter(images__media=media).exists():
        return True
    if Collection.objects.filter(statut=Statut.PUBLIE, visuel=media).exists():
        return True
    from campaigns.services import campagne_affichee

    campagne = campagne_affichee()
    return campagne is not None and campagne.visuel_id == media.pk


def visible_sur_workshop(user):
    return user.has_perm("accounts.gerer_catalogue") or user.has_perm("accounts.gerer_medias")
