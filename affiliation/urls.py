from django.urls import path

from retraits.views_affilie import retraits_affilie

from . import views

urlpatterns = [
    path("", views.presentation, name="affilies"),
    path("charte/", views.charte, name="affilie_charte"),
    path("candidater/", views.candidature, name="affilie_candidature"),
    path("connexion/", views.connexion, name="affilie_connexion"),
    path("connexion/code/", views.connexion_code, name="affilie_connexion_code"),
    path("mot-de-passe-oublie/", views.mot_de_passe_oublie, name="affilie_mot_de_passe_oublie"),
    path("reinitialiser/<str:jeton>/", views.reinitialiser, name="affilie_reinitialiser"),
    path("verifier-email/<str:jeton>/", views.verifier_email, name="affilie_verifier_email"),
    path("deconnexion/", views.deconnexion, name="affilie_deconnexion"),
    path("espace/", views.espace, name="affilie_espace"),
    path("liens/", views.liste_liens, name="affilie_liens"),
    path("liens/<int:pk>/revoquer/", views.revoquer, name="affilie_lien_revoquer"),
    path("statistiques/", views.statistiques, name="affilie_statistiques"),
    path("commissions/", views.commissions_affilie, name="affilie_commissions"),
    path("retraits/", retraits_affilie, name="affilie_retraits"),
    path("securite/", views.securite_compte, name="affilie_securite"),
    path(
        "securite/double-authentification/",
        views.double_authentification,
        name="affilie_double_authentification",
    ),
    path("aide/", views.aide, name="affilie_aide"),
]
