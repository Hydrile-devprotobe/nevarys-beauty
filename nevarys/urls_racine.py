"""URLconf de repli, jamais routée : sert aux réponses d'hôte refusé (400)."""

urlpatterns = []

handler400 = "core.views.hote_refuse"
handler404 = "core.views.sonde_404"
handler500 = "core.views.sonde_500"
