"""WORKSHOP — supervision (W173–W177). Direction uniquement (`voir_supervision`). Aucun état simulé ; aucun contenu
de message ni donnée personnelle affiché (adresses masquées, jamais de contexte ni de code)."""

from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from operations.models import AuditEvent, OutboxMessage, StatutMessage, journaliser
from supervision import services
from supervision.models import Incident, MiseAJourIncident, PassageTache, SauvegardeDeclaree, StatutIncident

from .catalogue import permission
from .formulaires import DateHeureDouala, SaisieMixin

PERM = "accounts.voir_supervision"


@require_http_methods(["GET"])
@permission(PERM)
def etat(request):
    return render(request, "workshop/supervision/etat.html", {"actif": "supervision", "e": services.etat_global()})


@require_http_methods(["GET"])
@permission(PERM)
def taches(request):
    page = Paginator(PassageTache.objects.all(), 30).get_page(request.GET.get("page"))
    dernier = PassageTache.objects.first()
    return render(
        request,
        "workshop/supervision/taches.html",
        {
            "actif": "supervision_taches",
            "page": page,
            "dernier": dernier,
            "controle": services.taches(),
            "echecs": PassageTache.objects.filter(
                ok=False, cree_le__gte=timezone.now() - __import__("datetime").timedelta(hours=24)
            ).count(),
        },
    )


def _masque(adresse):
    local, _a, domaine = adresse.partition("@")
    return f"{local[:1]}***@{domaine}" if domaine else "***"


@require_http_methods(["GET", "POST"])
@permission(PERM)
def sortants(request):
    if request.method == "POST":
        message = get_object_or_404(OutboxMessage, pk=request.POST.get("pk"))
        action = request.POST.get("action")
        if action == "reessayer" and message.statut == StatutMessage.ECHEC:
            OutboxMessage.objects.filter(pk=message.pk, statut=StatutMessage.ECHEC).update(
                statut=StatutMessage.EN_ATTENTE, tentatives=0, prochain_essai=timezone.now(), derniere_erreur=""
            )
            journaliser(
                AuditEvent.Action.SUPERVISION, acteur=request.user, evenement="message_relance", message=message.pk
            )
            messages.success(request, _("Message remis en file : il sera renvoyé au prochain passage."))
        elif action == "abandonner" and message.statut == StatutMessage.EN_ATTENTE:
            OutboxMessage.objects.filter(pk=message.pk, statut=StatutMessage.EN_ATTENTE).update(
                statut=StatutMessage.ECHEC, derniere_erreur="abandonné par la Direction"
            )
            journaliser(
                AuditEvent.Action.SUPERVISION, acteur=request.user, evenement="message_abandonne", message=message.pk
            )
            messages.success(request, _("Message abandonné."))
        else:
            messages.error(request, _("Action impossible pour l'état actuel du message."))
        return redirect("workshop:supervision_sortants")
    statut = request.GET.get("statut", "")
    qs = OutboxMessage.objects.all().order_by("-cree_le")
    if statut in StatutMessage.values:
        qs = qs.filter(statut=statut)
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    lignes = [(m, _masque(m.destinataire)) for m in page.object_list]
    compteurs = {s: OutboxMessage.objects.filter(statut=s).count() for s in StatutMessage.values}
    return render(
        request,
        "workshop/supervision/sortants.html",
        {
            "actif": "supervision_sortants",
            "page": page,
            "lignes": lignes,
            "statut": statut,
            "statuts": StatutMessage.choices,
            "compteurs": compteurs,
        },
    )


class SauvegardeForm(SaisieMixin, forms.ModelForm):
    effectuee_le = forms.DateTimeField(
        label=_("Effectuée le (heure de Douala)"), widget=DateHeureDouala(), input_formats=["%Y-%m-%dT%H:%M"]
    )

    class Meta:
        model = SauvegardeDeclaree
        fields = ["effectuee_le", "lieu", "taille_mo", "integrite_verifiee", "restauration_testee", "note"]

    def clean_effectuee_le(self):
        d = self.cleaned_data["effectuee_le"]
        if d > timezone.now():
            raise forms.ValidationError(_("Une sauvegarde ne peut pas être datée du futur."))
        return d


@require_http_methods(["GET", "POST"])
@permission(PERM)
def sauvegardes(request):
    form = SauvegardeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        s = form.save(commit=False)
        s.declaree_par = request.user
        s.save()
        journaliser(AuditEvent.Action.SUPERVISION, acteur=request.user, cible=s, evenement="sauvegarde_declaree")
        messages.success(request, _("Sauvegarde enregistrée."))
        return redirect("workshop:supervision_sauvegardes")
    return render(
        request,
        "workshop/supervision/sauvegardes.html",
        {
            "actif": "supervision_sauvegardes",
            "form": form,
            "liste": SauvegardeDeclaree.objects.select_related("declaree_par")[:60],
            "controle": services.sauvegardes(),
        },
    )


class IncidentForm(SaisieMixin, forms.ModelForm):
    class Meta:
        model = Incident
        fields = ["titre", "gravite", "description", "impact"]
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}


@require_http_methods(["GET", "POST"])
@permission(PERM)
def incidents(request):
    form = IncidentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        i = form.save(commit=False)
        i.ouvert_par = request.user
        i.save()
        journaliser(
            AuditEvent.Action.SUPERVISION, acteur=request.user, cible=i, evenement="incident_ouvert", gravite=i.gravite
        )
        messages.success(request, _("Incident enregistré."))
        return redirect("workshop:supervision_incident", pk=i.pk)
    statut = request.GET.get("statut", "")
    qs = Incident.objects.all()
    if statut in StatutIncident.values:
        qs = qs.filter(statut=statut)
    return render(
        request,
        "workshop/supervision/incidents.html",
        {
            "actif": "supervision_incidents",
            "form": form,
            "incidents": qs[:100],
            "statut": statut,
            "statuts": StatutIncident.choices,
            "ouverts": Incident.objects.exclude(statut=StatutIncident.RESOLU).count(),
        },
    )


@require_http_methods(["GET", "POST"])
@permission(PERM)
def incident(request, pk):
    obj = get_object_or_404(Incident, pk=pk)
    if request.method == "POST":
        action = request.POST.get("action")
        texte = (request.POST.get("texte") or "").strip()[:500]
        if action == "note" and texte:
            MiseAJourIncident.objects.create(incident=obj, texte=texte, auteur=request.user)
        elif action in ("surveiller", "resoudre", "rouvrir"):
            obj.statut = {
                "surveiller": StatutIncident.SURVEILLE,
                "resoudre": StatutIncident.RESOLU,
                "rouvrir": StatutIncident.OUVERT,
            }[action]
            obj.resolu_le = timezone.now() if obj.statut == StatutIncident.RESOLU else None
            if action == "resoudre":
                obj.cause = (request.POST.get("cause") or "")[:300]
            obj.save()
            MiseAJourIncident.objects.create(incident=obj, texte=texte or obj.get_statut_display(), auteur=request.user)
            journaliser(
                AuditEvent.Action.SUPERVISION, acteur=request.user, cible=obj, evenement=f"incident_{obj.statut}"
            )
        else:
            messages.error(request, _("Saisissez un texte."))
        return redirect("workshop:supervision_incident", pk=pk)
    return render(request, "workshop/supervision/incident.html", {"actif": "supervision_incidents", "i": obj})
