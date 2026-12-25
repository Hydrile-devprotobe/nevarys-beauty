from django.urls import path

from . import views

app_name = "comptes"

urlpatterns = [
    path("connexion/", views.connexion, name="connexion"),
    path("verification/", views.verification, name="verification"),
    path("enrolement/", views.enrolement, name="enrolement"),
    path("mfa/", views.gestion_mfa, name="gestion_mfa"),
    path("passkeys/", views.passkeys, name="passkeys"),
    path("deconnexion/", views.deconnexion, name="deconnexion"),
    path("invitation/<str:jeton>/", views.invitation, name="invitation"),
]
