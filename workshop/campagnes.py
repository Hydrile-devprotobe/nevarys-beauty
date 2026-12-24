"""WORKSHOP — campagnes éditoriales : brouillon, programmation, aperçu privé,
publication immédiate et retrait. Droit ``gerer_campagnes``. Chaque action
qui change l'accueil BEAUTY est journalisée par les services."""

from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse, set_urlconf
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from campaigns import services
from campaigns.models import Campagne, Emplacement, Etat, StatutCampagne
from catalog import vitrine
from catalog.models import marche_actif
from media.models import Media
from operations.models import AuditEvent, journaliser

from . import pilotage_studio as studio
from .apercu import liens_vers_beauty
from .catalogue import permission
from .formulaires import CampagneForm
from .indicateurs import Periode, voit_montants
from .views import actions_autorisees


def _frise(campagne=None, maintenant=None):
    """Planning de l'emplacement : contenu permanent, campagnes, maintenant."""
    maintenant = maintenant or timezone.now()
    debut = maintenant - timedelta(days=10)
    fin = maintenant + timedelta(days=50)
    if campagne is not None and campagne.debut:
        debut = min(debut, campagne.debut - timedelta(days=2))
        fin = max(fin, campagne.fin + timedelta(days=2))
    duree = (fin - debut).total_seconds()
    visibles = list(
        Campagne.objects.filter(
            emplacement=Emplacement.ACCUEIL, statut=StatutCampagne.PROGRAMMEE, fin__gt=debut, debut__lt=fin
        ).order_by("debut")
    )
    if campagne is not None and campagne.statut == StatutCampagne.BROUILLON and campagne.debut:
        visibles.append(campagne)

    def position(instant):
        return round(max(0.0, min(100.0, (instant - debut).total_seconds() / duree * 100)), 2)

    segments = [
        {
            "campagne": c,
            "gauche": position(c.debut),
            "largeur": max(0.5, position(c.fin) - position(c.debut)),
            "courante": campagne is not None and c.pk == campagne.pk,
            "brouillon": c.statut == StatutCampagne.BROUILLON,
        }
        for c in visibles
    ]
    return {"debut": debut, "fin": fin, "segments": segments, "maintenant": position(maintenant)}


def _ouverture(campagne, request):
    """Rendu du bloc d'ouverture BEAUTY (même gabarit que l'accueil public)."""
    set_urlconf("nevarys.urls_beauty")
    try:
        return liens_vers_beauty(
            render_to_string(
                "storefront/_ouverture_campagne.html", {"campagne": campagne, "apercu": True}, request=request
            )
        )
    finally:
        set_urlconf(request.urlconf)


ONGLETS = (
    ("accounts.gerer_campagnes", "workshop:campagnes", _l("Campagnes")),
    ("accounts.gerer_medias", "workshop:medias", _l("Bibliothèque média")),
    ("accounts.gerer_contenus", "workshop:contenus_planification", _l("Planning éditorial")),
    ("accounts.gerer_contenus", "workshop:contenus", _l("Créations")),
    ("accounts.gerer_promotions", "workshop:promotions", _l("Promotions")),
)
ACTIONS_STUDIO = (
    ("accounts.gerer_campagnes", "workshop:nouvelle_campagne", "i-plus", _l("Créer une campagne")),
    ("accounts.gerer_medias", "workshop:medias", "i-image", _l("Importer des médias")),
    ("accounts.gerer_contenus", "workshop:contenu_nouveau", "i-calendrier", _l("Rédiger un contenu")),
    ("accounts.gerer_promotions", "workshop:promotion_nouvelle", "i-etiquette", _l("Créer une promotion")),
)


@require_GET
@permission("accounts.gerer_campagnes")
def liste(request):
    """W06 Creative Studio : campagnes, médias, planning et effet mesuré des promotions."""
    maintenant, user = timezone.now(), request.user
    periode = Periode(request.GET.get("periode"), defaut="30j")
    campagnes = list(Campagne.objects.select_related("collection", "produit", "visuel").order_by("-debut"))
    affichee = services.campagne_affichee(maintenant)
    voir_medias = user.has_perm("accounts.gerer_medias")
    return render(
        request,
        "workshop/campagnes/liste.html",
        {
            "actif": "campagnes",
            "kpis": studio.kpis(campagnes, affichee, periode, voit_montants(user), maintenant),
            "lignes": [{"c": c} | studio.ETATS[c.etat(maintenant)] for c in campagnes],
            "affichee": affichee,
            "onglets": [
                {"titre": titre, "url": reverse(vue), "actif": vue == "workshop:campagnes"}
                for perm, vue, titre in ONGLETS
                if user.has_perm(perm)
            ],
            "periode": periode,
            "performance": studio.performance(periode),
            "planning": studio.planning(campagnes, user, maintenant),
            "planning_url": reverse("workshop:contenus_planification")
            if user.has_perm("accounts.gerer_contenus")
            else "",
            "medias": studio.derniers_medias() if voir_medias else [],
            "nombre_medias": Media.objects.count() if voir_medias else 0,
            "actions": actions_autorisees(user, ACTIONS_STUDIO),
        },
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_campagnes")
def nouvelle(request):
    maintenant = timezone.localtime().replace(minute=0, second=0, microsecond=0)
    initial = {"debut": maintenant + timedelta(days=1), "fin": maintenant + timedelta(days=8)}
    form = CampagneForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        campagne = form.save(commit=False)
        campagne.cree_par = request.user
        campagne.save()
        journaliser(AuditEvent.Action.CAMPAGNE_CREEE, acteur=request.user, cible=campagne)
        messages.success(request, _("Brouillon enregistré. Vérifiez l’aperçu puis programmez la campagne."))
        return redirect("workshop:campagne", pk=campagne.pk)
    return render(
        request,
        "workshop/campagnes/detail.html",
        {"actif": "campagnes", "form": form, "campagne": None, "frise": _frise()},
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_campagnes")
def detail(request, pk):
    campagne = get_object_or_404(Campagne.objects.select_related("visuel", "collection", "produit"), pk=pk)
    form = CampagneForm(request.POST or None, instance=campagne)
    if request.method == "POST":
        if not campagne.modifiable:
            messages.error(request, _("Seul un brouillon se modifie. Déprogrammez d’abord une campagne à venir."))
            return redirect("workshop:campagne", pk=campagne.pk)
        if form.is_valid():
            form.save()
            journaliser(
                AuditEvent.Action.CAMPAGNE_MODIFIEE, acteur=request.user, cible=campagne, champs=form.changed_data
            )
            messages.success(request, _("Brouillon enregistré."))
            return redirect("workshop:campagne", pk=campagne.pk)
        campagne.refresh_from_db()
    maintenant = timezone.now()
    return render(
        request,
        "workshop/campagnes/detail.html",
        {
            "actif": "campagnes",
            "form": form,
            "campagne": campagne,
            "etat": campagne.etat(maintenant),
            "Etat": Etat,
            "controles": services.controles(campagne, maintenant) if campagne.modifiable else [],
            "frise": _frise(campagne, maintenant),
            "ouverture": _ouverture(campagne, request),
            "affichee": services.campagne_affichee(maintenant),
        },
    )


@require_GET
@permission("accounts.gerer_campagnes")
def apercu(request, pk):
    """Accueil BEAUTY complet tel qu'il s'affichera pendant la campagne (privé)."""
    campagne = get_object_or_404(Campagne.objects.select_related("visuel", "collection", "produit"), pk=pk)
    marche = marche_actif()
    selection = _selection(campagne, marche)
    set_urlconf("nevarys.urls_beauty")
    try:
        html = render_to_string(
            "storefront/_accueil_contenu.html",
            {"campagne": campagne, "selection": selection, "marche": marche, "apercu": True},
            request=request,
        )
    finally:
        set_urlconf(request.urlconf)
    return render(
        request,
        "workshop/campagnes/apercu.html",
        {
            "actif": "campagnes",
            "campagne": campagne,
            "contenu": liens_vers_beauty(html),
            "eligible": services.destination_eligible(campagne, marche),
        },
    )


def _selection(campagne, marche):
    if campagne.collection_id:
        _obj, produits = vitrine.collection(marche, campagne.collection.slug)
        if produits:
            return produits[:6]
    return list(vitrine.produits(marche)[:4])


@require_POST
@permission("accounts.gerer_campagnes")
def action(request, pk):
    campagne = get_object_or_404(Campagne, pk=pk)
    choix = request.POST.get("action")
    try:
        if choix == "programmer":
            campagne = services.programmer(campagne, request.user)
            if campagne.debut <= timezone.now():
                messages.success(request, _("Campagne publiée : elle s’affiche maintenant sur l’accueil BEAUTY."))
            else:
                messages.success(
                    request,
                    _("Campagne programmée : affichage le %(d)s (heure de Douala).")
                    % {"d": timezone.localtime(campagne.debut).strftime("%d/%m/%Y à %H:%M")},
                )
        elif choix == "publier":
            services.publier_maintenant(campagne, request.user)
            messages.success(request, _("Campagne publiée : elle s’affiche maintenant sur l’accueil BEAUTY."))
        elif choix == "deprogrammer":
            services.deprogrammer(campagne, request.user)
            messages.success(request, _("Campagne repassée en brouillon."))
        elif choix == "retirer":
            services.retirer(campagne, request.user, request.POST.get("motif", ""))
            messages.success(request, _("Campagne retirée : l’accueil affiche le contenu permanent. Action tracée."))
    except ValidationError as exc:
        for raison in exc.messages:
            messages.error(request, raison)
    return redirect("workshop:campagne", pk=campagne.pk)
