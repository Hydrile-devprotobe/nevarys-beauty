"""Espaces légaux BEAUTY (D19) : six pages. Les textes viennent des politiques versionnées du marché ; tant qu'un
texte n'est pas validé juridiquement, la page l'affiche « provisoire » et jamais comme définitif. Aucun texte
juridique n'est inventé : une politique absente est annoncée comme telle. La page Cookies décrit les faits mesurés
(voir docs/v7/05-AUDIT-COOKIES-TRACEURS.md) et reste vraie tant que le test garde-fou passe."""

from django.http import Http404
from django.shortcuts import render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_GET

from catalog.models import marche_actif
from orders.models import Politique, TypePolitique

from .views import _contexte

ESPACES = {
    "cgv": (TypePolitique.CGV, _("Conditions générales de vente")),
    "cgu": (TypePolitique.CGU, _("Conditions générales d'utilisation")),
    "confidentialite": (TypePolitique.CONFIDENTIALITE, _("Politique de confidentialité")),
    "livraison": (TypePolitique.LIVRAISON, _("Politique de livraison")),
    "retours": (TypePolitique.RETOURS, _("Retours et remboursements")),
    "cookies": (None, _("Cookies et données")),
}


def _politique(type_):
    marche = marche_actif()
    if marche is None or type_ is None:
        return None
    return Politique.objects.filter(marche=marche, type=type_).order_by("-maj_le").first()


@require_GET
def hub(request):
    lignes = []
    for cle, (type_, titre) in ESPACES.items():
        p = _politique(type_)
        etat = "info" if cle == "cookies" else ("absent" if p is None else ("valide" if p.validee else "provisoire"))
        lignes.append({"cle": cle, "titre": titre, "etat": etat, "version": p.version if p else ""})
    return render(
        request,
        "storefront/legal/hub.html",
        {**_contexte(request), "lignes": lignes, "titre_page": _("Informations légales")},
    )


@require_GET
def espace(request, cle):
    if cle not in ESPACES:
        raise Http404
    type_, titre = ESPACES[cle]
    if cle == "cookies":
        return render(
            request, "storefront/legal/cookies.html", {**_contexte(request), "titre_page": titre, "titre": titre}
        )
    p = _politique(type_)
    return render(
        request,
        "storefront/legal/texte.html",
        {**_contexte(request), "politique": p, "titre": titre, "titre_page": titre, "cle": cle},
    )
