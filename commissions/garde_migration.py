"""Garde des retours arrière : jamais de suppression du ledger comme « retour arrière » réel (LOT 06, R-61).

Le retour arrière d'une migration qui crée le sous-ledger ou les retraits supprimerait des écritures financières.
Il n'est admis que sur une base de test (nom `test_*`) ou une COPIE de répétition (nom contenant `_copie`), ou par un
opérateur qui pose explicitement NEVARYS_RETOUR_ARRIERE_COPIE=oui sur une copie. Sur toute autre base : refusé, avec
la procédure de remplacement (sauvegarde, restauration d'une sauvegarde antérieure, compensation par écriture)."""

import os

from django.db import migrations


def refuser_retour_arriere(apps, schema_editor):
    nom = schema_editor.connection.settings_dict["NAME"] or ""
    if nom.startswith("test_") or "_copie" in nom or os.environ.get("NEVARYS_RETOUR_ARRIERE_COPIE") == "oui":
        return
    raise RuntimeError(
        f"Retour arrière refusé sur la base « {nom} » : il détruirait des écritures financières. Restaurez une "
        "sauvegarde antérieure ou corrigez par écriture compensatoire ; une copie de répétition doit avoir un nom "
        "contenant « _copie »."
    )


GARDE = migrations.RunPython(migrations.RunPython.noop, reverse_code=refuser_retour_arriere)
