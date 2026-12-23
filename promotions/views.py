"""BEAUTY — /promotions/, détail d'une promotion, saisie du code au panier (B048, B094, B095)."""

from datetime import timedelta

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from catalog import vitrine
from catalog.models import marche_actif
from core.pages import contexte_page
from core.reseau import ip_client
from customers import services as comptes

from . import services
from .models import Promotion, StatutPromotion, TypePromotion


@never_cache
@require_POST
def code(request):
    """Applique ou retire un code. Les essais sont limités par adresse IP (pas d'énumération de codes)."""
    if request.POST.get("action") == "retirer":
        request.session.pop("code_promo", None)
        messages.info(request, _("Code retiré."))
        return redirect("panier")
    saisi = (request.POST.get("code") or "").strip().upper()[:30]
    ip, fenetre = ip_client(request), timedelta(minutes=10)
    from django.conf import settings

    if comptes.limite_atteinte("promo-code", ip, settings.NEVARYS_PROMO_ESSAIS_CODE, fenetre):
        messages.error(request, _("Trop d'essais. Réessayez dans quelques minutes."))
        return redirect("panier")
    if not saisi:
        messages.error(request, _("Saisissez un code."))
        return redirect("panier")
    comptes.compter("promo-code", ip, fenetre)
    request.session["code_promo"] = saisi  # l'évaluation du panier dit s'il est valable
    return redirect("panier")


@require_GET
def liste(request):
    maintenant = timezone.now()
    promos = list(services.publiques(maintenant))
    en_cours = [p for p in promos if p.periode(maintenant) == "en_cours"]
    a_venir = [p for p in promos if p.periode(maintenant) == "avenir"]
    return render(
        request,
        "promotions/liste.html",
        {**contexte_page(request), "en_cours": en_cours, "a_venir": a_venir, "titre_page": _("Promotions")},
    )


@require_GET
def detail(request, slug):
    maintenant = timezone.now()
    promotion = Promotion.objects.filter(slug=slug, statut=StatutPromotion.ACTIVE, public=True).first()
    if promotion is None or (promotion.fin and promotion.fin <= maintenant):
        raise Http404
    marche = marche_actif()
    categories = set(promotion.categories.values_list("pk", flat=True))
    produits_ids = set(promotion.produits.values_list("pk", flat=True))
    concernes = []
    if promotion.type != TypePromotion.CODE or promotion.afficher_code:
        for p in vitrine.produits(marche):
            if not categories and not produits_ids or p.pk in produits_ids or p.categorie_id in categories:
                concernes.append(p)
            if len(concernes) >= 24:
                break
    return render(
        request,
        "promotions/detail.html",
        {
            **contexte_page(request),
            "promotion": promotion,
            "periode": promotion.periode(maintenant),
            "produits": concernes,
            "perimetre": bool(categories or produits_ids),
            "restantes": (promotion.limite_globale - services.utilisations(promotion))
            if promotion.limite_globale
            else None,
            "titre_page": promotion.nom,
        },
    )
