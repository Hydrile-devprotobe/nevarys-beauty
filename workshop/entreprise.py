"""WORKSHOP — configuration (D13) : entreprise, branding, e-mails (lecture), intégrations (statuts), affichage.

Aucun secret n'est lu, affiché ni modifiable ici. Les modes sensibles sont affichés en lecture seule.
"""

from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from entreprise import diagnostic
from entreprise.forms import AffichageForm, BrandingForm, ProfilForm
from entreprise.models import PreferenceAffichage, ProfilEntreprise
from entreprise.services import preference_de
from media.services import publier_si_documente
from operations.models import AuditEvent, journaliser
from payments.models import TentativePaiement

from . import niveaux
from .catalogue import permission

REGLAGES = "accounts.gerer_reglages"


def _enregistrer(request, form, objet):
    avant = {c: str(form.initial.get(c, ""))[:60] for c in form.changed_data}
    profil = form.save(commit=False)
    profil.modifie_par = request.user
    profil.save()
    if "logo" in form.changed_data and profil.logo is not None:
        publier_si_documente(profil.logo, request.user)
    journaliser(
        AuditEvent.Action.ENTREPRISE_MODIFIEE,
        acteur=request.user,
        cible=profil,
        objet=objet,
        champs=sorted(form.changed_data),
    )
    return avant


@require_http_methods(["GET", "POST"])
@permission(REGLAGES)
def entreprise(request):
    profil = ProfilEntreprise.obtenir()
    form = ProfilForm(request.POST or None, instance=profil)
    if request.method == "POST" and form.is_valid():
        _enregistrer(request, form, "informations")
        messages.success(request, _("Informations de l'entreprise enregistrées."))
        return redirect("workshop:entreprise")
    return render(request, "workshop/reglages/entreprise.html", {"actif": "reglages", "form": form})


@require_http_methods(["GET", "POST"])
@permission(REGLAGES)
def branding(request):
    profil = ProfilEntreprise.obtenir()
    form = BrandingForm(request.POST or None, instance=profil)
    if request.method == "POST" and form.is_valid():
        _enregistrer(request, form, "branding")
        messages.success(request, _("Signature et logo enregistrés."))
        return redirect("workshop:branding")
    return render(request, "workshop/reglages/branding.html", {"actif": "reglages", "form": form, "profil": profil})


@require_http_methods(["GET"])
@permission(REGLAGES)
def emails(request):
    return render(
        request,
        "workshop/reglages/emails.html",
        {"actif": "reglages", "email": diagnostic.statut_email(), "file": diagnostic.file_messages()},
    )


@require_http_methods(["GET"])
@permission(REGLAGES)
def integrations(request):
    return render(
        request, "workshop/reglages/integrations.html", {"actif": "reglages", "integrations": diagnostic.integrations()}
    )


@require_http_methods(["GET"])
@permission(REGLAGES)
def paiement(request):
    from django.db.models import Count

    statuts = TentativePaiement.objects.values("statut").annotate(n=Count("id")).order_by("statut")
    return render(
        request,
        "workshop/reglages/paiement.html",
        {"actif": "reglages", "paiement": diagnostic.statut_paiement(), "statuts": list(statuts)},
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.acces_workshop")
def affichage(request):
    preference = preference_de(request.user)
    initial = {"densite": niveaux.QUOTIDIEN} if niveaux.niveau_de(request, preference) == niveaux.QUOTIDIEN else {}
    form = AffichageForm(request.POST or None, instance=preference, initial=initial, niveaux=niveaux.CHOIX)
    if request.method == "POST" and form.is_valid():
        objet = form.save(commit=False)
        objet.user = request.user
        PreferenceAffichage.objects.update_or_create(
            user=request.user,
            defaults={
                "densite": objet.densite,
                "animations_reduites": objet.animations_reduites,
                "texte_agrandi": objet.texte_agrandi,
            },
        )
        messages.success(request, _("Préférences d'affichage enregistrées."))
        return niveaux.retenir(redirect("workshop:affichage"), request.user, form.choix)
    return render(request, "workshop/reglages/affichage.html", {"actif": "reglages", "form": form})
