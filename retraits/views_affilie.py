"""Espace affilié — retraits SIMULÉS. Désactivé par défaut ; bandeau SIMULATION ; aucune donnée client ni autre affilié.

Parcours : bénéficiaire fictif (code simulé, authentification récente exigée) → aperçu (brut, frais, net) →
confirmation explicite → réservation des fonds. L'issue incertaine n'est jamais présentée comme un échec à rejouer."""

import secrets

from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Sum
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from affiliation import comptes, second_facteur, tableau
from affiliation.views import _page, actif_requis
from commissions.services import CommissionRefusee

from . import services
from .models import DemandeRetrait, ParametresRetrait, StatutRetrait

# Libellés destinés à l'affilié : français simple, sans jargon, sans incitation à rejouer.
ETAT_AFFILIE = {
    StatutRetrait.RESERVE: _("Demande reçue, en cours d'examen"),
    StatutRetrait.EN_REVUE: _("Demande reçue, en cours d'examen"),
    StatutRetrait.APPROUVE: _("Approuvée, envoi en préparation"),
    StatutRetrait.SOUMIS: _("Envoi en cours"),
    StatutRetrait.EN_ATTENTE: _("Envoi en cours"),
    StatutRetrait.INCERTAIN: _("En cours de vérification par l'équipe : ne refaites pas la demande"),
    StatutRetrait.REUSSI: _("Versé (simulation)"),
    StatutRetrait.ECHEC: _("Non effectué, fonds restitués"),
    StatutRetrait.REJETE: _("Refusé, fonds restitués"),
    StatutRetrait.ANNULE: _("Annulé, fonds restitués"),
}


ACTIONS_SENSIBLES = ("beneficiaire", "code", "demander", "annuler")


def _total_verse(affilie):
    """Somme nette des retraits SIMULÉS menés à terme."""
    reussis = DemandeRetrait.objects.filter(affilie=affilie, statut=StatutRetrait.REUSSI)
    return reussis.aggregate(t=Sum("montant_net"))["t"] or 0


def _visible():
    return bool(settings.NEVARYS_RETRAITS_SIMULATION and ParametresRetrait.courants().actif)


@actif_requis
@require_http_methods(["GET", "POST"])
def retraits_affilie(request):
    a = request.affilie
    visible = _visible()
    apercu = None
    if request.method == "POST":
        if not visible:
            messages.info(request, _("Les retraits ne sont pas activés."))
            return redirect("affilie_retraits")
        action = request.POST.get("action", "")
        # E02 V02 : bénéficiaire, demande et annulation exigent un code récent de l'application d'authentification.
        if action in ACTIONS_SENSIBLES and second_facteur.requis(a) and not comptes.facteur_recent(request):
            messages.error(
                request, _("Confirmez avec votre application d'authentification, puis recommencez l'opération.")
            )
            return redirect("affilie_securite")
        try:
            if action == "beneficiaire":
                services.ajouter_beneficiaire(
                    a.pk,
                    request.POST.get("operateur", ""),
                    request.POST.get("numero", ""),
                    reauth_recente=comptes.reauth_recente(request),
                )
                messages.info(
                    request, _("Un code de vérification (simulé) a été adressé à ce numéro. Valable 10 minutes.")
                )
            elif action == "code":
                services.verifier_beneficiaire(a.pk, request.POST.get("code", ""))
                messages.success(request, _("Bénéficiaire vérifié (simulation)."))
            elif action == "apercu":
                montant = _entier(request.POST.get("montant"))
                p = ParametresRetrait.courants()
                if montant is None or montant <= 0:
                    raise CommissionRefusee("montant", _("Montant entier en FCFA, supérieur à zéro."))
                frais = p.frais_pour(montant)
                apercu = {
                    "montant": montant,
                    "frais": frais,
                    "net": max(montant - frais, 0),
                    "cle": secrets.token_urlsafe(16),
                }
            elif action == "demander":
                if request.POST.get("confirme") != "oui":
                    raise CommissionRefusee("confirmation", _("Cochez la case de confirmation pour continuer."))
                montant = _entier(request.POST.get("montant"))
                demande, cree = services.demander_retrait(a.pk, montant, request.POST.get("cle", ""))
                messages.success(
                    request,
                    _("Demande enregistrée : %(r)s. Les fonds sont réservés pendant l'examen.")
                    % {"r": demande.reference}
                    if cree
                    else _("Cette demande était déjà enregistrée : %(r)s.") % {"r": demande.reference},
                )
            elif action == "annuler":
                services.annuler_par_affilie(_entier(request.POST.get("demande")), a.pk)
                messages.success(request, _("Demande annulée : les fonds sont de nouveau disponibles."))
            else:
                raise CommissionRefusee("action", _("Action inconnue."))
        except CommissionRefusee as refus:
            messages.error(request, refus.message)
        except DemandeRetrait.DoesNotExist:
            messages.error(request, _("Demande introuvable."))
        if apercu is None:
            return redirect("affilie_retraits")
    contexte = {
        "affilie": a,
        "rubrique": "finance",
        "visible": visible,
        "apercu": apercu,
        "commissions": tableau.commissions(a),
    }
    if visible:
        p = ParametresRetrait.courants()
        b = services.beneficiaire_courant(a)
        en_attente = a.beneficiaires_retrait.filter(statut="a_verifier").first()
        qs = DemandeRetrait.objects.filter(affilie=a).only(
            "reference", "montant_brut", "frais", "montant_net", "statut", "cree_le"
        )
        contexte.update(
            {
                "soldes": services.soldes(a),
                "verse": _total_verse(a),
                "beneficiaire": b,
                "beneficiaire_en_attente": en_attente,
                "reauth": comptes.reauth_recente(request),
                "page": Paginator(qs.order_by("-cree_le", "-id"), 10).get_page(request.GET.get("page")),
                "etats": {k.value: v for k, v in ETAT_AFFILIE.items()},
                "parametres": p,
                "now": timezone.now(),
                "cle": secrets.token_urlsafe(16),
            }
        )
    return _page(request, "affiliation/retraits.html", contexte)


def _entier(valeur):
    try:
        return int(str(valeur).strip())
    except (TypeError, ValueError):
        return None
