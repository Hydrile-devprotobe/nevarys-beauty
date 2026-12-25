"""WORKSHOP — équipe et sécurité (W005, W155, W160, W170), profil professionnel (W171), catégories (W019).

Lecture des rôles et permissions : la source unique reste accounts/roles.py (revue en code) ; aucune permission n'est
modifiable depuis l'interface. La récupération d'accès (réinitialisation du MFA) est réservée à la Direction, motivée,
tracée et ferme les sessions du compte. Aucun secret (mot de passe, code, clé TOTP) n'est affiché ni journalisé."""

from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views.decorators.http import require_http_methods, require_POST

from accounts import equipe as gestion
from accounts import mfa, passkeys
from accounts.models import Invitation
from accounts.roles import NOMS, PERMISSIONS, ROLES, ROLES_SANS_WORKSHOP, ROLES_SENSIBLES, roles_de
from catalog.models import Categorie
from customers import services as comptes
from operations.models import AuditEvent, journaliser

from . import pilotage_equipe as ecran
from .catalogue import permission
from .pilotage import adresse, filtre

ACTIONS_SECURITE = [
    AuditEvent.Action.CONNEXION,
    AuditEvent.Action.DECONNEXION,
    AuditEvent.Action.MFA_ACTIVE,
    AuditEvent.Action.MFA_REINITIALISE,
    AuditEvent.Action.COMPTE_CREE,
    AuditEvent.Action.MOT_DE_PASSE_MODIFIE,
    AuditEvent.Action.CODE_SECOURS_UTILISE,
    AuditEvent.Action.ROLES_MODIFIES,
    AuditEvent.Action.EQUIPE,
]
PERMISSIONS_RESA = [
    ("demandes_resa", "traiter_demandes", _l("Traiter les demandes de réservation (centre d'appels)")),
    ("demandes_resa", "convertir_demandes", _l("Convertir une demande confirmée en commande")),
    ("demandes_resa", "regler_reservations", _l("Régler le parcours de réservation")),
]


MEMBRES_PAR_PAGE = 6
FILTRES = ("role", "statut", "facteur", "q")


def _onglets(request):
    droit = request.user.has_perm
    return [
        o
        for o, ok in (
            (
                {"url": reverse("workshop:securite"), "titre": _("Utilisateurs"), "symbole": "e-groupe", "actif": True},
                1,
            ),
            ({"url": "#t-roles", "titre": _("Rôles"), "symbole": "e-calque"}, 1),
            ({"url": "#t-permissions", "titre": _("Permissions"), "symbole": "e-ecu"}, 1),
            (
                {"url": reverse("workshop:supervision"), "titre": _("Sécurité"), "symbole": "i-cadenas"},
                droit("accounts.voir_supervision"),
            ),
            (
                {"url": reverse("workshop:reglages"), "titre": _("Paramètres"), "symbole": "i-reglages"},
                droit("accounts.gerer_reglages"),
            ),
        )
        if ok
    ]


def _filtres(request):
    facteurs = [("sans", _("À compléter")), ("avec", _("Actif"))]
    return [
        filtre(request, FILTRES, "role", _("Rôle"), "e-calque", [(n, n) for n in NOMS], _("Tous")),
        filtre(
            request,
            FILTRES,
            "statut",
            _("Statut"),
            "i-ok",
            [(cle, titre) for cle, (_etat, _symbole, titre) in ecran.STATUTS.items()],
            _("Tous"),
        ),
        filtre(request, FILTRES, "facteur", _("Second facteur"), "e-ecu", facteurs, _("Tous")),
    ]


def _retenir(equipe, g):
    """Filtres de la liste, appliqués en mémoire : l'équipe est petite et déjà lue pour les indicateurs."""
    if g.get("role"):
        equipe = [m for m in equipe if g["role"] in m["roles"]]
    if g.get("statut"):
        equipe = [m for m in equipe if m["cle"] == g["statut"]]
    if g.get("facteur") in ("avec", "sans"):
        complet = g["facteur"] == "avec"
        equipe = [m for m in equipe if (m["mfa"] and not m["passkey_due"]) == complet]
    terme = " ".join(g.get("q", "").split())[:60].casefold()
    if terme:
        equipe = [m for m in equipe if terme in f"{m['nom']} {m['user'].email} {' '.join(m['roles'])}".casefold()]
    return equipe


def _compte_gere(request, equipe):
    """Fiche de gestion ouverte par ?compte=… ; jamais son propre compte (il se gère dans le profil)."""
    m = next((m for m in equipe if str(m["user"].pk) == request.GET.get("compte")), None)
    if m is None:
        return None
    u = m["user"]
    return m | {
        "soi": u == request.user,
        "codes": mfa.codes_restants(u),
        "passkeys": passkeys.de(u).count(),
        "recuperation": gestion.demande_recuperation(u) if passkeys.recuperation_a_deux(u) else None,
    }


@require_http_methods(["GET"])
@permission("accounts.gerer_equipe")
def securite(request):
    equipe = ecran.comptes()
    demandes = ecran.recuperations()
    base = reverse("workshop:securite")
    page = Paginator(_retenir(equipe, request.GET), MEMBRES_PAR_PAGE).get_page(request.GET.get("page"))
    matrice = [
        {"code": code, "libelle": libelle, "roles": [("accounts", code) in ROLES[n] for n in NOMS]}
        for code, libelle in PERMISSIONS
    ] + [
        {"code": code, "libelle": libelle, "roles": [(app, code) in ROLES[n] for n in NOMS]}
        for app, code, libelle in PERMISSIONS_RESA
    ]
    evenements = AuditEvent.objects.filter(action__in=ACTIONS_SECURITE).select_related("acteur").order_by("-cree_le")
    return render(
        request,
        "workshop/equipe/securite.html",
        {
            "actif": "securite",
            "kpis": ecran.kpis(equipe, demandes, {"alertes": f"{base}?facteur=sans#t-membres"}),
            "onglets": _onglets(request),
            "page": page,
            "filtres": _filtres(request),
            "parametres": adresse(request, FILTRES).removeprefix("?"),
            "conserves": [(c, request.GET[c]) for c in FILTRES if c != "q" and request.GET.get(c)],
            "recherche": request.GET.get("q", "")[:60],
            "gere": _compte_gere(request, equipe),
            "inviter": "inviter" in request.GET,
            "roles_cles": ecran.apercu_roles(),
            "domaines": [titre for titre, _code in ecran.DOMAINES],
            "demandes": demandes,
            "niveau": ecran.protections(equipe) if request.user.has_perm("accounts.voir_supervision") else None,
            "actions": [
                {"url": f"{base}?inviter=1#t-membres", "symbole": "e-groupe", "libelle": _("Inviter un collaborateur")},
                {"url": "#t-permissions", "symbole": "e-calque", "libelle": _("Consulter les droits")},
                {
                    "url": f"{base}?facteur=avec#t-membres",
                    "symbole": "e-ecu",
                    "libelle": _("Réinitialiser un second facteur"),
                },
                {"url": "#t-journal", "symbole": "e-document", "libelle": _("Lire le journal")},
            ],
            "colonnes": NOMS,
            "roles_attribuables": [*NOMS, *ROLES_SANS_WORKSHOP],
            "roles_sensibles": ROLES_SENSIBLES,
            "est_direction": "Direction" in roles_de(request.user),
            "invitations": Invitation.objects.filter(acceptee_le__isnull=True, revoquee_le__isnull=True)
            .select_related("cree_par")
            .order_by("-cree_le")[:50],
            "matrice": matrice,
            "evenements": evenements[:25],
            "mfa_obligatoire": settings.NEVARYS_MFA_OBLIGATOIRE,
            "passkey_obligatoire": passkeys.exigence_active(),
        },
    )


@require_POST
@permission("accounts.gerer_equipe")
def reinitialiser_mfa(request, pk):
    """Récupération d'accès (W005) : perte du téléphone et des codes de secours."""
    cible = get_object_or_404(get_user_model(), pk=pk, is_staff=True)
    motif = " ".join(request.POST.get("motif", "").split())[:200]
    if (set(roles_de(cible)) & set(ROLES_SENSIBLES)) and "Direction" not in roles_de(request.user):
        messages.error(
            request, _("Seule la Direction réinitialise le second facteur de la Direction ou de l'Administration.")
        )
    elif cible == request.user:
        messages.error(
            request,
            _("Votre propre second facteur se réinitialise par une autre personne de la Direction."),
        )
    elif len(motif) < 5:
        messages.error(request, _("Indiquez le motif de la réinitialisation."))
    else:
        try:
            faite = gestion.recuperer_acces(acteur=request.user, cible_id=cible.pk, motif=motif)
        except gestion.EquipeRefusee as refus:
            messages.error(request, refus.message)
        else:
            if faite:
                texte = _("Second facteur réinitialisé : sessions fermées, nouvel enrôlement possible pendant 24 h.")
                messages.success(request, texte)
            else:
                texte = _("Demande enregistrée : une autre personne habilitée doit la confirmer sous 24 h.")
                messages.warning(request, texte)
    return redirect("workshop:securite")


def _executer(request, fonction, succes, **kwargs):
    try:
        fonction(acteur=request.user, **kwargs)
    except gestion.EquipeRefusee as refus:
        messages.error(request, refus.message)
    except get_user_model().DoesNotExist:
        messages.error(request, _("Compte introuvable."))
    else:
        messages.success(request, succes)
    return redirect("workshop:securite")


@require_POST
@permission("accounts.gerer_equipe")
def inviter(request):
    return _executer(
        request,
        gestion.inviter,
        _("Invitation enregistrée : le lien personnel part par la file de messages (valable 72 h)."),
        email=request.POST.get("email", ""),
        roles=request.POST.getlist("roles"),
    )


@require_POST
@permission("accounts.gerer_equipe")
def revoquer_invitation(request, pk):
    get_object_or_404(Invitation, pk=pk)
    return _executer(request, gestion.revoquer_invitation, _("Invitation révoquée."), invitation_id=pk)


@require_POST
@permission("accounts.gerer_equipe")
def membre(request, pk):
    """Rôles, suspension, réactivation, révocation : règles et traces dans accounts/equipe.py."""
    action = request.POST.get("action", "")
    motif = request.POST.get("motif", "")
    if action == "roles":
        return _executer(
            request,
            gestion.modifier_roles,
            _("Rôles enregistrés, sessions du compte fermées."),
            cible_id=pk,
            roles=request.POST.getlist("roles"),
        )
    if action == "suspendre":
        return _executer(request, gestion.suspendre, _("Compte suspendu, sessions fermées."), cible_id=pk, motif=motif)
    if action == "reactiver":
        return _executer(request, gestion.reactiver, _("Compte réactivé."), cible_id=pk, motif=motif)
    if action == "revoquer":
        return _executer(
            request,
            gestion.revoquer,
            _("Accès révoqué : compte désactivé, rôles retirés, rien supprimé."),
            cible_id=pk,
            motif=motif,
        )
    messages.error(request, _("Action inconnue."))
    return redirect("workshop:securite")


class ProfilForm(forms.Form):
    first_name = forms.CharField(
        label=_("Prénom"),
        max_length=150,
        widget=forms.TextInput(attrs={"class": "saisie", "autocomplete": "given-name"}),
    )
    last_name = forms.CharField(
        label=_("Nom"),
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "saisie", "autocomplete": "family-name"}),
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.acces_workshop")
def profil(request):
    user = request.user
    form = ProfilForm(
        request.POST if request.POST.get("action") == "profil" else None,
        initial={"first_name": user.first_name, "last_name": user.last_name},
    )
    donnees_mdp, essai = None, None
    if request.method == "POST" and request.POST.get("action") == "mot_de_passe":
        # Le mot de passe actuel ne se devine pas depuis une session ouverte : essai compté avant la vérification,
        # aux seuils de la connexion (django-axes).
        essai = comptes.consommer(
            "mdp-equipe", user.pk, settings.AXES_FAILURE_LIMIT, timedelta(hours=settings.AXES_COOLOFF_TIME)
        )
        if essai.autorise:
            donnees_mdp = request.POST
        else:
            messages.error(request, _("Trop de tentatives. Patientez quelques minutes."))
    mdp = PasswordChangeForm(user, donnees_mdp)
    for champ in mdp.fields.values():
        champ.widget.attrs["class"] = "saisie"
    if request.method == "POST":
        if request.POST.get("action") == "profil" and form.is_valid():
            user.first_name, user.last_name = form.cleaned_data["first_name"], form.cleaned_data["last_name"]
            user.save(update_fields=["first_name", "last_name"])
            messages.success(request, _("Profil enregistré."))
            return redirect("workshop:profil")
        if donnees_mdp is not None and "old_password" not in mdp.errors:
            comptes.liberer_reservation(essai.reservation)  # mot de passe actuel correct : l'essai est rendu
        if donnees_mdp is not None and mdp.is_valid():
            mdp.save()
            update_session_auth_hash(request, user)  # cette session reste ouverte, les autres sont invalidées
            journaliser(AuditEvent.Action.MOT_DE_PASSE_MODIFIE, acteur=user, cible=user)
            messages.success(request, _("Mot de passe modifié."))
            return redirect("workshop:profil")
    return render(
        request,
        "workshop/equipe/profil.html",
        {
            "actif": "profil",
            "form": form,
            "mdp": mdp,
            "roles": [g.name for g in user.groups.all()],
            "mfa_actif": mfa.a_mfa_actif(user),
            "codes": mfa.codes_restants(user),
            "passkeys": passkeys.de(user).count(),
            "activite": AuditEvent.objects.filter(acteur=user).order_by("-cree_le")[:10],
        },
    )


class CategorieForm(forms.ModelForm):
    class Meta:
        model = Categorie
        fields = ["nom", "slug", "ordre", "meta_description"]
        widgets = {k: forms.TextInput(attrs={"class": "saisie"}) for k in ("nom", "slug", "meta_description")}


@require_http_methods(["GET", "POST"])
@permission("catalog.view_categorie")
def categories(request):
    peut = request.user.has_perm("catalog.add_categorie")
    form = CategorieForm(request.POST or None) if peut else None
    if request.method == "POST":
        if not peut:
            return render(request, "workshop/403.html", status=403)
        if form.is_valid():
            c = form.save()
            journaliser(
                AuditEvent.Action.REFERENTIEL_MODIFIE, acteur=request.user, cible=c, operation="categorie_creee"
            )
            messages.success(request, _("Catégorie « %(n)s » créée.") % {"n": c.nom})
            return redirect("workshop:categories")
    liste = Categorie.objects.annotate(n=Count("produits")).order_by("ordre", "nom")
    return render(
        request, "workshop/equipe/categories.html", {"actif": "categories", "liste": liste, "form": form, "peut": peut}
    )
