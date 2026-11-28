from django.urls import path

from . import avis, campagnes, catalogue, commandes, medias, referentiels, reglages, stock, views

app_name = "workshop"

# Les routes précises d'abord ; « <slug:cle>/ » (modules à venir) en dernier.
urlpatterns = [
    path("", views.tableau, name="tableau"),
    path("catalogue/", catalogue.produits, name="produits"),
    path("catalogue/nouveau/", catalogue.nouveau, name="nouveau_produit"),
    path("catalogue/export/", catalogue.exporter, name="export_catalogue"),
    path("catalogue/<int:pk>/", catalogue.produit, name="produit"),
    path("catalogue/<int:pk>/apercu/", catalogue.apercu, name="apercu"),
    path("catalogue/<int:pk>/publier/", catalogue.publier, name="publier"),
    path("catalogue/<int:pk>/statut/", catalogue.changer_statut, name="changer_statut"),
    path("catalogue/<int:pk>/visuels/", catalogue.ajouter_visuel, name="ajouter_visuel"),
    path("catalogue/<int:pk>/visuels/<int:image_pk>/", catalogue.modifier_visuel, name="modifier_visuel"),
    path("avis/", avis.liste, name="avis"),
    path("avis/<int:pk>/", avis.detail, name="avis_detail"),
    path("referentiels/", referentiels.liste, name="referentiels"),
    path("referentiels/<str:genre>/nouveau/", referentiels.edition, name="referentiel_nouveau"),
    path("referentiels/<str:genre>/<int:pk>/", referentiels.edition, name="referentiel"),
    path("collections/", catalogue.collections, name="collections"),
    path("collections/nouvelle/", catalogue.nouvelle_collection, name="nouvelle_collection"),
    path("collections/<int:pk>/", catalogue.collection, name="collection"),
    path("medias/", medias.medias, name="medias"),
    path("medias/<uuid:cle>/", medias.media, name="media"),
    path("medias/<uuid:cle>/publier/", medias.publier, name="publier_media"),
    path("medias/<uuid:cle>/retirer/", medias.retirer, name="retirer_media"),
    path("campagnes/", campagnes.liste, name="campagnes"),
    path("campagnes/nouvelle/", campagnes.nouvelle, name="nouvelle_campagne"),
    path("campagnes/<int:pk>/", campagnes.detail, name="campagne"),
    path("campagnes/<int:pk>/apercu/", campagnes.apercu, name="apercu_campagne"),
    path("campagnes/<int:pk>/action/", campagnes.action, name="action_campagne"),
    path("stock/", stock.stock, name="stock"),
    path("stock/mouvements/", stock.mouvements, name="stock_mouvements"),
    path("stock/reservations/", stock.reservations, name="stock_reservations"),
    path("stock/lots/", stock.lots, name="stock_lots"),
    path("stock/<str:sku>/", stock.variante, name="stock_variante"),
    path("commandes/", commandes.liste, name="commandes"),
    path("commandes/<str:reference>/", commandes.detail, name="commande"),
    path("rapprochement/", commandes.rapprochement, name="rapprochement"),
    path("sav/", commandes.sav_liste, name="sav_liste"),
    path("sav/<str:numero>/", commandes.sav_detail, name="sav"),
    path("reglages/", reglages.reglages, name="reglages"),
    path("<slug:cle>/", views.section, name="section"),
]
