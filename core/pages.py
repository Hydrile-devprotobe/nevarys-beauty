"""Contexte commun des pages BEAUTY, fourni par la couche vitrine sans que les applications métier l'importent
(E02 V02 §1, inversion de dépendance). NEVARYS_CONTEXTE_PAGE désigne la fonction qui le construit."""

from django.conf import settings
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.module_loading import import_string


def contexte_page(request, **extra):
    return import_string(settings.NEVARYS_CONTEXTE_PAGE)(request, **extra)


def retour_panier(request):
    """Page du panier, ou son contenu seul quand la demande vient du tiroir (fenetre=1)."""
    suite = "?fenetre=1" if request.POST.get("fenetre") == "1" else ""
    return HttpResponseRedirect(reverse("panier") + suite)
