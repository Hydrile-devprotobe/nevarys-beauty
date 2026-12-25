"""WORKSHOP : promotions, codes, ventes flash et bannières (D06). Droit ``gerer_promotions`` ; la validation
au-delà du seuil de remise exige ``valider_promotions`` (Direction). Chaque changement d'état est journalisé."""

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from operations.models import AuditEvent, journaliser
from promotions import services
from promotions.models import Banniere, Promotion, StatutPromotion, TypePromotion

from .catalogue import permission
from .formulaires import BanniereForm, PromotionForm

VUES = {
    "toutes": (None, _("Promotions"), "workshop:promotions"),
    "codes": (TypePromotion.CODE, _("Codes promotionnels"), "workshop:promotions_codes"),
    "flash": (TypePromotion.FLASH, _("Ventes flash"), "workshop:promotions_flash"),
}


def _liste(request, vue):
    type_, titre, _url = VUES[vue]
    promos = Promotion.objects.all()
    if type_:
        promos = promos.filter(type=type_)
    statut = request.GET.get("statut", "")
    if statut in StatutPromotion.values:
        promos = promos.filter(statut=statut)
    lignes = []
    affichees = list(promos[:200])
    usages = services.utilisations_par_promotion(affichees)
    for promo in affichees:
        lignes.append(
            {
                "promo": promo,
                "periode": promo.periode(),
                "usages": usages[promo.pk],
                "a_valider": promo.necessite_validation,
            }
        )
    return render(
        request,
        "workshop/promotions/liste.html",
        {
            "actif": {"toutes": "promotions", "codes": "promotions_codes", "flash": "promotions_flash"}[vue],
            "vue": vue,
            "titre": titre,
            "lignes": lignes,
            "statut": statut,
            "statuts": StatutPromotion.choices,
            "en_attente": Promotion.objects.filter(statut=StatutPromotion.A_VALIDER).count(),
            "peut_valider": request.user.has_perm("accounts.valider_promotions"),
            "seuil": settings.NEVARYS_PROMO_SEUIL_VALIDATION,
        },
    )


@require_http_methods(["GET"])
@permission("accounts.gerer_promotions")
def liste(request):
    return _liste(request, "toutes")


@require_http_methods(["GET"])
@permission("accounts.gerer_promotions")
def codes(request):
    return _liste(request, "codes")


@require_http_methods(["GET"])
@permission("accounts.gerer_promotions")
def flash(request):
    return _liste(request, "flash")


def _slug_unique(nom):
    base = slugify(nom)[:120] or "promotion"
    slug, n = base, 2
    while Promotion.objects.filter(slug=slug).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_promotions")
def edition(request, pk=None):
    promo = get_object_or_404(Promotion, pk=pk) if pk else None
    modifiable = promo is None or promo.statut in (StatutPromotion.BROUILLON, StatutPromotion.SUSPENDUE)
    initial = {}
    if promo is None and request.GET.get("type") in TypePromotion.values:
        initial["type"] = request.GET["type"]
    if promo is None and request.GET.get("niveau") in ("silver", "gold", "platinum"):
        initial["niveau_minimum"] = request.GET["niveau"]
    form = PromotionForm(request.POST or None, instance=promo, initial=initial)
    if request.method == "POST":
        if not modifiable:
            messages.error(request, _("Suspendez la promotion avant de la modifier."))
            return redirect("workshop:promotion", pk=promo.pk)
        if form.is_valid():
            with transaction.atomic():
                nouvelle = form.save(commit=False)
                if promo is None:
                    nouvelle.slug = _slug_unique(nouvelle.nom)
                    nouvelle.cree_par = request.user
                if nouvelle.type == TypePromotion.CODE and not nouvelle.code:
                    nouvelle.code = services.generer_code()
                if nouvelle.type != TypePromotion.CODE:
                    nouvelle.code = ""
                nouvelle.save()
                form.save_m2m()
                journaliser(
                    AuditEvent.Action.PROMOTION,
                    acteur=request.user,
                    cible=nouvelle,
                    evenement="creee" if promo is None else "modifiee",
                    type=nouvelle.type,
                )
            messages.success(request, _("Promotion enregistrée en brouillon."))
            return redirect("workshop:promotion", pk=nouvelle.pk)
    return render(
        request,
        "workshop/promotions/edition.html",
        {
            "actif": "promotions",
            "form": form,
            "promo": promo,
            "modifiable": modifiable,
            "usages": services.utilisations(promo) if promo else 0,
            "peut_valider": request.user.has_perm("accounts.valider_promotions"),
        },
    )


@require_POST
@permission("accounts.gerer_promotions")
def action(request, pk):
    """Machine d'états : brouillon → (a_valider) → active ⇄ suspendue. Le serveur décide, jamais le navigateur."""
    with transaction.atomic():
        promo = get_object_or_404(Promotion.objects.select_for_update(), pk=pk)
        demande = request.POST.get("action", "")
        if demande == "activer" and promo.statut in (StatutPromotion.BROUILLON, StatutPromotion.SUSPENDUE):
            if promo.type == TypePromotion.FLASH and not (promo.debut and promo.fin):
                messages.error(request, _("Une vente flash exige un début et une fin."))
            elif promo.necessite_validation and not request.user.has_perm("accounts.valider_promotions"):
                promo.statut = StatutPromotion.A_VALIDER
                promo.save(update_fields=["statut", "maj_le"])
                journaliser(AuditEvent.Action.PROMOTION, acteur=request.user, cible=promo, evenement="soumise")
                messages.info(request, _("Remise au-dessus du seuil : soumise à la validation de la Direction."))
            else:
                _activer(promo, request.user)
                messages.success(request, _("Promotion activée."))
        elif demande == "valider" and promo.statut == StatutPromotion.A_VALIDER:
            if not request.user.has_perm("accounts.valider_promotions"):
                messages.error(request, _("Seule la Direction peut valider cette promotion."))
            else:
                _activer(promo, request.user, validee=True)
                messages.success(request, _("Promotion validée et activée."))
        elif demande == "refuser" and promo.statut == StatutPromotion.A_VALIDER:
            if not request.user.has_perm("accounts.valider_promotions"):
                messages.error(request, _("Seule la Direction peut refuser cette promotion."))
            else:
                promo.statut = StatutPromotion.BROUILLON
                promo.save(update_fields=["statut", "maj_le"])
                journaliser(AuditEvent.Action.PROMOTION, acteur=request.user, cible=promo, evenement="refusee")
                messages.success(request, _("Promotion renvoyée en brouillon."))
        elif demande == "suspendre" and promo.statut in (StatutPromotion.ACTIVE, StatutPromotion.A_VALIDER):
            promo.statut = StatutPromotion.SUSPENDUE
            promo.save(update_fields=["statut", "maj_le"])
            journaliser(AuditEvent.Action.PROMOTION, acteur=request.user, cible=promo, evenement="suspendue")
            messages.success(request, _("Promotion suspendue : elle n'est plus appliquée."))
        else:
            messages.error(request, _("Cette action n'est pas possible pour l'état actuel de la promotion."))
    return redirect("workshop:promotion", pk=pk)


def _activer(promo, utilisateur, validee=False):
    promo.statut = StatutPromotion.ACTIVE
    if validee or promo.necessite_validation:
        promo.valide_par, promo.valide_le = utilisateur, timezone.now()
    promo.save()
    journaliser(
        AuditEvent.Action.PROMOTION,
        acteur=utilisateur,
        cible=promo,
        evenement="validee" if validee else "activee",
    )


# --- Bannières (W078) ---------------------------------------------------------------------------------------------


@require_http_methods(["GET"])
@permission("accounts.gerer_promotions")
def bannieres(request):
    return render(
        request,
        "workshop/promotions/bannieres.html",
        {
            "actif": "bannieres",
            "bannieres": Banniere.objects.select_related("promotion"),
            "affichee": services.banniere_active(),
        },
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_promotions")
def banniere(request, pk=None):
    objet = get_object_or_404(Banniere, pk=pk) if pk else None
    form = BanniereForm(request.POST or None, instance=objet)
    if request.method == "POST" and form.is_valid():
        enregistree = form.save()
        journaliser(
            AuditEvent.Action.PROMOTION,
            acteur=request.user,
            cible=enregistree,
            evenement="banniere_creee" if objet is None else "banniere_modifiee",
            active=enregistree.actif,
        )
        messages.success(request, _("Bannière enregistrée."))
        return redirect("workshop:bannieres")
    return render(request, "workshop/promotions/banniere.html", {"actif": "bannieres", "form": form, "objet": objet})


@require_POST
@permission("accounts.gerer_promotions")
def banniere_basculer(request, pk):
    objet = get_object_or_404(Banniere, pk=pk)
    objet.actif = not objet.actif
    objet.save(update_fields=["actif"])
    journaliser(
        AuditEvent.Action.PROMOTION, acteur=request.user, cible=objet, evenement="banniere_basculee", active=objet.actif
    )
    messages.success(request, _("Bannière activée.") if objet.actif else _("Bannière désactivée."))
    return redirect("workshop:bannieres")
