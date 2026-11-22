from django.urls import path

from . import views

app_name = "medias"

urlpatterns = [
    path("<uuid:cle>/<slug:empreinte>/<int:largeur>.webp", views.derive, name="derive"),
]
