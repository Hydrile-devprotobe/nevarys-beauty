"""Lecture seule de l'écran W08 (Administration Hub) et du panneau de protection FORTRESS.

Chaque protection affichée est relue à l'instant dans la configuration du serveur ou dans la base : aucune note de
sécurité n'est inventée, et une protection absente (poste de développement, par exemple) s'affiche comme absente."""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.utils.translation import ngettext
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts import equipe as gestion
from accounts import passkeys
from accounts.models import CredentialPasskey, Invitation
from accounts.roles import AFFILIE, NOMS, ROLES
from operations.models import AuditEvent

from .indicateurs import indicateur
from .pilotage import cumul

STATUTS = {
    "actif": ("ok", "i-ok", _l("Actif")),
    "suspendu": ("attente", "i-horloge", _l("Suspendu")),
    "revoque": ("neutre", "i-refus", _l("Révoqué")),
}
SYMBOLES = {
    "Direction": "e-couronne",
    "Administration": "w-cle",
    "Catalogue et Communication": "i-campagne",
    "Logistique": "i-boite",
    "Ventes et centre d'appels": "e-casque",
    "Catalogue et stock": "i-etiquette",
    "Finance": "e-portefeuille",
    "Lecture seule": "i-oeil",
    AFFILIE: "e-partage",
}
DOMAINES = (
    (_l("Équipe"), "gerer_equipe"),
    (_l("Catalogue"), "gerer_catalogue"),
    (_l("Stocks"), "voir_stock"),
    (_l("Commandes"), "voir_commandes"),
    (_l("Finances"), "voir_finance"),
    (_l("Paramètres"), "gerer_reglages"),
)
ROLES_CLES = NOMS[:3]


def comptes():
    """Tous les comptes de l'équipe, rôles et facteurs compris, en quatre requêtes quel que soit leur nombre."""
    equipe = get_user_model().objects.filter(is_staff=True).prefetch_related("groups").order_by("-is_active", "email")
    totp = set(TOTPDevice.objects.filter(confirmed=True).values_list("user_id", flat=True))
    cles = set(CredentialPasskey.objects.filter(confirmed=True).values_list("user_id", flat=True))
    sortie = []
    for u in equipe:
        roles = [g.name for g in u.groups.all() if g.name in gestion.ROLES_ATTRIBUABLES]
        statut = "actif" if u.is_active else ("suspendu" if roles else "revoque")
        sortie.append(
            {
                "user": u,
                "nom": u.get_full_name() or u.email.partition("@")[0],
                "roles": roles,
                "symbole": SYMBOLES.get(roles[0], "e-ecu") if roles else "i-refus",
                "cle": statut,
                "statut": STATUTS[statut],
                "mfa": u.pk in totp or u.pk in cles,
                "passkey": u.pk in cles,
                "passkey_due": u.pk not in cles and u.is_active and passkeys.exigee(u),
                "droits": len(set().union(*(ROLES.get(r, ()) for r in roles))) if roles else 0,
            }
        )
    return sortie


def recuperations():
    """Comptes dont la récupération d'accès attend une seconde personne (demandes de moins de 24 h, encore valables)."""
    cibles = AuditEvent.objects.filter(
        action=AuditEvent.Action.EQUIPE,
        details__operation="recuperation_demandee",
        cree_le__gt=timezone.now() - timedelta(days=1),
    ).values_list("cible_id", flat=True)
    sortie = []
    for u in get_user_model().objects.filter(pk__in={int(c) for c in cibles if c.isdigit()}):
        demande = gestion.demande_recuperation(u)
        if demande:
            sortie.append({"user": u, "demande": demande})
    return sortie


def kpis(equipe, demandes, adresses):
    actifs = [m for m in equipe if m["cle"] == "actif"]
    a_regler = sum(not m["mfa"] or m["passkey_due"] for m in actifs) + len(demandes)
    invitations = Invitation.objects.filter(acceptee_le__isnull=True, revoquee_le__isnull=True)
    echues = invitations.filter(expire_le__lte=timezone.now()).count()
    n = invitations.count()
    etat_invitations = _("en cours") if n else _("aucune à traiter")
    if echues:
        etat_invitations = ngettext("dont %(n)d expirée", "dont %(n)d expirées", echues) % {"n": echues}
    return [
        indicateur(
            _("Collaborateurs actifs"),
            len(actifs),
            "e-groupe",
            "or",
            texte=f"{len(actifs)} / {len(equipe)}",
            serie=cumul(get_user_model().objects.filter(is_staff=True), "date_joined"),
        ),
        indicateur(_("Rôles configurés"), len(NOMS), "e-calque", "violet", note=_("définis en code")),
        indicateur(
            _("Invitations en attente"),
            n,
            "w-courriel",
            "violet",
            note=etat_invitations,
        ),
        indicateur(
            _("Alertes de sécurité"),
            a_regler,
            "i-alerte",
            "rouge" if a_regler else "vert",
            url=adresses["alertes"] if a_regler else None,
            note=_("à régler") if a_regler else _("rien à régler"),
        ),
    ]


def apercu_roles():
    return [
        {
            "nom": nom,
            "symbole": SYMBOLES[nom],
            "droits": len(ROLES[nom]),
            "domaines": [(titre, ("accounts", code) in ROLES[nom]) for titre, code in DOMAINES],
        }
        for nom in ROLES_CLES
    ]


def _journal_protege():
    """Le journal d'audit refuse-t-il toute modification ? Les déclencheurs PostgreSQL sont relus, pas supposés."""
    with connection.cursor() as c:
        c.execute(
            "SELECT count(*) FROM pg_trigger WHERE tgrelid = to_regclass('operations_auditevent') "
            "AND tgname IN ('operations_audit_append_only', 'operations_audit_sans_vidage') AND tgenabled <> 'D'"
        )
        return c.fetchone()[0] == 2


def protections(equipe=None):
    """Panneau FORTRESS : cinq protections vérifiées à l'instant. À n'appeler qu'avec accounts.voir_supervision."""
    actifs = [m for m in (equipe if equipe is not None else comptes()) if m["cle"] == "actif"]
    proteges = sum(m["mfa"] for m in actifs)
    hors_ligne = _("non imposé")
    lignes = [
        (
            "e-ecu",
            _("Second facteur"),
            settings.NEVARYS_MFA_OBLIGATOIRE and proteges == len(actifs),
            f"{proteges} / {len(actifs)}",
        ),
        (
            "i-cadenas",
            _("Accès chiffré"),
            bool(settings.SECURE_SSL_REDIRECT),
            _("HTTPS imposé") if settings.SECURE_SSL_REDIRECT else hors_ligne,
        ),
        (
            "w-ecran",
            _("Sessions protégées"),
            bool(settings.SESSION_COOKIE_SECURE and settings.SESSION_COOKIE_HTTPONLY),
            _("témoins sécurisés") if settings.SESSION_COOKIE_SECURE else hors_ligne,
        ),
        ("e-document", _("Journal d’audit"), _journal_protege(), _("ajout seul")),
        (
            "w-serveur",
            _("Hôte isolé"),
            settings.NEVARYS_WORKSHOP_HOST != settings.NEVARYS_BEAUTY_HOST,
            _("vérifié"),
        ),
    ]
    controles = [{"symbole": s, "libelle": t, "ok": ok, "note": n} for s, t, ok, n in lignes]
    ok = sum(c["ok"] for c in controles)
    return {
        "controles": controles,
        "ok": ok,
        "total": len(controles),
        "pourcent": round(100 * ok / len(controles)),
        "trait": f"{100 * ok / len(controles):.0f} 100",
        "etat": ("ok", "i-ok", _("Complet")) if ok == len(controles) else ("attente", "i-alerte", _("À compléter")),
    }
