from django.conf import settings

BANDEAUX = {"local": "LOCAL", "recette": "RECETTE", "test": "TEST"}


def nevarys(request):
    """Contexte commun minimal : surface et bandeau d'environnement.

    Aucune adresse WORKSHOP n'est exposée aux gabarits BEAUTY.
    """
    return {
        "surface": getattr(request, "surface", None),
        "bandeau_environnement": BANDEAUX.get(settings.NEVARYS_ENV),
    }
