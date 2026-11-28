"""WORKSHOP — cartes cadeaux (D09) : liste, création d'une carte offerte, fiche et actions, historique des
utilisations. Direction uniquement. Le code en clair n'est montré qu'une fois, à la création ou à la régénération."""

from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from giftcards import services
from giftcards.models import CarteCadeau, Denomination, MouvementCarte, StatutCarte, TypeMouvementCarte
from operations.models import AuditEvent, journaliser

from .catalogue import permission
from .formulaires import SaisieMixin

PERM = "accounts.gerer_cartes_cadeaux"


class OffrirForm(SaisieMixin, forms.Form):
    montant = forms.IntegerField(label=_("Montant (FCFA)"), min_value=1000, max_value=500000)
    motif = forms.CharField(label=_("Motif (conservé)"), max_length=200)
    destinataire_nom = forms.CharField(label=_("Destinataire"), max_length=80, required=False)
    destinataire_email = forms.EmailField(label=_("E-mail du destinataire"), max_length=120, required=False)
    message = forms.CharField(label=_("Message"), max_length=300, required=False)
    mois = forms.IntegerField(label=_("Validité (mois)"), min_value=1, max_value=36, initial=12)


@require_http_methods(["GET", "POST"])
@permission(PERM)
def liste(request):
    if request.method == "POST":  # montants proposés aux clients
        action = request.POST.get("action")
        if action == "ajouter":
            try:
                montant = int(request.POST.get("montant", ""))
                if not 1000 <= montant <= 500000:
                    raise ValueError
                Denomination.objects.get_or_create(montant=montant)
                journaliser(
                    AuditEvent.Action.CARTE_CADEAU, acteur=request.user, evenement="montant_ajoute", montant=montant
                )
                messages.success(request, _("Montant ajouté."))
            except ValueError:
                messages.error(request, _("Montant invalide (de 1 000 à 500 000 FCFA)."))
        elif action == "basculer":
            d = get_object_or_404(Denomination, pk=request.POST.get("pk"))
            d.actif = not d.actif
            d.save(update_fields=["actif"])
            journaliser(
                AuditEvent.Action.CARTE_CADEAU,
                acteur=request.user,
                evenement="montant_bascule",
                montant=d.montant,
                actif=d.actif,
            )
        return redirect("workshop:cartes_cadeaux")
    qs = CarteCadeau.objects.select_related("acheteur", "proprietaire")
    statut = request.GET.get("statut", "")
    if statut in StatutCarte.values:
        qs = qs.filter(statut=statut)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(
            Q(reference__icontains=q)
            | Q(acheteur_email__icontains=q)
            | Q(destinataire_email__icontains=q)
            | Q(code_fin__iexact=q)
        )
    return render(
        request,
        "workshop/cartes/liste.html",
        {
            "actif": "cartes_cadeaux",
            "page": Paginator(qs, 30).get_page(request.GET.get("page")),
            "statut": statut,
            "q": q,
            "statuts": StatutCarte.choices,
            "denominations": Denomination.objects.all(),
        },
    )


@require_http_methods(["GET", "POST"])
@permission(PERM)
def creer(request):
    form = OffrirForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            carte, code = services.offrir(
                d["montant"],
                request.user,
                d["motif"],
                destinataire_nom=d["destinataire_nom"],
                destinataire_email=d["destinataire_email"],
                message=d["message"],
                mois=d["mois"],
            )
        except services.CarteRefusee as refus:
            form.add_error(None, str(refus))
        else:
            response = render(
                request, "workshop/cartes/code.html", {"actif": "cartes_cadeaux", "carte": carte, "code": code}
            )
            response["Cache-Control"] = "no-store"
            return response
    return render(request, "workshop/cartes/creer.html", {"actif": "cartes_cadeaux_creer", "form": form})


@require_http_methods(["GET", "POST"])
@permission(PERM)
def detail(request, reference):
    carte = get_object_or_404(
        CarteCadeau.objects.select_related("acheteur", "proprietaire", "commande"), reference=reference
    )
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "ajuster":
                services.ajuster(
                    carte, int(request.POST.get("montant", "0")), request.POST.get("motif", ""), request.user
                )
                messages.success(request, _("Solde ajusté."))
            elif action in ("bloquer", "debloquer"):
                services.changer_statut(
                    carte,
                    StatutCarte.BLOQUEE if action == "bloquer" else StatutCarte.ACTIVE,
                    request.user,
                    request.POST.get("motif", ""),
                )
                messages.success(request, _("État modifié."))
            elif action == "regenerer":
                code = services.regenerer_code(carte, request.user)
                response = render(
                    request,
                    "workshop/cartes/code.html",
                    {"actif": "cartes_cadeaux", "carte": carte, "code": code, "regenere": True},
                )
                response["Cache-Control"] = "no-store"
                return response
            else:
                messages.error(request, _("Action inconnue."))
        except ValueError:
            messages.error(request, _("Saisissez un nombre entier."))
        except services.CarteRefusee as refus:
            messages.error(request, str(refus))
        return redirect("workshop:carte_cadeau", reference=reference)
    return render(
        request,
        "workshop/cartes/detail.html",
        {
            "actif": "cartes_cadeaux",
            "carte": carte,
            "mouvements": carte.mouvements.select_related("acteur", "commande")[:100],
        },
    )


@require_http_methods(["GET"])
@permission(PERM)
def utilisations(request):
    qs = MouvementCarte.objects.select_related("carte", "commande", "acteur")
    type_ = request.GET.get("type", "")
    if type_ in TypeMouvementCarte.values:
        qs = qs.filter(type=type_)
    else:
        qs = qs.exclude(type=TypeMouvementCarte.ACTIVATION)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(carte__reference__icontains=q) | Q(commande__reference__icontains=q))
    return render(
        request,
        "workshop/cartes/utilisations.html",
        {
            "actif": "cartes_cadeaux_utilisations",
            "page": Paginator(qs, 30).get_page(request.GET.get("page")),
            "type": type_,
            "q": q,
            "types": TypeMouvementCarte.choices,
        },
    )
