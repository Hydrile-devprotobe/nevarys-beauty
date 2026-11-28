"""WORKSHOP — CRM (D02). Direction : fiches, notes, historiques. Catalogue et Communication : agrégats seulement.

Chaque consultation de données nominatives est journalisée (qui, quoi, quand), sans recopier de donnée personnelle.
"""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from customers import crm
from customers.models import Contact, NoteContact
from operations.models import AuditEvent, journaliser

from .catalogue import permission

PAR_PAGE = 30


def _entier(valeur):
    try:
        n = int(valeur)
    except (TypeError, ValueError):
        return None
    return n if 0 <= n <= 1_000_000_000 else None


def _lister(request, segment_impose=""):
    toutes = crm.lignes()
    segment = segment_impose or request.GET.get("segment", "")
    zone = request.GET.get("zone", "")
    compte = request.GET.get("compte", "")
    actualites = request.GET.get("actualites", "")
    montant_min = _entier(request.GET.get("montant_min"))
    recherche = request.GET.get("q", "").strip()[:80]
    resultat = crm.filtrer(
        toutes,
        segment=segment,
        zone=zone,
        compte=compte,
        actualites=actualites,
        montant_min=montant_min,
        recherche=recherche,
    )
    try:
        numero = max(1, int(request.GET.get("page", 1)))
    except ValueError:
        numero = 1
    debut = (numero - 1) * PAR_PAGE
    journaliser(
        AuditEvent.Action.CRM_ACCES,
        acteur=request.user,
        objet="liste",
        segment=segment or "tous",
        filtres=sorted(k for k in ("zone", "compte", "actualites", "montant_min", "q") if request.GET.get(k)),
        resultats=len(resultat),
    )
    return {
        "lignes": resultat[debut : debut + PAR_PAGE],
        "total": len(resultat),
        "segment": segment,
        "zone": zone,
        "compte": compte,
        "actualites": actualites,
        "montant_min": montant_min,
        "recherche": recherche,
        "zones": crm.zones_connues(toutes),
        "segments": crm.SEGMENTS,
        "precedente": numero - 1 if numero > 1 else None,
        "suivante": numero + 1 if len(resultat) > debut + PAR_PAGE else None,
    }


@require_http_methods(["GET"])
@permission("accounts.voir_crm")
def liste(request):
    return render(request, "workshop/crm/liste.html", {"actif": "clients", "titre": _("Clients"), **_lister(request)})


@require_http_methods(["GET"])
@permission("accounts.voir_crm")
def vip(request):
    contexte = _lister(request, segment_impose="vip")
    return render(
        request,
        "workshop/crm/liste.html",
        {
            "actif": "clients",
            "titre": _("Clients VIP"),
            "vip": True,
            "definition": crm.definitions_segments()["vip"],
            **contexte,
        },
    )


def _contact(pk):
    return get_object_or_404(Contact.objects.select_related("client"), pk=pk, profil_clos=False)


def _ligne(contact):
    return next((x for x in crm.lignes() if x.contact.pk == contact.pk), None)


@require_http_methods(["GET"])
@permission("accounts.voir_crm")
def fiche(request, pk):
    contact = _contact(pk)
    journaliser(AuditEvent.Action.CRM_ACCES, acteur=request.user, cible=contact, objet="fiche")
    derniere = crm.commandes_du_contact(contact).first()
    return render(
        request,
        "workshop/crm/fiche.html",
        {
            "actif": "clients",
            "contact": contact,
            "ligne": _ligne(contact),
            "preferences": crm.preferences(contact),
            "interactions": crm.interactions(contact)[:50],
            "telephone": derniere.telephone
            if derniere and request.user.has_perm("accounts.voir_coordonnees_clients")
            else "",
            "notes": contact.notes.all(),
            "segments": crm.SEGMENTS,
        },
    )


@require_http_methods(["GET"])
@permission("accounts.voir_crm")
def historique(request, pk):
    contact = _contact(pk)
    journaliser(AuditEvent.Action.CRM_ACCES, acteur=request.user, cible=contact, objet="historique")
    return render(
        request,
        "workshop/crm/historique.html",
        {
            "actif": "clients",
            "contact": contact,
            "commandes": crm.commandes_du_contact(contact),
            "preferences": crm.preferences(contact),
        },
    )


@require_POST
@permission("accounts.voir_crm")
def note_ajouter(request, pk):
    contact = _contact(pk)
    texte = (request.POST.get("texte") or "").strip()
    if not texte:
        messages.error(request, _("Saisissez la note."))
    else:
        note = NoteContact.objects.create(
            contact=contact, auteur=request.user, auteur_libelle=request.user.get_full_name(), texte=texte[:1000]
        )
        journaliser(AuditEvent.Action.CRM_NOTE, acteur=request.user, cible=contact, operation="ajout", note=note.pk)
        messages.success(request, _("Note enregistrée."))
    return redirect("workshop:client", pk=contact.pk)


@require_POST
@permission("accounts.voir_crm")
def note_supprimer(request, pk, note_pk):
    contact = _contact(pk)
    note = get_object_or_404(NoteContact, pk=note_pk, contact=contact)
    note.delete()
    journaliser(AuditEvent.Action.CRM_NOTE, acteur=request.user, cible=contact, operation="suppression", note=note_pk)
    messages.success(request, _("Note supprimée."))
    return redirect("workshop:client", pk=contact.pk)


@require_http_methods(["GET"])
@permission("accounts.voir_agregats_crm")
def segments(request):
    return render(
        request,
        "workshop/crm/segments.html",
        {
            "actif": "segments",
            "segments": crm.agregats_segments(),
            "peut_detail": request.user.has_perm("accounts.voir_crm"),
        },
    )


@require_http_methods(["GET"])
@permission("accounts.voir_agregats_crm")
def preferences(request):
    toutes = crm.lignes()
    return render(
        request,
        "workshop/crm/preferences.html",
        {"actif": "segments", "pref": crm.preferences_agregees(toutes), "effectif": len(toutes)},
    )
