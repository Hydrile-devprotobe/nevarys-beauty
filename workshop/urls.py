from django.urls import path

from . import views

app_name = "workshop"

urlpatterns = [
    path("", views.tableau, name="tableau"),
    path("<slug:cle>/", views.section, name="section"),
]
