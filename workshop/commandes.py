"""WORKSHOP — commandes, logistique, rapprochement, remboursements et SAV."""

import csv
from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_http_methods

from entreprise.services import profil_public
from giftcards import services as cartes
from inventory import services as stock
from inventory.models import TypeMouvement
from logistics import services as logistique
from loyalty import parrainage
from loyalty import services as fidelite
from operations.models import AuditEvent, journaliser
from operations.outbox import mettre_en_file
from orders import apres_vente as av
from orders import pdf
from orders import services as commandes
from orders.models import Canal, Commande, DemandeSAV, Operateur, StatutLogistique, StatutPaiement, StatutSAV, TypeSAV
from payments import services as paiements
from payments.fournisseurs.base import ErreurDefinitive, ErreurIncertaine, NonSupporte, fournisseur
from payments.models import ModeRemboursement, Remboursement, StatutTentative, TentativePaiement

from . import pilotage_commandes as ecran
from .catalogue import permission
from .indicateurs import Periode, voit_montants
from .pilotage import adresse, filtre
from .views import premier_visuel, statut_commande

FILES_SAV = {
    "retours": (_("Retours"), (TypeSAV.RETOUR, TypeSAV.RETRACTATION)),
    "echanges": (_("Échanges"), (TypeSAV.ECHANGE,)),
    "remboursements": (_("Remboursements"), (TypeSAV.REMBOURSEMENT,)),
    "reclamations": (_("Réclamations"), (TypeSAV.LIVRAISON, TypeSAV.PRODUIT, TypeSAV.AUTRE)),
}
FILES = {
    "apreparer": Q(statut_logistique__in=[StatutLogistique.A_PREPARER, StatutLogistique.EN_PREPARATION]),
    "enpreparation": Q(statut_logistique=StatutLogistique.EN_PREPARATION),
    "enroute": Q(statut_logistique=StatutLogistique.EXPEDIEE),
    "livrees": Q(statut_logistique=StatutLogistique.LIVREE),
    "bloquees": Q(statut_logistique=StatutLogistique.BLOQUEE),
    "attente": Q(statut_paiement=StatutPaiement.EN_ATTENTE),
    "payees": Q(statut_paiement=StatutPaiement.PAYE, annulee_le__isnull=True),
    "averifier": Q(statut_paiement=StatutPaiement.A_VERIFIER),
    "expediees": Q(statut_logistique__in=[StatutLogistique.EXPEDIEE, StatutLogistique.LIVREE]),
    "nonpayees": Q(statut_paiement__in=[StatutPaiement.ECHOUE, StatutPaiement.EXPIRE], annulee_le__isnull=True),
    "annulees": Q(annulee_le__isnull=False),
    "toutes": Q(),
}
LIBELLES_FILES = {
    "apreparer": _("À préparer"),
    "enpreparation": _("En préparation"),
    "enroute": _("En route (suivi des livraisons)"),
    "livrees": _("Livrées"),
    "bloquees": _("Préparations bloquées"),
    "attente": _("En attente de paiement"),
    "payees": _("Payées"),
    "averifier": _("À vérifier"),
    "expediees": _("Expédiées"),
    "nonpayees": _("Non payées"),
    "annulees": _("Annulées"),
    "toutes": _("Toutes"),
}


CONSERVES = ("file", "canal", "periode", "operateur", "q")
PERIODES_LISTE = (("jour", _("Aujourd’hui"), 1), ("7j", _("7 derniers jours"), 7), ("30j", _("30 derniers jours"), 30))
COMMANDES_PAR_PAGE = 20


def _onglets(user, file):
    """Onglets de W05 : des adresses existantes, chacune affichée seulement si son droit est accordé."""
    liste_ = reverse("workshop:commandes")
    onglets = [
        {"titre": _("Commandes"), "url": f"{liste_}?file=toutes", "actif": file != "apreparer"},
        {"titre": _("Préparation"), "url": f"{liste_}?file=apreparer", "actif": file == "apreparer"},
    ]
    if user.has_perm("accounts.livrer_commandes"):
        onglets.append({"titre": _("Livraisons"), "url": reverse("workshop:livraisons")})
    onglets.append({"titre": _("SAV"), "url": reverse("workshop:sav_liste")})
    if user.has_perm("accounts.rapprocher_paiements"):
        onglets.append({"titre": _("Remboursements"), "url": reverse("workshop:finance_remboursements")})
    return onglets


def _commande_ouverte(user, c):
    """Panneau « Commande » : lecture, et les seules actions que la fiche accepterait dans l'état actuel."""
    if c is None:
        return None
    expedier = user.has_perm("accounts.traiter_expeditions")
    active = not c.annulee_le
    payee = c.statut_paiement == StatutPaiement.PAYE
    lignes = list(c.lignes.all())
    return {
        "commande": c,
        "statut": statut_commande(c),
        "lignes": [(x, premier_visuel([x])) for x in lignes[:3]],
        "nombre": len(lignes),
        "etapes": ecran.suivi(c),
        "preparer": expedier
        and active
        and c.statut_logistique == StatutLogistique.A_PREPARER
        and (payee or resa_expediable(c, "preparer")),
        "expedier": expedier and active and c.statut_logistique == StatutLogistique.EN_PREPARATION,
        "contacter": user.has_perm("accounts.voir_coordonnees_clients"),
        "rembourser": user.has_perm("accounts.rembourser") and payee,
    }


@require_GET
@permission("accounts.voir_commandes")
def liste(request):
    """W05 Order & Care Center : liste filtrée, commande ouverte, suivi, SAV et priorités (aucune écriture ici)."""
    user = request.user
    file = request.GET.get("file", "toutes")
    if file not in FILES:
        file = "toutes"
    qs = Commande.objects.filter(FILES[file]).order_by("-cree_le")
    if recherche := request.GET.get("q", "").strip()[:20]:
        qs = qs.filter(reference__icontains=recherche)
    if (canal := request.GET.get("canal")) in Canal.values:
        qs = qs.filter(canal=canal)
    if (operateur := request.GET.get("operateur")) in Operateur.values:
        qs = qs.filter(operateur=operateur)
    duree = next((n for cle, _t, n in PERIODES_LISTE if cle == request.GET.get("periode")), None)
    if duree:
        qs = qs.filter(cree_le__date__gt=timezone.localdate() - timedelta(days=duree))
    visuels = "lignes__variante__produit__images__media"
    page = Paginator(qs, COMMANDES_PAR_PAGE).get_page(request.GET.get("page"))
    commandes_ = list(page.object_list)
    choisie = request.GET.get("commande", "")[:20]
    ouverte = next((c for c in commandes_ if c.reference == choisie), None)
    if ouverte is None and choisie:
        ouverte = Commande.objects.filter(reference=choisie).first()
    ouverte = ouverte or next(iter(commandes_), None)
    if ouverte:
        ouverte = Commande.objects.prefetch_related(visuels, "evenements").get(pk=ouverte.pk)
    nombres = Commande.objects.aggregate(**{k: Count("pk", filter=q) if q else Count("pk") for k, q in FILES.items()})
    sav = ecran.sav_par_file(FILES_SAV)
    return render(
        request,
        "workshop/commandes/liste.html",
        {
            "actif": "commandes",
            "kpis": ecran.commandes_kpis(Periode("jour"), voit_montants(user), nombres, sum(x["nombre"] for x in sav)),
            "lignes": [
                {"c": c, "ouvrir": adresse(request, CONSERVES, commande=c.reference, page=page.number) + "#t-commande"}
                | statut_commande(c)
                for c in commandes_
            ],
            "page": page,
            "parametres": adresse(request, CONSERVES)[1:],
            "file": file,
            "onglets": _onglets(user, file),
            "filtres": [
                filtre(
                    request,
                    CONSERVES,
                    "file",
                    _("Statut"),
                    "i-etiquette",
                    [(k, f"{LIBELLES_FILES[k]} ({nombres[k]})") for k in FILES if k != "toutes"],
                    _("Tous"),
                ),
                filtre(request, CONSERVES, "canal", _("Canal"), "e-calque", Canal.choices, _("Tous")),
                filtre(
                    request,
                    CONSERVES,
                    "periode",
                    _("Période"),
                    "i-calendrier",
                    [(cle, titre) for cle, titre, _n in PERIODES_LISTE],
                    _("Toutes"),
                ),
                filtre(request, CONSERVES, "operateur", _("Paiement"), "w-carte", Operateur.choices, _("Tous")),
            ],
            "conserves": [(c, request.GET[c]) for c in CONSERVES if c != "q" and request.GET.get(c)],
            "recherche": recherche,
            "ouverte": _commande_ouverte(user, ouverte),
            "sav": sav,
            "priorites": ecran.priorites(nombres, sav),
            "voir_coordonnees": user.has_perm("accounts.voir_coordonnees_clients"),
        },
    )


class ExpeditionForm(forms.Form):
    transporteur = forms.CharField(
        label=_("Transporteur"), max_length=80, widget=forms.TextInput(attrs={"class": "saisie"})
    )
    numero_suivi = forms.CharField(
        label=_("Numéro de suivi"), max_length=80, required=False, widget=forms.TextInput(attrs={"class": "saisie"})
    )


class RemboursementForm(forms.Form):
    montant = forms.IntegerField(
        label=_("Montant (XAF)"), min_value=1, widget=forms.NumberInput(attrs={"class": "saisie"})
    )
    motif = forms.CharField(label=_("Motif"), max_length=200, widget=forms.TextInput(attrs={"class": "saisie"}))
    mode = forms.ChoiceField(label=_("Mode"), choices=ModeRemboursement.choices, widget=forms.RadioSelect)
    moyen = forms.CharField(
        label=_("Moyen utilisé (procédure manuelle)"),
        max_length=120,
        required=False,
        widget=forms.TextInput(attrs={"class": "saisie"}),
    )
    preuve = forms.CharField(
        label=_("Référence de la preuve"),
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={"class": "saisie"}),
        help_text=_("Reçu de transfert, référence de l'opérateur, numéro de pièce."),
    )


def resa_expediable(commande, action):
    """Commande issue d'une réservation, non payée : préparation et expédition seulement si la Direction a décidé
    le paiement à la livraison (NEVARYS_RESA_EXPEDITION_SANS_PAIEMENT, désactivé par défaut). La livraison
    (encaissement) reste toujours soumise au paiement confirmé."""
    return (
        (settings.NEVARYS_RESA_EXPEDITION_SANS_PAIEMENT or settings.NEVARYS_COD_SIMULATION)
        and commande.canal == Canal.RESA
        and commande.statut_paiement == StatutPaiement.EN_ATTENTE
        and not commande.annulee_le
        and action in ("preparer", "expedier")
    )


ACTIONS = {
    StatutLogistique.EN_PREPARATION: "preparer",
    StatutLogistique.EXPEDIEE: "expedier",
    StatutLogistique.LIVREE: "livrer",
}
PRECEDENT = {
    StatutLogistique.EN_PREPARATION: StatutLogistique.A_PREPARER,
    StatutLogistique.EXPEDIEE: StatutLogistique.EN_PREPARATION,
    StatutLogistique.LIVREE: StatutLogistique.EXPEDIEE,
}


def _etape(commande, request, statut, libelle, **champs):
    with transaction.atomic():
        c = Commande.objects.select_for_update().get(pk=commande.pk)
        # Revérifié sous verrou : une annulation ou une autre étape concurrente ne doit pas être écrasée
        # (ex. expédier une commande annulée entre l'affichage et le clic).
        if c.annulee_le or c.statut_logistique != PRECEDENT.get(statut, c.statut_logistique):
            raise ErreurDefinitive(_("La commande vient de changer d'état : rechargez la page."))
        if c.statut_paiement != StatutPaiement.PAYE and not resa_expediable(c, ACTIONS.get(statut, "")):
            raise ErreurDefinitive(_("Préparation impossible : paiement non confirmé."))
        if statut in (StatutLogistique.EXPEDIEE, StatutLogistique.LIVREE):
            from livraisons import services as livraisons

            try:
                if statut == StatutLogistique.EXPEDIEE:
                    livraisons.controler_expedition(c)  # encaissement simulé : articles vérifiés, emballage, livreur
                else:
                    livraisons.controler_livraison_historique(c)  # échec, retour ou encaissement : écran Livraisons
            except livraisons.LivraisonRefusee as refus:
                raise ErreurDefinitive(refus.message) from refus
        for nom, valeur in champs.items():
            setattr(c, nom, valeur)
        c.statut_logistique = statut
        c.save()
        if statut == StatutLogistique.EXPEDIEE and c.canal == Canal.RESA:
            # Commande issue d'une réservation : le stock affecté est consommé ici, une seule fois
            # (réservations actives → vendues ; rien à consommer si elles l'ont déjà été).
            if not commandes.consommer_reservations(c):
                # Aucun stock affecté à consommer : incohérence en amont, l'expédition est refusée (rollback).
                raise ErreurDefinitive(_("Stock affecté introuvable pour cette commande : contactez la Direction."))
        if statut == StatutLogistique.EXPEDIEE:
            from livraisons import services as livraisons

            livraisons.noter_expedition(c)  # suivi de livraison ; encaissement simulé seulement si activé (B-16)
        commandes.evenement(c, f"logistique_{statut}", libelle, request.user.get_username())
        journaliser(AuditEvent.Action.COMMANDE_LOGISTIQUE, acteur=request.user, cible=c, statut=statut)
        if statut == StatutLogistique.EXPEDIEE:
            mettre_en_file("expedition", f"expedition:{c.pk}", c.email, commande=str(c.pk))
        if statut == StatutLogistique.LIVREE:
            livraisons.clore_livraison_historique(c)
            mettre_en_file("livraison", f"livraison:{c.pk}", c.email, commande=str(c.pk))
            fidelite.crediter_livraison(c)  # points PRIVILÈGE : créditées à la livraison, jamais avant
            parrainage.convertir(c)  # récompense de parrainage : première commande livrée du filleul
    return c


@require_http_methods(["GET", "POST"])
@permission("accounts.voir_commandes")
def detail(request, reference):
    commande = get_object_or_404(Commande, reference=reference)
    user = request.user
    expedition_form = ExpeditionForm(prefix="exp")
    remboursement_form = RemboursementForm(prefix="rem", initial={"mode": ModeRemboursement.MANUEL})
    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action in ("preparer", "expedier", "livrer"):
                if not user.has_perm("accounts.traiter_expeditions"):
                    raise PermissionDenied
                if commande.statut_paiement != StatutPaiement.PAYE and not resa_expediable(commande, action):
                    raise ErreurDefinitive(_("Préparation impossible : paiement non confirmé."))
                if action == "preparer" and commande.statut_logistique == StatutLogistique.A_PREPARER:
                    _etape(commande, request, StatutLogistique.EN_PREPARATION, _("En préparation"))
                elif action == "expedier" and commande.statut_logistique == StatutLogistique.EN_PREPARATION:
                    expedition_form = ExpeditionForm(request.POST, prefix="exp")
                    if not expedition_form.is_valid():
                        raise ErreurDefinitive(_("Indiquez le transporteur."))
                    try:
                        logistique.verifier_expedition(commande)  # checklist obligatoire si la Direction l'a décidé
                    except logistique.LogistiqueRefusee as refus:
                        raise ErreurDefinitive(str(refus)) from refus
                    _etape(
                        commande,
                        request,
                        StatutLogistique.EXPEDIEE,
                        _("Expédiée"),
                        expediee_le=timezone.now(),
                        **expedition_form.cleaned_data,
                    )
                elif action == "livrer" and commande.statut_logistique == StatutLogistique.EXPEDIEE:
                    _etape(commande, request, StatutLogistique.LIVREE, _("Livrée"), livree_le=timezone.now())
                else:
                    raise ErreurDefinitive(_("Étape non disponible dans l’état actuel."))
            elif action == "annuler":
                if not user.has_perm("accounts.traiter_expeditions"):
                    raise PermissionDenied
                try:
                    av.annuler(commande, par="equipe", motif=request.POST.get("motif", ""), acteur=user)
                except av.ApresVenteRefuse as refus:
                    raise ErreurDefinitive(str(refus)) from refus
            elif action in ("verifier", "reaffecter", "cloturer", "resoudre"):
                if not user.has_perm("accounts.rapprocher_paiements"):
                    raise PermissionDenied
                if commande.canal == Canal.RESA and action != "resoudre":
                    raise ErreurDefinitive(_("Commande issue d'une réservation : aucun paiement en ligne à traiter."))
                if action == "verifier":
                    t = commande.tentatives.order_by("-cree_le").first()
                    paiements.verifier(t)
                elif action == "reaffecter":
                    commandes.reaffecter_stock(commande, user)
                    journaliser(AuditEvent.Action.ANOMALIE_RESOLUE, acteur=user, cible=commande, etape="reaffecter")
                elif action == "cloturer":
                    paiements.cloturer_non_paye(commande, user, request.POST.get("motif", ""))
                elif action == "resoudre":
                    motif = request.POST.get("motif", "").strip()
                    if not motif:
                        raise ErreurDefinitive(_("Le motif est obligatoire."))
                    Commande.objects.filter(pk=commande.pk).update(anomalie="")
                    commandes.evenement(
                        commande,
                        "anomalie_resolue",
                        _("Anomalie close : %(m)s") % {"m": motif[:150]},
                        user.get_username(),
                    )
                    journaliser(AuditEvent.Action.ANOMALIE_RESOLUE, acteur=user, cible=commande, motif=motif[:200])
            elif action == "restituer_carte":
                if not user.has_perm("accounts.rembourser"):
                    raise PermissionDenied
                try:
                    cartes.rembourser_sur_carte(
                        commande, int(request.POST.get("montant_carte", "0")), user, request.POST.get("motif_carte", "")
                    )
                except (cartes.CarteRefusee, ValueError) as exc:
                    raise ErreurDefinitive(
                        str(exc) if isinstance(exc, cartes.CarteRefusee) else _("Montant invalide.")
                    ) from exc
            elif action in ("rembourser", "verifier_remboursement"):
                if not user.has_perm("accounts.rembourser"):
                    raise PermissionDenied
                if action == "rembourser":
                    remboursement_form = RemboursementForm(request.POST, prefix="rem")
                    if not remboursement_form.is_valid():
                        raise ErreurDefinitive(_("Complétez le montant et le motif."))
                    d = remboursement_form.cleaned_data
                    paiements.rembourser(
                        commande, user, d["montant"], d["motif"], mode=d["mode"], moyen=d["moyen"], preuve=d["preuve"]
                    )
                else:
                    remboursement = get_object_or_404(
                        Remboursement, pk=request.POST.get("remboursement"), commande=commande
                    )
                    paiements.verifier_remboursement(remboursement, user, request.POST.get("preuve", ""))
            else:
                raise ErreurDefinitive(_("Action inconnue."))
        except (ErreurDefinitive, NonSupporte, commandes.CommandeRefusee) as exc:
            messages.error(request, getattr(exc, "message", None) or str(exc))
        except ErreurIncertaine:
            messages.error(request, _("Prestataire injoignable : réessayez, aucune action n’a été appliquée."))
        else:
            messages.success(request, _("Action enregistrée."))
            return redirect("workshop:commande", reference=commande.reference)
        commande.refresh_from_db()
    t_payee = paiements.tentative_payee(commande)
    return render(
        request,
        "workshop/commandes/detail.html",
        {
            "actif": "commandes",
            "commande": commande,
            "lignes": commande.lignes.all(),
            "tentatives": commande.tentatives.prefetch_related("evenements"),
            "reservations": commande.reservations.select_related("variante"),
            "evenements": commande.evenements.all(),
            "remboursements": commande.remboursements.all(),
            "demandes": commande.demandes_sav.all(),
            "voir_coordonnees": user.has_perm("accounts.voir_coordonnees_clients"),
            "peut_expedier": user.has_perm("accounts.traiter_expeditions"),
            "resa_preparable": resa_expediable(commande, "preparer"),
            "peut_annuler": user.has_perm("accounts.traiter_expeditions")
            and av.peut_annuler(commande, par="equipe")[0],
            "remboursement_du": av.remboursement_du(commande),
            "peut_rapprocher": user.has_perm("accounts.rapprocher_paiements"),
            "peut_rembourser": user.has_perm("accounts.rembourser") and t_payee is not None,
            "carte_restituable": cartes.restituable(commande),
            "remboursable": (t_payee.montant - paiements.montant_rembourse(commande)) if t_payee else 0,
            "remboursement_api": bool(t_payee) and fournisseur(t_payee.fournisseur).remboursement_api,
            "expedition_form": expedition_form,
            "remboursement_form": remboursement_form,
        },
    )


# --- Rapprochement ------------------------------------------------------------------


PAR_PAGE = 50
AFFICHAGE_RAPPROCHEMENT = 300


def _parametres_sans_page(request):
    """Filtres courants conservés dans les liens de pagination."""
    parametres = request.GET.copy()
    parametres.pop("page", None)
    return parametres.urlencode()


def _tentatives_reussies(request):
    qs = (
        TentativePaiement.objects.filter(statut__in=[StatutTentative.REUSSIE, StatutTentative.INCOHERENTE])
        .select_related("commande")
        .prefetch_related("lignes_versement__versement", "remboursements")
        .order_by("-cree_le")
    )
    if debut := request.GET.get("debut"):
        qs = qs.filter(cree_le__date__gte=debut)
    if fin := request.GET.get("fin"):
        qs = qs.filter(cree_le__date__lte=fin)
    return qs


@require_http_methods(["GET", "POST"])
@permission("accounts.rapprocher_paiements")
def rapprochement(request):
    if request.method == "POST":
        fichier = request.FILES.get("fichier")
        try:
            if fichier is None or fichier.size > 2 * 1024 * 1024:
                raise ErreurDefinitive(_("Joignez le relevé CSV du versement (2 Mo maximum)."))
            versement, orphelines = paiements.importer_versement(
                fichier.read().decode("utf-8-sig"), request.POST.get("fournisseur", "notchpay"), request.user
            )
        except (ErreurDefinitive, UnicodeDecodeError, ValidationError) as exc:
            messages.error(request, str(getattr(exc, "message", exc)))
        else:
            messages.success(request, _("Versement %(r)s importé.") % {"r": versement.reference})
            if orphelines:
                messages.warning(request, _("Références non rapprochées : %(r)s") % {"r": ", ".join(orphelines)})
        return redirect("workshop:rapprochement")
    # Export et totaux : toute la période filtrée. Affichage : les plus récentes, avec avis si tronqué.
    lignes = paiements.lignes_rapprochement(_tentatives_reussies(request))
    if request.GET.get("export") == "csv":
        reponse = HttpResponse(content_type="text/csv; charset=utf-8")
        reponse["Content-Disposition"] = 'attachment; filename="rapprochement-nevarys.csv"'
        ecrivain = csv.writer(reponse)
        ecrivain.writerow(
            [
                "commande",
                "reference_marchande",
                "reference_prestataire",
                "date",
                "operateur",
                "encaisse_xaf",
                "commission_xaf",
                "verse_xaf",
                "rembourse_xaf",
                "ecart_xaf",
                "versements",
                "statut",
            ]
        )
        for lg in lignes:
            t = lg["tentative"]
            ecrivain.writerow(
                [
                    lg["commande"].reference,
                    t.reference_marchande,
                    t.reference_fournisseur,
                    timezone.localtime(t.cree_le).strftime("%Y-%m-%d %H:%M"),
                    t.operateur,
                    lg["encaisse"],
                    lg["commission"],
                    lg["verse"],
                    lg["rembourse"],
                    "" if lg["ecart"] is None else lg["ecart"],
                    " ".join(lg["versements"]),
                    lg["statut"],
                ]
            )
        return reponse
    totaux = {k: sum(lg[k] or 0 for lg in lignes) for k in ("encaisse", "commission", "verse", "rembourse")}
    total_lignes = len(lignes)
    return render(
        request,
        "workshop/commandes/rapprochement.html",
        {
            "actif": "rapprochement",
            "lignes": lignes[:AFFICHAGE_RAPPROCHEMENT],
            "total_lignes": total_lignes,
            "tronque": total_lignes > AFFICHAGE_RAPPROCHEMENT,
            "totaux": totaux,
            "debut": request.GET.get("debut", ""),
            "fin": request.GET.get("fin", ""),
        },
    )


# --- SAV et retours --------------------------------------------------------------------


@require_GET
@permission("accounts.voir_commandes")
def sav_liste(request):
    statut = request.GET.get("statut", "")
    file = request.GET.get("file", "")
    qs = DemandeSAV.objects.select_related("commande")
    if file in FILES_SAV:
        qs = qs.filter(type__in=FILES_SAV[file][1])
    else:
        file = ""
    if statut in StatutSAV.values:
        qs = qs.filter(statut=statut)
    page = Paginator(qs, PAR_PAGE).get_page(request.GET.get("page"))
    return render(
        request,
        "workshop/commandes/sav_liste.html",
        {
            "actif": "sav",
            "demandes": page.object_list,
            "page": page,
            "parametres": _parametres_sans_page(request),
            "statut": statut,
            "statuts": StatutSAV.choices,
            "file": file,
            "files": [
                (cle, libelle, DemandeSAV.objects.filter(type__in=types).count())
                for cle, (libelle, types) in FILES_SAV.items()
            ],
        },
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.voir_commandes")
def sav_detail(request, numero):
    demande = get_object_or_404(DemandeSAV.objects.select_related("commande"), numero=numero)
    if request.method == "POST":
        if not request.user.has_perm("accounts.traiter_expeditions"):
            raise PermissionDenied
        action = request.POST.get("action")
        try:
            if action == "statut" and request.POST.get("statut") in StatutSAV.values:
                demande.statut = request.POST["statut"]
                demande.resolution = request.POST.get("resolution", demande.resolution)[:2000]
                demande.save()
            elif action == "inspecter":
                _inspecter(demande, request)
            else:
                raise ErreurDefinitive(_("Action inconnue."))
        except (ErreurDefinitive, ValidationError) as exc:
            messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
        else:
            commandes.evenement(
                demande.commande,
                "sav",
                _("SAV %(n)s : %(s)s") % {"n": demande.numero, "s": demande.get_statut_display()},
                request.user.get_username(),
            )
            journaliser(
                AuditEvent.Action.SAV_MODIFIE, acteur=request.user, cible=demande, statut=demande.statut, etape=action
            )
            messages.success(request, _("Demande mise à jour."))
            return redirect("workshop:sav", numero=demande.numero)
    return render(
        request,
        "workshop/commandes/sav_detail.html",
        {
            "actif": "sav",
            "demande": demande,
            "commande": demande.commande,
            "lignes": demande.commande.lignes.all(),
            "statuts": StatutSAV.choices,
            "peut_traiter": request.user.has_perm("accounts.traiter_expeditions"),
            "voir_coordonnees": request.user.has_perm("accounts.voir_coordonnees_clients"),
        },
    )


def av_besoins(ligne, quantite):
    """Unités à remettre en stock par variante pour `quantite` unités retournées de cette ligne."""
    return commandes.besoins_de(ligne.variante, quantite, ligne.selection)


def _inspecter(demande, request):
    """Un retour ne revient en stock vendable qu'après inspection explicite."""
    if demande.statut != StatutSAV.RETOUR_RECU:
        raise ErreurDefinitive(_("Réceptionnez d’abord le retour (statut « Retour reçu »)."))
    resultats = []
    for ligne in demande.commande.lignes.all():
        decision = request.POST.get(f"decision-{ligne.sku}")
        quantite = int(request.POST.get(f"quantite-{ligne.sku}") or 0)
        if decision not in ("remettre", "rebut") or quantite <= 0:
            continue
        if quantite > ligne.quantite:
            raise ErreurDefinitive(_("Quantité supérieure à la quantité commandée."))
        if decision == "remettre":
            # Un coffret ou une Box remet en stock chacun de ses composants ; un article simple, lui-même.
            for variante_id, unites in sorted(av_besoins(ligne, quantite).items()):
                stock.ajuster(
                    variante_id,
                    unites,
                    TypeMouvement.RETOUR_INSPECTE,
                    f"{demande.numero} — retour inspecté (commande {demande.commande.reference})",
                    auteur=request.user,
                )
        resultats.append(
            {
                "sku": ligne.sku,
                "quantite": quantite,
                "decision": decision,
                "le": timezone.now().isoformat(),
                "par": request.user.get_username(),
            }
        )
    if not resultats:
        raise ErreurDefinitive(_("Indiquez au moins un article inspecté."))
    demande.inspection = [*demande.inspection, *resultats]
    demande.statut = StatutSAV.CLOTUREE
    demande.save()


@require_GET
@permission("accounts.voir_commandes")
def justificatif(request, reference):
    from django.http import Http404, HttpResponse

    commande = get_object_or_404(Commande, reference=reference)
    if commande.statut_paiement != StatutPaiement.PAYE:
        raise Http404
    reponse = HttpResponse(pdf.justificatif(commande, profil_public()), content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="justificatif-{commande.reference}.pdf"'
    reponse["Cache-Control"] = "private, no-store"
    return reponse
