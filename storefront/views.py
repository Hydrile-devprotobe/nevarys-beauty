from django.shortcuts import render
from django.views.decorators.http import require_GET


@require_GET
def accueil(request):
    """Accueil provisoire : identité et promesses, sans donnée catalogue."""
    return render(request, "storefront/accueil.html")
