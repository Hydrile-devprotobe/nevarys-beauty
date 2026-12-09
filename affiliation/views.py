"""Espace affilié (BEAUTY, /affilies/) : mobile-first, aucune donnée client, aucun solde, aucune commission.

Les commissions et les retraits NE SONT PAS ACTIVÉS (LOT 05/06) : l'interface de sécurité des futurs changements de
numéro et retraits est PRÉPARÉE (ré-authentification) mais n'exécute rien."""

from functools import wraps

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from catalog.models import Produit
from core.reseau import ip_client
from reservations import securite
from storefront.views import _contexte

from . import attribution, comptes, liens
from .forms import CandidatureForm, ConnexionForm, LienForm, MotDePasseForm, ReauthForm
from .models import LienAffilie, ParametresAffiliation, StatutAffilie


def _reseau(request):
    return securite.reseau_de(ip_client(request)) or ip_client(request)


def _page(request, gabarit, contexte=None, statut=200):
    reponse = render(
        request,
        gabarit,
        {**_contexte(request), "noindex": True, "actif": "affilies", **(contexte or {})},
        status=statut,
    )
    reponse["Referrer-Policy"] = (
        "same-origin"  # aucune adresse transmise à l'extérieur ; pas de no-referrer (casserait la protection CSRF)
    )
    return reponse


def affilie_requis(vue):
    @wraps(vue)
    @never_cache
    def enveloppe(request, *args, **kwargs):
        if request.affilie is None:
            if request.affilie_session_expiree:
                messages.info(request, _("Votre session a expiré par sécurité. Reconnectez-vous."))
            return redirect("affilie_connexion")
        return vue(request, *args, **kwargs)

    return enveloppe


def actif_requis(vue):
    @wraps(vue)
    @affilie_requis
    def enveloppe(request, *args, **kwargs):
        if request.affilie.statut != StatutAffilie.ACTIF:
            return redirect("affilie_espace")
        return vue(request, *args, **kwargs)

    return enveloppe


@require_http_methods(["GET"])
def presentation(request):
    return _page(request, "affiliation/presentation.html", {"parametres": ParametresAffiliation.courants()})


@never_cache
@require_http_methods(["GET", "POST"])
def candidature(request):
    if request.affilie is not None:
        return redirect("affilie_espace")
    parametres = ParametresAffiliation.courants()
    form = CandidatureForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            comptes.candidater(
                email=d["email"],
                mot_de_passe=d["mot_de_passe"],
                nom_affiche=d["nom_affiche"],
                telephone=d["telephone"],
                canal=d["canal"],
                charte=d["charte"],
                reseau=_reseau(request),
            )
        except comptes.CandidatureRefusee as refus:
            for champ, message in refus.erreurs.items():
                form.add_error(champ if champ in form.fields else None, message)
            return _page(request, "affiliation/candidature.html", {"form": form, "parametres": parametres}, 400)
        # Réponse UNIFORME (adresse nouvelle ou déjà connue) : aucune énumération.
        messages.success(request, _("Candidature enregistrée. Connectez-vous pour la soumettre à l'équipe."))
        return redirect("affilie_connexion")
    return _page(
        request,
        "affiliation/candidature.html",
        {"form": form, "parametres": parametres},
        200 if request.method == "GET" or form.is_valid() else 400,
    )


@never_cache
@require_http_methods(["GET", "POST"])
def connexion(request):
    if request.affilie is not None:
        return redirect("affilie_espace")
    form = ConnexionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        affilie, motif = comptes.authentifier(
            form.cleaned_data["email"], form.cleaned_data["mot_de_passe"], _reseau(request)
        )
        if motif == "bride":
            form.add_error(None, _("Trop de tentatives. Réessayez dans quelques minutes."))
            return _page(request, "affiliation/connexion.html", {"form": form}, 429)
        if affilie is None or affilie.statut in (StatutAffilie.REFUSE, StatutAffilie.REVOQUE):
            form.add_error(None, _("Adresse ou mot de passe incorrect."))  # message unique : aucune énumération
            return _page(request, "affiliation/connexion.html", {"form": form}, 400)
        comptes.ouvrir_session(request, affilie)
        return redirect("affilie_espace")
    return _page(
        request,
        "affiliation/connexion.html",
        {"form": form},
        200 if request.method == "GET" or form.is_valid() else 400,
    )


@require_POST
@never_cache
def deconnexion(request):
    comptes.fermer_session(request)
    messages.info(request, _("Vous êtes déconnecté."))
    return redirect("affilies")


@affilie_requis
@require_http_methods(["GET", "POST"])
def espace(request):
    a = request.affilie
    if request.method == "POST" and request.POST.get("action") == "soumettre":
        try:
            comptes.soumettre(a.pk)
        except comptes.CandidatureRefusee as refus:
            messages.error(request, refus.erreurs.get("__all__", _("Dossier incomplet.")))
        else:
            messages.success(request, _("Candidature soumise. L'équipe l'examine : aucune réponse automatique."))
        return redirect("affilie_espace")
    return _page(request, "affiliation/espace.html", {"affilie": a, "statuts": StatutAffilie, "rubrique": "espace"})


@actif_requis
@require_http_methods(["GET", "POST"])
def liste_liens(request):
    a = request.affilie
    form = LienForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            try:
                liens.creer_lien(a.pk, produit_slug=form.cleaned_data["produit"], canal=form.cleaned_data["canal"])
            except liens.LienRefuse as refus:
                messages.error(request, refus.message)
            else:
                messages.success(
                    request, _("Lien créé. Copiez-le et partagez-le vous-même : rien n'est envoyé automatiquement.")
                )
            return redirect("affilie_liens")
    items = []
    for lien in LienAffilie.objects.filter(affilie=a).select_related("produit")[:50]:
        url = request.build_absolute_uri(liens.chemin(lien)) if lien.valide() else ""
        items.append({"lien": lien, "url": url, "message": liens.message_de_partage(lien, url) if url else ""})
    produits = Produit.objects.filter(statut="publie").order_by("nom")[:60]
    return _page(
        request,
        "affiliation/liens.html",
        {"items": items, "form": form, "produits": produits, "affilie": a, "rubrique": "liens"},
    )


@actif_requis
@require_POST
def revoquer(request, pk):
    try:
        liens.revoquer_lien(pk, affilie_id=request.affilie.pk)
    except (liens.LienRefuse, LienAffilie.DoesNotExist):
        raise Http404 from None
    messages.success(request, _("Lien révoqué : il ne produira plus d'attribution."))
    return redirect("affilie_liens")


@actif_requis
@require_http_methods(["GET"])
def statistiques(request):
    return _page(
        request,
        "affiliation/statistiques.html",
        {"affilie": request.affilie, "stats": attribution.statistiques(request.affilie), "rubrique": "stats"},
    )


@affilie_requis
@require_http_methods(["GET", "POST"])
def securite_compte(request):
    a = request.affilie
    mdp_form, reauth_form = MotDePasseForm(), ReauthForm()
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "reauth":
            reauth_form = ReauthForm(request.POST)
            if reauth_form.is_valid():
                if comptes.reauthentifier(request, a, reauth_form.cleaned_data["mot_de_passe"], _reseau(request)):
                    messages.success(request, _("Identité reconfirmée pour quelques minutes."))
                    return redirect("affilie_securite")
                reauth_form.add_error(None, _("Mot de passe incorrect ou trop de tentatives."))
        elif action == "mot_de_passe":
            mdp_form = MotDePasseForm(request.POST)
            if mdp_form.is_valid():
                if not a.verifier_mot_de_passe(mdp_form.cleaned_data["actuel"]):
                    mdp_form.add_error("actuel", _("Mot de passe actuel incorrect."))
                else:
                    erreurs = comptes.valider_mot_de_passe(mdp_form.cleaned_data["nouveau"], a)
                    if erreurs:
                        mdp_form.add_error("nouveau", " ".join(erreurs))
                    else:
                        comptes.changer_mot_de_passe(a.pk, mdp_form.cleaned_data["nouveau"])
                        comptes.fermer_session(request)
                        messages.success(request, _("Mot de passe modifié. Reconnectez-vous."))
                        return redirect("affilie_connexion")
        elif action == "deconnecter_partout":
            comptes.invalider_sessions(a.pk)
            comptes.fermer_session(request)
            messages.success(request, _("Toutes vos sessions sont fermées."))
            return redirect("affilie_connexion")
    return _page(
        request,
        "affiliation/securite.html",
        {
            "affilie": a,
            "mdp_form": mdp_form,
            "reauth_form": reauth_form,
            "reauth_ok": comptes.reauth_recente(request),
            "rubrique": "securite",
        },
    )


@affilie_requis
@require_http_methods(["GET"])
def aide(request):
    return _page(request, "affiliation/aide.html", {"affilie": request.affilie, "rubrique": "aide"})
