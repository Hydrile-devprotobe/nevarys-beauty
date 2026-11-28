"""BEAUTY — espace NÉVARYS PRIVILÈGE du compte client (B088–B093). Données strictement personnelles."""

from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from customers.views import _page, connexion_requise
from promotions.models import Promotion, StatutPromotion

from . import parrainage as parrainages
from . import services
from .models import RANG, Niveau, ParametresFidelite, Parrainage, Recompense, TransactionPoints


def _contexte(request):
    parametres = ParametresFidelite.charger()
    client = request.client
    return {
        "parametres": parametres,
        "solde": services.solde(client),
        "progression": services.progression(client),
        "section": "fidelite",
    }


def _bons(client):
    from promotions import services as promos

    maintenant = timezone.now()
    bons = Promotion.objects.filter(reserve_a__iexact=client.email, statut=StatutPromotion.ACTIVE, fin__gt=maintenant)
    return [b for b in bons.order_by("fin") if promos.utilisations(b) == 0]


@connexion_requise
@require_http_methods(["GET"])
def club(request):
    contexte = _contexte(request)
    points, echeance = services.expire_bientot(request.client)
    return _page(
        request,
        "loyalty/club.html",
        {
            **contexte,
            "titre_page": _("NÉVARYS PRIVILÈGE"),
            "valeur_solde": contexte["solde"] * contexte["parametres"].valeur_point,
            "bientot": points,
            "echeance": echeance,
            "bons": _bons(request.client),
            "dernieres": TransactionPoints.objects.filter(client=request.client)[:5],
        },
    )


@connexion_requise
@require_http_methods(["GET"])
def historique(request):
    page = Paginator(TransactionPoints.objects.filter(client=request.client).select_related("commande"), 15)
    return _page(
        request,
        "loyalty/historique.html",
        {
            **_contexte(request),
            "titre_page": _("Historique des points"),
            "page": page.get_page(request.GET.get("page")),
        },
    )


@connexion_requise
@require_http_methods(["GET"])
def niveaux(request):
    contexte = _contexte(request)
    parametres = contexte["parametres"]
    paliers = [
        {
            "niveau": n,
            "libelle": Niveau(n).label,
            "seuil": parametres.seuil(n),
            "actuel": n == contexte["progression"]["niveau"],
        }
        for n in (Niveau.ESSENTIEL, Niveau.SILVER, Niveau.GOLD, Niveau.PLATINUM)
    ]
    return _page(request, "loyalty/niveaux.html", {**contexte, "titre_page": _("Niveaux"), "paliers": paliers})


@connexion_requise
@require_http_methods(["GET"])
def recompenses(request):
    contexte = _contexte(request)
    rang = RANG[contexte["progression"]["niveau"]]
    liste = [
        {"r": r, "assez": contexte["solde"] >= r.cout_points, "niveau_ok": rang >= RANG[r.niveau_minimum]}
        for r in Recompense.objects.filter(actif=True)
    ]
    return _page(request, "loyalty/recompenses.html", {**contexte, "titre_page": _("Récompenses"), "liste": liste})


@connexion_requise
@require_http_methods(["GET", "POST"])
def recompense(request, pk):
    objet = get_object_or_404(Recompense, pk=pk, actif=True)
    contexte = _contexte(request)
    if request.method == "POST":
        try:
            ligne = services.echanger(request.client, 0, recompense=objet)
            bon = ligne.promotion
            messages.success(
                request, _("Votre bon %(code)s de %(v)s FCFA est prêt.") % {"code": bon.code, "v": bon.valeur}
            )
            return redirect("fidelite")
        except services.FideliteRefusee as refus:
            messages.error(request, str(refus))
            return redirect("fidelite_recompense", pk=pk)
    rang = RANG[contexte["progression"]["niveau"]]
    return _page(
        request,
        "loyalty/recompense.html",
        {
            **contexte,
            "titre_page": objet.nom,
            "r": objet,
            "assez": contexte["solde"] >= objet.cout_points,
            "niveau_ok": rang >= RANG[objet.niveau_minimum],
            "manque": max(0, objet.cout_points - contexte["solde"]),
        },
    )


@connexion_requise
@require_http_methods(["GET", "POST"])
def utiliser(request):
    contexte = _contexte(request)
    parametres = contexte["parametres"]
    erreur = ""
    if request.method == "POST":
        try:
            points = int(request.POST.get("points", ""))
            ligne = services.echanger(request.client, points)
            bon = ligne.promotion
            messages.success(
                request, _("Votre bon %(code)s de %(v)s FCFA est prêt.") % {"code": bon.code, "v": bon.valeur}
            )
            return redirect("fidelite")
        except ValueError:
            erreur = _("Saisissez un nombre entier de points.")
        except services.FideliteRefusee as refus:
            erreur = str(refus)
    return _page(
        request,
        "loyalty/utiliser.html",
        {
            **contexte,
            "titre_page": _("Utiliser mes points"),
            "erreur": erreur,
            "valeur_max": contexte["solde"] * parametres.valeur_point,
            "saisi": request.POST.get("points", ""),
        },
        statut=422 if erreur else 200,
    )


@require_http_methods(["GET"])
def invitation(request, code):
    valide = parrainages.code_valide(code)
    if valide and request.client is None and ParametresFidelite.charger().parrainage_actif:
        request.session["code_parrain"] = valide
        messages.info(request, _("Un proche vous invite. Créez votre compte : votre cadeau de bienvenue vous attend."))
    return redirect("compte_inscription")


@connexion_requise
@require_http_methods(["GET"])
def parrainage(request):
    code = parrainages.code_de(request.client)
    adresse = request.build_absolute_uri(reverse("parrainage_invitation", args=[code]))
    return _page(
        request,
        "loyalty/parrainage.html",
        {
            **_contexte(request),
            "section": "parrainage",
            "titre_page": _("Parrainage"),
            "code": code,
            "adresse": adresse,
            "resume": parrainages.resume(request.client),
        },
    )


def _masque(email):
    local, _a, domaine = email.partition("@")
    return f"{local[:1]}***@{domaine[:1]}***{domaine[domaine.rfind('.') :]}" if domaine else f"{local[:1]}***"


@connexion_requise
@require_http_methods(["GET"])
def parrainage_historique(request):
    page = Paginator(Parrainage.objects.filter(parrain=request.client).select_related("filleul"), 15)
    courante = page.get_page(request.GET.get("page"))
    lignes = [(p, _masque(p.filleul.email)) for p in courante.object_list]
    return _page(
        request,
        "loyalty/parrainage_historique.html",
        {
            **_contexte(request),
            "section": "parrainage",
            "titre_page": _("Historique des parrainages"),
            "page": courante,
            "lignes": lignes,
        },
    )
