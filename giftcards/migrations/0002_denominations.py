from django.db import migrations

MONTANTS = (5000, 10000, 25000, 50000, 75000, 100000)  # D09 : valeurs de recette configurables par la Direction


def amorcer(apps, schema_editor):
    Denomination = apps.get_model("giftcards", "Denomination")
    for ordre, montant in enumerate(MONTANTS):
        Denomination.objects.get_or_create(montant=montant, defaults={"ordre": ordre, "actif": True})


class Migration(migrations.Migration):
    dependencies = [("giftcards", "0001_initial")]
    operations = [migrations.RunPython(amorcer, migrations.RunPython.noop)]
