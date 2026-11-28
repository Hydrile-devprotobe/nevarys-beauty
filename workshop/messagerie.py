"""WORKSHOP — tickets et messagerie client (W120–W123), satisfaction (W129), notifications marketing (W079) et
paramètres de notifications (W166). Aucun prestataire externe : tout reste dans BEAUTY."""

from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from messaging import services
from messaging.models import (
    CampagneNotification,
    Categorie,
    Conversation,
    ParametresNotifications,
    PieceJointe,
    Satisfaction,
    StatutConversation,
)
from operations.models import AuditEvent, journaliser

from .catalogue import permission
from .formulaires import SaisieMixin

PERM = "accounts.gerer_messagerie"


def _liste(request, categorie, actif, titre):
    qs = Conversation.objects.filter(categorie=categorie).select_related("client", "assignee", "commande")
    statut = request.GET.get("statut", "")
    if statut == "retard":
        qs = qs.filter(statut=StatutConversation.OUVERTE, echeance_reponse__lt=timezone.now())
    elif statut in StatutConversation.values:
        qs = qs.filter(statut=statut)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(sujet__icontains=q) | Q(email__icontains=q) | Q(nom__icontains=q))
    maintenant = timezone.now()
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    lignes = [(c, services.en_retard(c, maintenant)) for c in page.object_list]
    return render(
        request,
        "workshop/messagerie/liste.html",
        {
            "actif": actif,
            "titre": titre,
            "categorie": categorie,
            "page": page,
            "lignes": lignes,
            "statut": statut,
            "q": q,
            "statuts": StatutConversation.choices,
            "ouvertes": Conversation.objects.filter(categorie=categorie, statut=StatutConversation.OUVERTE).count(),
            "retard": Conversation.objects.filter(
                categorie=categorie, statut=StatutConversation.OUVERTE, echeance_reponse__lt=maintenant
            ).count(),
        },
    )


@require_http_methods(["GET"])
@permission(PERM)
def tickets(request):
    return _liste(request, Categorie.TICKET, "tickets", _("Tickets"))


@require_http_methods(["GET"])
@permission(PERM)
def messagerie(request):
    return _liste(request, Categorie.MESSAGE, "messagerie", _("Messagerie client"))


@require_http_methods(["GET", "POST"])
@permission(PERM)
def conversation(request, pk):
    objet = get_object_or_404(Conversation.objects.select_related("client", "commande", "assignee"), pk=pk)
    erreur = ""
    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action in ("repondre", "note_interne"):
                services.repondre_equipe(
                    objet,
                    request.user,
                    request.POST.get("texte", ""),
                    request.FILES.getlist("pieces"),
                    interne=action == "note_interne",
                )
                messages.success(request, _("Réponse envoyée.") if action == "repondre" else _("Note interne ajoutée."))
            elif action in ("resoudre", "fermer", "rouvrir"):
                statut = {
                    "resoudre": StatutConversation.RESOLUE,
                    "fermer": StatutConversation.FERMEE,
                    "rouvrir": StatutConversation.OUVERTE,
                }[action]
                services.changer_statut(objet, statut, request.user)
                messages.success(request, _("État mis à jour."))
            elif action == "prendre":
                Conversation.objects.filter(pk=objet.pk).update(assignee=request.user)
                journaliser(AuditEvent.Action.MESSAGERIE, acteur=request.user, cible=objet, evenement="assignee")
                messages.success(request, _("Conversation assignée à vous."))
            else:
                messages.error(request, _("Action inconnue."))
            return redirect("workshop:conversation", pk=pk)
        except services.MessagerieRefusee as refus:
            erreur = str(refus)
    objet.refresh_from_db()
    return render(
        request,
        "workshop/messagerie/detail.html",
        {
            "actif": "tickets" if objet.categorie == Categorie.TICKET else "messagerie",
            "c": objet,
            "fil": objet.messages.prefetch_related("pieces").select_related("utilisateur"),
            "erreur": erreur,
            "retard": services.en_retard(objet),
        },
        status=422 if erreur else 200,
    )


@permission(PERM)
def piece(request, pk):
    piece_obj = get_object_or_404(PieceJointe, pk=pk)
    reponse = HttpResponse(services.contenu_piece(piece_obj), content_type=piece_obj.type_mime)
    reponse["Content-Disposition"] = f'attachment; filename="{piece_obj.nom_original}"'
    reponse["X-Content-Type-Options"] = "nosniff"
    reponse["Cache-Control"] = "private, no-store"
    return reponse


@require_http_methods(["GET"])
@permission(PERM)
def satisfaction(request):
    notes = Satisfaction.objects.select_related("conversation")
    agregat = notes.aggregate(moyenne=Avg("note"), total=Count("id"))
    repondues = Conversation.objects.exclude(premiere_reponse_le=None)
    dans_les_temps = sum(1 for c in repondues if c.premiere_reponse_le <= services.echeance(c.cree_le))
    page = Paginator(notes.order_by("-cree_le"), 30).get_page(request.GET.get("page"))
    return render(
        request,
        "workshop/messagerie/satisfaction.html",
        {
            "actif": "satisfaction",
            "page": page,
            "moyenne": round(agregat["moyenne"], 2) if agregat["moyenne"] else None,
            "total": agregat["total"],
            "repartition": [(n, notes.filter(note=n).count()) for n in (5, 4, 3, 2, 1)],
            "taux_24h": round(dans_les_temps * 100 / repondues.count()) if repondues.exists() else None,
            "nb_repondues": repondues.count(),
        },
    )


# --- Notifications -------------------------------------------------------------------------------------------------


class CampagneForm(SaisieMixin, forms.Form):
    titre = forms.CharField(label=_("Titre"), max_length=120)
    texte = forms.CharField(label=_("Texte"), max_length=400, widget=forms.Textarea(attrs={"rows": 3}))
    lien = forms.CharField(label=_("Lien interne (/…)"), max_length=200, required=False)

    def clean_lien(self):
        lien = self.cleaned_data["lien"].strip()
        if lien and not (lien.startswith("/") and not lien.startswith("//")):
            raise forms.ValidationError(_("Lien interne uniquement (commençant par /)."))
        return lien


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_campagnes")
def notifications_marketing(request):
    form = CampagneForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        campagne = services.envoyer_campagne(d["titre"], d["texte"], d["lien"], request.user)
        messages.success(
            request,
            _("Notification publiée dans le compte de %(n)d client(s) ayant accepté les actualités.")
            % {"n": campagne.destinataires},
        )
        return redirect("workshop:notifications_marketing")
    return render(
        request,
        "workshop/messagerie/marketing.html",
        {
            "actif": "notifications_marketing",
            "form": form,
            "campagnes": CampagneNotification.objects.select_related("envoyee_par")[:30],
            "actif_marketing": ParametresNotifications.charger().marketing_actif,
        },
    )


class ParametresForm(SaisieMixin, forms.ModelForm):
    class Meta:
        model = ParametresNotifications
        fields = ["commandes_actives", "messagerie_active", "marketing_actif"]


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_notifications")
def parametres(request):
    parametres_objet = ParametresNotifications.charger()
    form = ParametresForm(request.POST or None, instance=parametres_objet)
    if request.method == "POST" and form.is_valid():
        avant = {k: getattr(ParametresNotifications.charger(), k) for k in form.fields}
        form.save()
        modifies = {k: [avant[k], form.cleaned_data[k]] for k in form.fields if avant[k] != form.cleaned_data[k]}
        journaliser(AuditEvent.Action.MESSAGERIE, acteur=request.user, evenement="parametres", modifications=modifies)
        messages.success(request, _("Paramètres enregistrés."))
        return redirect("workshop:parametres_notifications")
    from entreprise.diagnostic import statut_email

    return render(
        request,
        "workshop/messagerie/parametres.html",
        {
            "actif": "parametres_notifications",
            "form": form,
            "email": statut_email(),
        },
    )
