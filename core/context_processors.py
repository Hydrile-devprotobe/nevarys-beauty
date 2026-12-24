from django.conf import settings

BANDEAUX = {"local": "LOCAL", "recette": "RECETTE", "test": "TEST"}


THEMES = ("imperial", "quiet")  # liste fermée ; le premier est le défaut


NIVEAUX_MOUVEMENT = ("essentiel", "standard", "immersif")  # absent : mode automatique (nv-mouvement.js)


def plateforme(request):
    if getattr(request, "surface", None) == "workshop":
        return "workshop"
    return "affilier" if getattr(request, "path", "").startswith("/affilies/") else "beauty"


def theme_choisi(request):
    """Préférence d'affichage lue dans un témoin, validée contre la liste fermée. N'ouvre aucun droit.
    Sans choix : le thème cible si la plateforme est activée (NEVARYS_THEMES_CIBLE), sinon Imperial Nocturne."""
    choix = request.COOKIES.get("nv_theme")
    if choix in THEMES:
        return choix
    return THEMES[1] if plateforme(request) in settings.NEVARYS_THEMES_CIBLE else THEMES[0]


def mouvement_choisi(request):
    """Niveau choisi, ou None en mode automatique. Le réglage système « réduire les animations » prime toujours."""
    choix = request.COOKIES.get("nv_mouvement")
    return choix if choix in NIVEAUX_MOUVEMENT else None


def nevarys(request):
    """Contexte commun minimal : surface et bandeau d'environnement.

    Aucune adresse WORKSHOP n'est exposée aux gabarits BEAUTY.
    """
    contexte = {
        "surface": getattr(request, "surface", None),
        "mouvement_nv": mouvement_choisi(request),
        "bandeau_environnement": BANDEAUX.get(settings.NEVARYS_ENV),
        "version_plateforme": "V" + ".".join(settings.NEVARYS_VERSION.split(".")[:2]),
    }
    if settings.NEVARYS_THEMES_ETUDE:
        contexte |= {"themes_etude": True, "theme_nv": theme_choisi(request)}
    if contexte["surface"] == "beauty":
        from entreprise.services import logo_public, profil_public

        profil = profil_public()
        from promotions.services import banniere_active

        contexte.update({"entreprise": profil, "logo_entreprise": logo_public(profil), "banniere": banniere_active()})
    return contexte
