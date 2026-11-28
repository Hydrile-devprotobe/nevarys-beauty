from .models import PreferenceAffichage, ProfilEntreprise


def profil_public():
    """Profil lu à chaque page BEAUTY (une requête indexée par clé primaire)."""
    return ProfilEntreprise.objects.select_related("logo").filter(pk=1).first() or ProfilEntreprise()


def logo_public(profil):
    """Le logo n'est affiché que s'il est publié (droits consignés) ; sinon le logo statique reste en place."""
    logo = profil.logo
    return logo if logo is not None and logo.statut == "publie" else None


def preference_de(user):
    return PreferenceAffichage.objects.filter(user=user).first() or PreferenceAffichage(user=user)
