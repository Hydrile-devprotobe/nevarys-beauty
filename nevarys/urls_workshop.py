"""NÉVARYS WORKSHOP — portail interne, MFA obligatoire (StaffAccessMiddleware)."""

from django.contrib import admin
from django.urls import include, path

from core import views as core_views

# Ordre significatif : les sections WORKSHOP (« <slug>/ ») viennent en dernier.
urlpatterns = [
    path("affichage/theme/", core_views.theme_etude, name="theme_etude"),
    path("healthz", core_views.healthz, name="healthz"),
    path("readyz", core_views.readyz, name="readyz"),
    path("comptes/", include("accounts.urls")),
    path("admin/", admin.site.urls),
    # Mêmes chemins que BEAUTY pour que l'aperçu affiche les visuels (accès équipe).
    path("medias/", include("media.urls")),
    path("", include("workshop.urls")),
]

handler400 = "core.views.page_400"
handler403 = "core.views.page_403"
handler404 = "core.views.page_404"
handler500 = "core.views.page_500"
