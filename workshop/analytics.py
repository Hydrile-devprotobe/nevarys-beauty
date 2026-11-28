"""WORKSHOP — analyses (W137–W146, W080) et centre de rapports (W147–W150). Direction (`voir_analytics`) ;
la performance des campagnes est aussi ouverte au rôle Catalogue et Communication (`gerer_campagnes`)."""

from datetime import timedelta

from django import forms
from django.contrib import messages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from analytics import services
from analytics.models import ExportRapport, FormatRapport, Frequence, RapportPlanifie
from operations.models import AuditEvent, journaliser

from .catalogue import permission

PERM = "accounts.voir_analytics"


def _periode(request):
    return services.periode(request.GET.get("du"), request.GET.get("au"))


def _geometrie(serie):
    """Barres du graphique (coordonnées SVG, hauteur 130) : aucune donnée de style en ligne."""
    if not serie:
        return {"barres": [], "largeur": 0}
    etiquettes, valeurs = serie[0], serie[1]
    maxi = max(valeurs) if valeurs and max(valeurs) > 0 else 1
    pas = 20
    barres = []
    for i, (etiquette, valeur) in enumerate(zip(etiquettes, valeurs, strict=True)):
        h = max(3, round(valeur * 120 / maxi))
        barres.append({"x": i * pas + 3, "y": 125 - h, "w": pas - 6, "h": h, "valeur": valeur, "etiquette": etiquette})
    return {"barres": barres, "largeur": max(len(valeurs) * pas, pas)}


def periodes_predefinies(aujourdhui=None):
    """Préréglages du sélecteur de période (T029) : (libellé, début, fin), heure de Douala."""
    from datetime import date

    from django.utils import timezone

    j = aujourdhui or timezone.localdate()
    return [
        ("7 jours", j - timedelta(days=6), j),
        ("30 jours", j - timedelta(days=29), j),
        ("90 jours", j - timedelta(days=89), j),
        ("Mois en cours", j.replace(day=1), j),
        ("Année en cours", date(j.year, 1, 1), j),
    ]


def _page(request, cle, actif):
    p = _periode(request)
    donnees = services.VUES[cle](p)
    donnees["rangees"] = [list(zip(donnees["colonnes"], ligne, strict=False)) for ligne in donnees["lignes"]]
    return render(
        request,
        "workshop/analytics/vue.html",
        {
            "actif": actif,
            "cle": cle,
            "d": donnees,
            "du": p[0],
            "au": p[1],
            "presets": periodes_predefinies(),
            "aujourdhui": timezone.localdate(),
            "reconciliation": services.reconciliation(p) if cle in ("apercu", "paiements") else None,
            "definitions": services.DEFINITIONS if cle == "apercu" else None,
            "serie_max": max(donnees["serie"][1]) if donnees["serie"] and donnees["serie"][1] else 0,
            **_geometrie(donnees["serie"]),
        },
    )


def _vue_analytics(cle, actif):
    @require_http_methods(["GET"])
    @permission(PERM)
    def vue(request):
        return _page(request, cle, actif)

    vue.__name__ = f"analyse_{cle}"
    return vue


apercu = _vue_analytics("apercu", "analytics")
ventes = _vue_analytics("ventes", "analytics_ventes")
commandes = _vue_analytics("commandes", "analytics_commandes")
produits = _vue_analytics("produits", "analytics_produits")
clients = _vue_analytics("clients", "analytics_clients")
geographie = _vue_analytics("geographie", "analytics_geographie")
stocks = _vue_analytics("stocks", "analytics_stocks")
paiements = _vue_analytics("paiements", "analytics_paiements")
fidelite = _vue_analytics("fidelite", "analytics_fidelite")
conversions = _vue_analytics("conversions", "analytics_conversions")


@require_http_methods(["GET"])
@permission("accounts.gerer_campagnes")
def campagnes(request):
    return _page(request, "campagnes", "performance_campagnes")


# --- Rapports ---------------------------------------------------------------------------------------------------------


class GenererForm(forms.Form):
    vue = forms.ChoiceField(label=_("Indicateurs"), choices=[(k, v) for k, v in services.LIBELLES.items()])
    format = forms.ChoiceField(label=_("Format"), choices=FormatRapport.choices)
    du = forms.DateField(label=_("Du"), widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    au = forms.DateField(label=_("Au"), widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for c in self.fields.values():
            c.widget.attrs.setdefault("class", "saisie")

    def clean(self):
        d = super().clean()
        if d.get("du") and d.get("au"):
            if d["du"] > d["au"] or (d["au"] - d["du"]).days > 730:
                raise forms.ValidationError(_("Période invalide (2 ans au plus, début avant la fin)."))
            if d["au"] > timezone.localdate():
                raise forms.ValidationError(_("La période ne peut pas se terminer dans le futur."))
        return d


@require_http_methods(["GET"])
@permission(PERM)
def centre(request):
    return render(
        request,
        "workshop/analytics/centre.html",
        {
            "actif": "rapports",
            "types": services.LIBELLES.items(),
            "recents": ExportRapport.objects.select_related("genere_par")[:8],
            "planifies": RapportPlanifie.objects.filter(actif=True).count(),
        },
    )


@require_http_methods(["GET", "POST"])
@permission(PERM)
def generer(request):
    fin = timezone.localdate() - timedelta(days=1)
    form = GenererForm(
        request.POST or None,
        initial={"vue": request.GET.get("vue", "apercu"), "format": "csv", "du": fin - timedelta(days=29), "au": fin},
    )
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        export = services.generer(d["vue"], (d["du"], d["au"]), d["format"], request.user)
        journaliser(
            AuditEvent.Action.RAPPORT,
            acteur=request.user,
            cible=export,
            evenement="genere",
            vue=d["vue"],
            format=d["format"],
        )
        messages.success(request, _("Rapport généré : téléchargez-le ci-dessous ou dans l'historique."))
        return redirect("workshop:rapport_export", pk=export.pk)
    return render(request, "workshop/analytics/generer.html", {"actif": "rapports_generer", "form": form})


@permission(PERM)
def export(request, pk):
    obj = get_object_or_404(ExportRapport, pk=pk)
    chemin = services.settings.NEVARYS_RAPPORTS_ROOT / obj.cle
    if not chemin.exists():
        raise Http404
    journaliser(AuditEvent.Action.RAPPORT, acteur=request.user, cible=obj, evenement="telecharge")
    type_ = "text/csv; charset=utf-8" if obj.format == "csv" else "application/pdf"
    reponse = FileResponse(open(chemin, "rb"), content_type=type_)  # noqa: SIM115
    reponse["Content-Disposition"] = f'attachment; filename="nevarys-{obj.vue}-{obj.debut}-{obj.fin}.{obj.format}"'
    reponse["X-Content-Type-Options"] = "nosniff"
    reponse["Cache-Control"] = "private, no-store"
    return reponse


@require_http_methods(["GET"])
@permission(PERM)
def historique(request):
    return render(
        request,
        "workshop/analytics/historique.html",
        {
            "actif": "rapports_historique",
            "exports": ExportRapport.objects.select_related("genere_par", "planifie")[:100],
        },
    )


class PlanifierForm(forms.Form):
    vue = forms.ChoiceField(label=_("Indicateurs"), choices=[(k, v) for k, v in services.LIBELLES.items()])
    format = forms.ChoiceField(label=_("Format"), choices=FormatRapport.choices)
    frequence = forms.ChoiceField(label=_("Fréquence"), choices=Frequence.choices)
    jours = forms.IntegerField(label=_("Période couverte (jours)"), min_value=1, max_value=366, initial=7)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for c in self.fields.values():
            c.widget.attrs.setdefault("class", "saisie")


@require_http_methods(["GET", "POST"])
@permission(PERM)
def planifier(request):
    if request.method == "POST" and request.POST.get("action") in ("basculer", "supprimer"):
        r = get_object_or_404(RapportPlanifie, pk=request.POST.get("pk"))
        if request.POST["action"] == "supprimer":
            journaliser(AuditEvent.Action.RAPPORT, acteur=request.user, evenement="planification_supprimee", vue=r.vue)
            r.delete()
        else:
            r.actif = not r.actif
            r.save(update_fields=["actif"])
            journaliser(
                AuditEvent.Action.RAPPORT,
                acteur=request.user,
                cible=r,
                evenement="planification_basculee",
                actif=r.actif,
            )
        return redirect("workshop:rapports_planifies")
    form = PlanifierForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        demain = (timezone.localtime() + timedelta(days=1)).replace(hour=6, minute=0, second=0, microsecond=0)
        r = RapportPlanifie.objects.create(
            vue=d["vue"],
            format=d["format"],
            frequence=d["frequence"],
            jours=d["jours"],
            prochain_le=demain,
            cree_par=request.user,
        )
        journaliser(AuditEvent.Action.RAPPORT, acteur=request.user, cible=r, evenement="planifie", vue=d["vue"])
        messages.success(request, _("Rapport planifié : première génération demain à 6 h (heure de Douala)."))
        return redirect("workshop:rapports_planifies")
    return render(
        request,
        "workshop/analytics/planifies.html",
        {
            "actif": "rapports_planifies",
            "form": form,
            "planifies": RapportPlanifie.objects.all(),
            "libelles": services.LIBELLES,
        },
    )
