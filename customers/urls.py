from django.urls import path

from . import views

urlpatterns = [
    path("", views.tableau, name="compte"),
    path("inscription/", views.inscription, name="compte_inscription"),
    path("verification/", views.verification, name="compte_verification"),
    path("bienvenue/", views.bienvenue, name="compte_bienvenue"),
    path("connexion/", views.connexion, name="compte_connexion"),
    path("deconnexion/", views.deconnexion, name="compte_deconnexion"),
    path("mot-de-passe-oublie/", views.mot_de_passe_oublie, name="compte_mot_de_passe_oublie"),
    path("mot-de-passe-oublie/code/", views.reinitialisation_code, name="compte_reinitialisation_code"),
    path("mot-de-passe-oublie/nouveau/", views.reinitialisation, name="compte_reinitialisation"),
    path("profil/", views.profil, name="compte_profil"),
    path("adresses/", views.adresses, name="compte_adresses"),
    path("adresses/nouvelle/", views.adresse_modifier, name="compte_adresse_nouvelle"),
    path("adresses/<int:pk>/", views.adresse_modifier, name="compte_adresse_modifier"),
    path("adresses/<int:pk>/supprimer/", views.adresse_supprimer, name="compte_adresse_supprimer"),
    path("adresses/<int:pk>/defaut/", views.adresse_defaut, name="compte_adresse_defaut"),
    path("preferences/", views.preferences, name="compte_preferences"),
    path("securite/", views.securite, name="compte_securite"),
    path("securite/deconnecter-partout/", views.deconnecter_partout, name="compte_deconnecter_partout"),
    path("securite/mot-de-passe/", views.mot_de_passe, name="compte_mot_de_passe"),
    path("confidentialite/", views.confidentialite, name="compte_confidentialite"),
    path("confidentialite/export/", views.export, name="compte_export"),
    path("confidentialite/suppression/", views.suppression, name="compte_suppression"),
    path("confidentialite/suppression/code/", views.suppression_code, name="compte_suppression_code"),
    path("commandes/", views.commandes, name="compte_commandes"),
    path("favoris/", views.favoris, name="compte_favoris"),
    path("favoris/basculer/", views.favori_basculer, name="favori_basculer"),
]
