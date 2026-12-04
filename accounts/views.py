"""Connexion WORKSHOP en deux étapes : mot de passe puis TOTP."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.utils.translation import ngettext
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST
from django_otp import login as otp_login
from django_otp import match_token
from django_otp.plugins.otp_static.models import StaticDevice

from operations.models import AuditEvent, journaliser

from . import mfa
from .forms import CodeForm, CodeTotpForm, ConnexionForm

CLE_SUIVANT = "nevarys_suivant"


def _suivant_sur(request, valeur):
    if valeur and url_has_allowed_host_and_scheme(
        valeur, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return valeur
    return None


def _destination(request):
    return request.session.pop(CLE_SUIVANT, None) or reverse("workshop:tableau")


def _etape_mfa(request):
    if not settings.NEVARYS_MFA_OBLIGATOIRE:  # recette : le mot de passe suffit
        journaliser(AuditEvent.Action.CONNEXION, acteur=request.user, motif="sans second facteur (recette)")
        return redirect(_destination(request))
    return redirect("comptes:verification" if mfa.a_mfa_actif(request.user) else "comptes:enrolement")


@sensitive_post_parameters("password")
@csrf_protect
@never_cache
@require_http_methods(["GET", "POST"])
def connexion(request):
    if request.user.is_authenticated and request.user.is_verified():
        return redirect(_destination(request))
    suivant = _suivant_sur(request, request.POST.get("next") or request.GET.get("next"))
    form = ConnexionForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        auth_login(request, form.get_user())  # nouvelle clé de session
        if suivant:
            request.session[CLE_SUIVANT] = suivant
        return _etape_mfa(request)
    # Arrivée depuis une page protégée (session expirée ou absente) : message explicite (W006).
    expiree = request.method == "GET" and bool(suivant)
    return render(request, "comptes/connexion.html", {"form": form, "next": suivant or "", "session_expiree": expiree})


def _exiger_premiere_etape(request):
    if not request.user.is_authenticated:
        return redirect("comptes:connexion")
    if request.user.is_verified():
        return redirect(_destination(request))
    return None


def _attente_message(secondes):
    return ngettext(
        "Trop d'essais. Réessayez dans %(s)d seconde.", "Trop d'essais. Réessayez dans %(s)d secondes.", secondes
    ) % {"s": secondes}


def _attente_restante(user):
    """Secondes avant le prochain essai si tous les appareils sont bloqués."""
    attentes = []
    for appareil in [mfa.totp_confirme(user), StaticDevice.objects.filter(user=user, confirmed=True).first()]:
        if appareil is None:
            continue
        autorise, info = appareil.verify_is_allowed()
        if autorise:
            return 0
        if info and info.get("locked_until"):
            attentes.append(max(1, int((info["locked_until"] - timezone.now()).total_seconds())))
    return min(attentes) if attentes else 0


@sensitive_post_parameters("jeton")
@csrf_protect
@never_cache
@require_http_methods(["GET", "POST"])
def verification(request):
    if (reponse := _exiger_premiere_etape(request)) is not None:
        return reponse
    if not mfa.a_mfa_actif(request.user):
        return redirect("comptes:enrolement")
    form = CodeForm(request.POST or None)
    attente = 0
    if request.method == "POST" and form.is_valid():
        attente = _attente_restante(request.user)
        appareil = None if attente else match_token(request.user, form.cleaned_data["jeton"])
        if appareil is not None:
            otp_login(request, appareil)
            request.session.cycle_key()
            journaliser(AuditEvent.Action.CONNEXION, acteur=request.user)
            if isinstance(appareil, StaticDevice):
                journaliser(AuditEvent.Action.CODE_SECOURS_UTILISE, acteur=request.user, cible=request.user)
                messages.warning(
                    request,
                    _("Code de secours utilisé. Il vous en reste %(n)d.") % {"n": mfa.codes_restants(request.user)},
                )
            return redirect(_destination(request))
        form.add_error(
            "jeton",
            _("Code incorrect ou expiré.") if not attente else _attente_message(attente),
        )
    return render(request, "comptes/verification.html", {"form": form, "attente": attente})


@sensitive_post_parameters("jeton")
@csrf_protect
@never_cache
@require_http_methods(["GET", "POST"])
def enrolement(request):
    if (reponse := _exiger_premiere_etape(request)) is not None:
        return reponse
    user = request.user
    if mfa.a_mfa_actif(user):
        return redirect("comptes:verification")
    if not user.peut_enroler_mfa():
        auth_logout(request)
        return render(request, "comptes/mfa_bloque.html", status=403)
    appareil = mfa.totp_en_attente(user)
    form = CodeTotpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        autorise, info = appareil.verify_is_allowed()
        if not autorise:
            secondes = max(1, int((info["locked_until"] - timezone.now()).total_seconds())) if info else 1
            form.add_error("jeton", _attente_message(secondes))
        elif appareil.verify_token(form.cleaned_data["jeton"]):
            codes = mfa.confirmer_enrolement(user, appareil)
            otp_login(request, appareil)
            request.session.cycle_key()
            journaliser(AuditEvent.Action.CONNEXION, acteur=user)
            return render(request, "comptes/codes_secours.html", {"codes": codes, "premier": True})
        else:
            form.add_error("jeton", _("Code incorrect. Vérifiez l'heure de votre téléphone et réessayez."))
    return render(
        request,
        "comptes/enrolement.html",
        {
            "form": form,
            "qr": mfa.qr_code_data_uri(appareil.config_url),
            "secret": mfa.secret_lisible(appareil),
            "fin": user.mfa_enrolement_jusqu_a,
        },
    )


@sensitive_post_parameters("jeton")
@csrf_protect
@never_cache
@require_http_methods(["GET", "POST"])
def gestion_mfa(request):
    """Compte vérifié (middleware) : régénérer ses codes de secours."""
    form = CodeTotpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        appareil = mfa.totp_confirme(request.user)
        if appareil and appareil.verify_token(form.cleaned_data["jeton"]):
            codes = mfa.creer_codes_secours(request.user)
            journaliser(AuditEvent.Action.CODES_SECOURS_REGENERES, acteur=request.user, cible=request.user)
            return render(request, "comptes/codes_secours.html", {"codes": codes, "premier": False})
        form.add_error("jeton", _("Code incorrect ou expiré."))
    return render(
        request,
        "comptes/gestion_mfa.html",
        {
            "form": form,
            "restants": mfa.codes_restants(request.user),
        },
    )


@csrf_protect
@require_POST
def deconnexion(request):
    if request.user.is_authenticated:
        journaliser(AuditEvent.Action.DECONNEXION, acteur=request.user)
    auth_logout(request)
    messages.info(request, _("Vous êtes déconnecté."))
    return redirect("comptes:connexion")


# --- Invitation d'un membre (LOT 03) -----------------------------------------------------------------------


@sensitive_post_parameters("mot_de_passe", "confirmation")
@csrf_protect
@never_cache
@require_http_methods(["GET", "POST"])
def invitation(request, jeton):
    """Acceptation d'une invitation : compte nominatif, mot de passe choisi, puis enrôlement MFA à la connexion."""
    from . import equipe
    from .forms import InvitationForm

    invite = equipe.invitation_par_jeton(jeton)
    if invite is None:
        return render(request, "comptes/invitation.html", {"invalide": True}, status=404)
    if request.method == "POST" and request.user.is_authenticated:
        # Jamais d'acceptation depuis une autre session ; un simple affichage (GET) ne déconnecte personne.
        auth_logout(request)
    form = InvitationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            equipe.accepter_invitation(jeton=jeton, prenom=d["prenom"], nom=d["nom"], mot_de_passe=d["mot_de_passe"])
        except equipe.EquipeRefusee as refus:
            form.add_error("mot_de_passe" if refus.code == "mot_de_passe" else None, refus.message)
        else:
            messages.success(request, _("Compte créé : connectez-vous puis activez votre second facteur."))
            return redirect("comptes:connexion")
    reponse = render(request, "comptes/invitation.html", {"form": form, "email": invite.email, "roles": invite.roles})
    reponse["Referrer-Policy"] = "no-referrer"  # le jeton figure dans l'adresse
    return reponse
