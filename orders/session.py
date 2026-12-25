"""Commandes mémorisées dans la session du visiteur (reprise après départ vers le prestataire)."""


def memoriser_commande(request, commande):
    ids = [i for i in request.session.get("commandes", []) if i != str(commande.pk)]
    request.session["commandes"] = [str(commande.pk), *ids][:5]
