from django.urls import path

from . import views

urlpatterns = [
    path("", views.presentation, name="affilies"),
    path("charte/", views.charte, name="affilie_charte"),
    path("candidater/", views.candidature, name="affilie_candidature"),
    path("connexion/", views.connexion, name="affilie_connexion"),
    path("deconnexion/", views.deconnexion, name="affilie_deconnexion"),
    path("espace/", views.espace, name="affilie_espace"),
    path("liens/", views.liste_liens, name="affilie_liens"),
    path("liens/<int:pk>/revoquer/", views.revoquer, name="affilie_lien_revoquer"),
    path("statistiques/", views.statistiques, name="affilie_statistiques"),
    path("securite/", views.securite_compte, name="affilie_securite"),
    path("aide/", views.aide, name="affilie_aide"),
]
