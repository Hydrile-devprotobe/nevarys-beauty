"""NÉVARYS BEAUTY — boutique publique. Aucune route staff ici."""

from django.urls import include, path

from core import views as core_views
from storefront import views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("boutique/", views.boutique, name="boutique"),
    path("collection/<slug:slug>/", views.collection, name="collection"),
    path("produit/<slug:slug>/", views.produit, name="produit"),
    path("medias/", include("media.urls")),
    path("api/catalog", views.api_catalogue, name="api_catalogue"),
    path("robots.txt", views.robots, name="robots"),
    path("healthz", core_views.healthz, name="healthz"),
    path("readyz", core_views.readyz, name="readyz"),
]

handler400 = "core.views.page_400"
handler403 = "core.views.page_403"
handler404 = "core.views.page_404"
handler500 = "core.views.page_500"
