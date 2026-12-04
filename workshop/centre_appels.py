"""WORKSHOP — centre d'appels (LOT 03, phase D). Contrôles dans reservations/centre_appels.py."""

from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from reservations import centre_appels as ca
from reservations import services as rs
from reservations.models import (
    AppelDemande,
    CanalAppel,
    DemandeReservation,
    JourFerme,
    ParametresReservation,
    PlageHoraire,
    ResultatAppel,
)

from .catalogue import permission

TRAITER = rs.PERM_TRAITER
RAPPELS_MINUTES = ((0, _("Pas de rappel programmé")), (30, _("Dans 30 min")), (120, _("Dans 2 h")), (1440, _("Demain")))


@never_cache
@require_http_methods(["GET"])
@permission(TRAITER)
def file(request):
    maintenant = timezone.now()
    parametres = ParametresReservation.courant()
    demandes = list(ca.file_priorisee(maintenant)[:50])
    plages = list(PlageHoraire.objects.order_by("jour", "ouverture"))
    fermes = set(JourFerme.objects.values_list("date", flat=True))
    for d in demandes:
        d.attente_ouvree = (
            ca.minutes_ouvrees_ecoulees(d.cree_le, maintenant, plages, fermes) if not d.tentatives_rappel else None
        )
        d.prise_par_autre = bool(
            d.agent_id and d.agent_id != request.user.pk and d.prise_le and d.prise_le >= ca._expiree(maintenant)
        )
    mienne = DemandeReservation.objects.filter(agent=request.user, etat__in=ca.ETATS_A_APPELER).first()
    return render(
        request,
        "workshop/centre_appels/file.html",
        {
            "actif": "centre_appels",
            "demandes": demandes,
            "mienne": mienne,
            "ouvert": ca.est_ouvert(maintenant),
            "prochaine_ouverture": ca.prochaine_ouverture(maintenant),
            "objectif": parametres.objectif_rappel_minutes,
            "resultats": ResultatAppel.choices,
            "canaux": CanalAppel.choices,
            "rappels": RAPPELS_MINUTES,
            "appels_mienne": AppelDemande.objects.filter(demande=mienne).select_related("agent")[:10] if mienne else [],
            "maintenant": maintenant,
        },
    )


@require_POST
@permission(TRAITER)
def agir(request):
    quoi = request.POST.get("action", "")
    pk = request.POST.get("demande", "")
    try:
        if quoi == "suivante":
            d = ca.prendre_suivante(request.user)
            messages.success(
                request,
                _("Demande %(r)s prise en charge.") % {"r": d.reference}
                if d
                else _("Aucune demande à appeler pour l’instant."),
            )
        elif quoi == "prendre":
            d = ca.prendre(pk, request.user)
            messages.success(request, _("Demande %(r)s prise en charge.") % {"r": d.reference})
        elif quoi == "liberer":
            ca.liberer(pk, request.user)
            messages.success(request, _("Demande remise dans la file."))
        elif quoi == "appel":
            minutes = request.POST.get("rappel", "0")
            rappel = int(minutes) if minutes.isdigit() else None
            d = ca.noter_appel(
                pk,
                agent=request.user,
                resultat=request.POST.get("resultat", ""),
                canal=request.POST.get("canal", CanalAppel.TELEPHONE),
                note=request.POST.get("note", ""),
                rappel_dans_minutes=rappel,
            )
            if rappel and d.prochain_rappel_le is None and request.POST.get("resultat") != "invalide":
                messages.warning(
                    request,
                    _(
                        "Appel enregistré, mais aucun rappel n’est programmé : le créneau tombe après l’échéance de "
                        "détention du stock ou hors des horaires configurés. Rappelez maintenant si possible."
                    ),
                )
            else:
                messages.success(request, _("Appel enregistré."))
        else:
            messages.error(request, _("Action inconnue."))
    except DemandeReservation.DoesNotExist:
        messages.error(request, _("Demande introuvable."))
    except (ValueError, TypeError):
        messages.error(request, _("Demande introuvable."))
    except ca.AppelRefuse as refus:
        messages.error(request, refus.message)
    reponse = redirect("workshop:centre_appels")
    reponse.status_code = 303
    return reponse


@never_cache
@require_http_methods(["GET"])
@permission(TRAITER, "accounts.voir_coordonnees_clients")
def fiche(request):
    numero = request.GET.get("numero", "")
    resultat, refus = None, ""
    if numero:
        resultat = ca.fiche_par_numero(numero, request.user)
        if resultat is None:
            refus = _("Saisissez le numéro complet (9 chiffres). Aucune recherche par les derniers chiffres.")
    reponse = render(
        request,
        "workshop/centre_appels/fiche.html",
        {"actif": "centre_appels", "numero": numero, "resultat": resultat, "refus": refus},
    )
    reponse["Cache-Control"] = "no-store"
    return reponse
