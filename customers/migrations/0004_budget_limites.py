"""E02-A A02 V03 (V03-02) : ligne de budget des identités de limitation.

Migration de données additive : crée (une seule fois) la ligne cfg-budget avec le nombre exact d'identités existantes.
Aucune donnée n'est supprimée ni modifiée. Retour arrière : suppression de la seule ligne de budget.
"""

from django.db import migrations
from django.utils import timezone

PREFIXE_CONFIG = "cfg-"
CLE_BUDGET = "cfg-budget"


def initialiser_budget(apps, schema_editor):
    LimiteClient = apps.get_model("customers", "LimiteClient")
    if LimiteClient.objects.filter(cle=CLE_BUDGET).exists():
        return
    compte = LimiteClient.objects.exclude(cle__startswith=PREFIXE_CONFIG).count()
    LimiteClient.objects.create(cle=CLE_BUDGET, compteur=compte, debut=timezone.now())


def retirer_budget(apps, schema_editor):
    LimiteClient = apps.get_model("customers", "LimiteClient")
    LimiteClient.objects.filter(cle=CLE_BUDGET).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("customers", "0003_crm"),
    ]

    operations = [
        migrations.RunPython(initialiser_budget, retirer_budget),
    ]
