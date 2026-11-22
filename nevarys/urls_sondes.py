"""Hôtes de sonde (conteneur, réseau privé) : disponibilité uniquement."""

from django.urls import path

from core import views

urlpatterns = [
    path("healthz", views.healthz, name="healthz"),
    path("readyz", views.readyz, name="readyz"),
    path("metriques", views.metriques, name="metriques"),
]

handler404 = "core.views.sonde_404"
handler500 = "core.views.sonde_500"
