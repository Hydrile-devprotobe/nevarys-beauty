"""Remet à dix unités le stock FICTIF consommé par recette_beauty.js (base d'audit locale jetable).

manage.py shell -c "exec(open('scripts/e02/visuel/reassort.py').read())"
"""

from catalog.models import Variante
from inventory.services import ajuster

ARTICLES = Variante.objects.filter(sku__in=["KALY-01", "LAT-HAYAATI-100"])
for v in ARTICLES.filter(stock_physique__lt=10):
    ajuster(v.pk, 10 - v.stock_physique, "correction", "Réassort de la recette locale", auteur_libelle="recette")
print({v.sku: v.stock_physique for v in ARTICLES.all()})
