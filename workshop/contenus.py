"""WORKSHOP — contenus éditoriaux (W130–W136) et base de connaissances FAQ (W128). Rôle Catalogue et Communication
(`gerer_contenus`) ; la FAQ est aussi tenue par la Logistique (`gerer_faq`). Publication contrôlée par le service."""

from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from contents import services
from contents.models import Contenu, QuestionFAQ, StatutContenu, TypeContenu
from media.models import Media
from operations.models import AuditEvent, journaliser

from .catalogue import permission
from .formulaires import DateHeureDouala, SaisieMixin

PERM = "accounts.gerer_contenus"


class ContenuForm(SaisieMixin, forms.ModelForm):
    publie_le = forms.DateTimeField(
        label=_("Publier le (vide : maintenant)"),
        required=False,
        widget=DateHeureDouala(),
        input_formats=["%Y-%m-%dT%H:%M"],
    )

    class Meta:
        model = Contenu
        fields = ["type", "titre", "chapo", "corps", "visuel", "droits_verifies", "droits_note"]
        widgets = {"corps": forms.Textarea(attrs={"rows": 14})}
        help_texts = {
            "corps": _(
                "Paragraphes séparés par une ligne vide ; « ## » pour un titre ; « - » pour une liste. Aucun HTML."
            ),
            "droits_note": _("Obligatoire pour publier : auteur, licence ou autorisation."),
            "visuel": _("Visuel de la médiathèque (publiable : texte alternatif et droits renseignés)."),
        }

    def __init__(self, *args, type_initial=None, **kwargs):
        super().__init__(*args, **kwargs)
        if type_initial and not self.instance.pk:
            self.fields["type"].initial = type_initial
        publiables = [m.pk for m in Media.objects.filter(usage_site=True) if m.publiable]
        if self.instance.visuel_id:
            publiables.append(self.instance.visuel_id)
        self.fields["visuel"].queryset = Media.objects.filter(pk__in=publiables)


def _liste(request, actif, titre, types=None, statuts=None, gabarit="workshop/contenus/liste.html", **extra):
    qs = Contenu.objects.select_related("auteur")
    if types:
        qs = qs.filter(type__in=types)
    if statuts:
        qs = qs.filter(statut__in=statuts)
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    return render(
        request, gabarit, {"actif": actif, "titre": titre, "page": page, "maintenant": timezone.now(), **extra}
    )


@require_http_methods(["GET"])
@permission(PERM)
def articles(request):
    return _liste(
        request,
        "contenus",
        _("Articles et tutoriels"),
        types=[TypeContenu.ARTICLE, TypeContenu.TUTORIEL, TypeContenu.PAGE],
    )


@require_http_methods(["GET"])
@permission(PERM)
def videos(request):
    return _liste(request, "contenus_videos", _("Vidéos"), types=[TypeContenu.VIDEO])


@require_http_methods(["GET"])
@permission(PERM)
def publies(request):
    return _liste(
        request, "contenus_publies", _("Contenus publiés"), statuts=[StatutContenu.PUBLIE, StatutContenu.PLANIFIE]
    )


@require_http_methods(["GET"])
@permission(PERM)
def planification(request):
    brouillons = Contenu.objects.filter(statut=StatutContenu.BROUILLON)
    planifies = Contenu.objects.filter(statut=StatutContenu.PLANIFIE).order_by("publie_le")
    return render(
        request,
        "workshop/contenus/planification.html",
        {
            "actif": "contenus_planification",
            "planifies": planifies,
            "brouillons": brouillons,
            "maintenant": timezone.now(),
        },
    )


@require_http_methods(["GET"])
@permission(PERM)
def statistiques(request):
    return render(
        request, "workshop/contenus/statistiques.html", {"actif": "contenus_stats", "s": services.statistiques()}
    )


@require_http_methods(["GET", "POST"])
@permission(PERM)
def edition(request, pk=None):
    contenu = get_object_or_404(Contenu.objects.select_related("visuel"), pk=pk) if pk else None
    form = ContenuForm(request.POST or None, instance=contenu, type_initial=request.GET.get("type"))
    erreur = ""
    if request.method == "POST":
        action = request.POST.get("action", "enregistrer")
        if action == "enregistrer" and form.is_valid():
            objet = form.save(commit=False)
            if contenu is None:
                objet.slug = services.slug_unique(objet.titre)
                objet.auteur = request.user
            objet.save()
            try:
                if request.FILES.get("video"):
                    services.enregistrer_video(objet, request.FILES["video"])
            except services.ContenuRefuse as refus:
                messages.error(request, str(refus))
                return redirect("workshop:contenu", pk=objet.pk)
            journaliser(
                AuditEvent.Action.CONTENU,
                acteur=request.user,
                cible=objet,
                evenement="cree" if contenu is None else "modifie",
            )
            messages.success(
                request, _("Enregistré en brouillon." if objet.statut == StatutContenu.BROUILLON else "Enregistré.")
            )
            return redirect("workshop:contenu", pk=objet.pk)
        elif contenu is not None and action in ("publier", "depublier", "archiver"):
            try:
                if action == "publier":
                    quand = form.fields["publie_le"].to_python(request.POST.get("publie_le") or None)
                    if quand is not None:
                        quand = timezone.make_aware(quand) if timezone.is_naive(quand) else quand
                    services.publier(contenu, request.user, quand)
                    messages.success(request, _("Contenu publié ou planifié."))
                else:
                    services.depublier(contenu, request.user, archiver=action == "archiver")
                    messages.success(request, _("État mis à jour."))
                return redirect("workshop:contenu", pk=pk)
            except (services.ContenuRefuse, forms.ValidationError) as refus:
                erreur = str(refus)
    return render(
        request,
        "workshop/contenus/edition.html",
        {
            "actif": "contenus_videos" if (contenu and contenu.type == TypeContenu.VIDEO) else "contenus",
            "form": form,
            "contenu": contenu,
            "erreur": erreur,
            "manques": services.controles(contenu) if contenu else [],
        },
        status=422 if erreur else 200,
    )


# --- FAQ (W128) ---


class QuestionForm(SaisieMixin, forms.ModelForm):
    class Meta:
        model = QuestionFAQ
        fields = ["categorie", "question", "reponse", "ordre", "publiee"]
        widgets = {"reponse": forms.Textarea(attrs={"rows": 5})}


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_faq")
def faq(request, pk=None):
    objet = get_object_or_404(QuestionFAQ, pk=pk) if pk else None
    form = QuestionForm(request.POST or None, instance=objet)
    if request.method == "POST":
        if request.POST.get("action") == "supprimer" and objet:
            journaliser(AuditEvent.Action.CONTENU, acteur=request.user, evenement="faq_supprimee", question=objet.pk)
            objet.delete()
            messages.success(request, _("Question supprimée."))
            return redirect("workshop:faq")
        if form.is_valid():
            q = form.save()
            journaliser(
                AuditEvent.Action.CONTENU, acteur=request.user, cible=q, evenement="faq_enregistree", publiee=q.publiee
            )
            messages.success(request, _("Question enregistrée."))
            return redirect("workshop:faq")
    return render(
        request,
        "workshop/contenus/faq.html",
        {"actif": "faq", "form": form, "objet": objet, "questions": QuestionFAQ.objects.all()},
    )
