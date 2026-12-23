"""Contexte commun des pages BEAUTY, fourni par la couche vitrine sans que les applications métier l'importent
(E02 V02 §1, inversion de dépendance). NEVARYS_CONTEXTE_PAGE désigne la fonction qui le construit."""

from django.conf import settings
from django.utils.module_loading import import_string


def contexte_page(request, **extra):
    return import_string(settings.NEVARYS_CONTEXTE_PAGE)(request, **extra)
