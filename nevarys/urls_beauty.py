"""NÉVARYS BEAUTY — boutique publique. Aucune route staff ici."""

from django.urls import path

from core import views as core_views
from storefront import views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("healthz", core_views.healthz, name="healthz"),
    path("readyz", core_views.readyz, name="readyz"),
]

handler400 = "core.views.page_400"
handler403 = "core.views.page_403"
handler404 = "core.views.page_404"
handler500 = "core.views.page_500"
