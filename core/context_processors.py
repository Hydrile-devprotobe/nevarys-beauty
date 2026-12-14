from django.conf import settings

BANDEAUX = {"local": "LOCAL", "recette": "RECETTE", "test": "TEST"}


def nevarys(request):
    """Contexte commun minimal : surface et bandeau d'environnement.

    Aucune adresse WORKSHOP n'est exposée aux gabarits BEAUTY.
    """
    contexte = {
        "surface": getattr(request, "surface", None),
        "bandeau_environnement": BANDEAUX.get(settings.NEVARYS_ENV),
        "version_plateforme": "V" + ".".join(settings.NEVARYS_VERSION.split(".")[:2]),
    }
    if contexte["surface"] == "beauty":
        from entreprise.services import logo_public, profil_public

        profil = profil_public()
        from promotions.services import banniere_active

        contexte.update({"entreprise": profil, "logo_entreprise": logo_public(profil), "banniere": banniere_active()})
    return contexte
