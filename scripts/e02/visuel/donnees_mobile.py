"""E02-J — données FICTIVES de la recette mobile
(base jetable dont le nom commence par `nevarys_mob`, jamais une autre).

    . env ; manage.py shell -c "exec(open('scripts/e02/visuel/donnees_mobile.py').read())"

Idempotent. Un coffret, une Box à composer et sa formule mensuelle, une collection et un article : les parcours
« Coffrets », « Box » et « Conseils » de l'application n'avaient aucune donnée dans la base de recette."""

from django.db import connection

from boxes.models import FormuleAbonnement, Periodicite
from catalog.models import ImageProduit, Marche, Nature, Produit, ZoneLivraison
from inventory.services import ajuster
from orders.tests.test_composition_d05 import creer_compose

assert connection.settings_dict["NAME"].startswith("nevarys_mob"), "base jetable de recette mobile exigée"

marche = Marche.objects.get(code="CM")
produits = Produit.objects.filter(statut="publie", nature=Nature.SIMPLE, images__isnull=False)
choix = [p.variantes.order_by("pk").first() for p in produits.distinct().order_by("nom")[:6]]
assert len(choix) == 6, "catalogue de recette absent"
for v in choix:  # stock fictif consommé par la recette précédente
    if v.stock_physique < 60:
        ajuster(v.pk, 60 - v.stock_physique, "correction", "Réassort de la recette mobile", auteur_libelle="recette")


def composer(slug, nom, accroche, nature, montant, composants, nb_choix=0):
    if Produit.objects.filter(slug=slug).exists():
        return Produit.objects.get(slug=slug)
    creer_compose(slug, slug.upper()[:32], composants, montant=montant, nature=nature, nb_choix=nb_choix, marche=marche)
    produit = Produit.objects.get(slug=slug)
    produit.nom, produit.accroche = nom, accroche
    produit.save()
    media = composants[0][0].produit.images.first().media
    ImageProduit.objects.filter(produit=produit).update(media=media)
    return produit


composer(
    "coffret-de-recette",
    "Coffret de recette",
    "Article fictif, base de test.",
    Nature.COFFRET,
    42000,
    [(choix[0], 1, False), (choix[1], 1, False)],
)
box = composer(
    "box-de-recette",
    "Box de recette",
    "Article fictif, base de test.",
    Nature.BOX,
    35000,
    [(v, 1, True) for v in choix[2:6]],
    nb_choix=3,
)
FormuleAbonnement.objects.get_or_create(
    box=box, periodicite=Periodicite.MENSUELLE, defaults={"libelle": "Chaque mois", "rappel_jours": 5}
)
print("données mobiles prêtes ; zones :", ZoneLivraison.objects.livrables(marche).count())
