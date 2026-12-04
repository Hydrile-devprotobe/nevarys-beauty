"""WORKSHOP : demandes de réservation (LOT 02, phase E). Rôles Direction et Logistique.

- File de traitement triée par échéance de détention (la plus urgente d'abord), fiche avec coordonnées,
  lignes, chronologie et notes internes ; actions : rappel (joint / injoignable + note), confirmation,
  annulation motivée, nouveau lien de suivi (affiché une seule fois, jamais stocké en clair).
- Conversion d'une demande confirmée en commande (DEC-274 approuvé) : zone desservie, frais montrés, accord
  explicite du client tracé ; échéance de réexamen du stock affecté, prolongations motivées et plafonnées.
- Alertes locales (activité inhabituelle, saturation, réexamen, expiration) avec acquittement tracé.
- Saisie assistée (appel entrant) : même service, même contrôle de stock, canal « assistée ».
- Réglages (Direction) : paramètres historisés avant/après, plages horaires, liens produits.
Toutes les pages répondent `Cache-Control: no-store` (coordonnées clients, liens de suivi).
"""

import secrets

from django import forms
from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from catalog.models import Variante, ZoneLivraison
from reservations import securite
from reservations import services as rs
from reservations.models import (
    ETATS_ACTIFS,
    JOURS_SEMAINE,
    AffectationCommande,
    CanalEntree,
    DemandeReservation,
    Etat,
    HistoriqueParametres,
    LimiteProduit,
    Origine,
    ParametresReservation,
    PlageHoraire,
)
from reservations.vues_client import STATUTS_REFUS

from .catalogue import permission
from .formulaires import SaisieMixin

TRAITER = rs.PERM_TRAITER
REGLER = rs.PERM_REGLER
CONVERTIR = rs.PERM_CONVERTIR
PAR_PAGE = 30
FILTRES = {
    "actives": (_l("À traiter"), ETATS_ACTIFS),
    Etat.RECUE: (_l("Rappel à faire"), (Etat.RECUE,)),
    Etat.RAPPELEE: (_l("Rappel tenté"), (Etat.RAPPELEE,)),
    Etat.CONFIRMEE: (_l("Confirmées"), (Etat.CONFIRMEE,)),
    "terminees": (_l("Terminées"), (Etat.ANNULEE, Etat.EXPIREE, Etat.CONVERTIE)),
}


def _qs():
    return DemandeReservation.objects


def _sans_cache(reponse):
    reponse["Cache-Control"] = "no-store"
    return reponse


def _lien_suivi(jeton):
    return settings.NEVARYS_BEAUTY_URL + reverse("resa_suivi", args=[jeton], urlconf="nevarys.urls_beauty")


def _lien_reserver(sku):
    return settings.NEVARYS_BEAUTY_URL + reverse("resa_reserver", args=[sku], urlconf="nevarys.urls_beauty") + "?o=lien"


# --- File ----------------------------------------------------------------------------------------------


@never_cache
@require_http_methods(["GET"])
@permission(TRAITER)
def liste(request):
    filtre = request.GET.get("etat", "actives")
    if filtre not in FILTRES:
        filtre = "actives"
    etats = FILTRES[filtre][1]
    demandes = DemandeReservation.objects.filter(etat__in=etats).prefetch_related("lignes")
    demandes = demandes.order_by("detention_jusqu_a") if filtre != "terminees" else demandes.order_by("-terminee_le")
    try:
        numero = min(max(1, int(request.GET.get("page", 1))), 10_000)
    except ValueError:
        numero = 1
    debut = (numero - 1) * PAR_PAGE
    page = list(demandes[debut : debut + PAR_PAGE + 1])
    maintenant = timezone.now()
    parametres = ParametresReservation.courant()
    return _sans_cache(
        render(
            request,
            "workshop/reservations/liste.html",
            {
                "actif": "reservations",
                "demandes": page[:PAR_PAGE],
                "filtre": filtre,
                "filtres": [(cle, libelle) for cle, (libelle, _e) in FILTRES.items()],
                "compteurs": {c: _qs().filter(etat__in=e).count() for c, (_x, e) in FILTRES.items()},
                "maintenant": maintenant,
                "parametres": parametres,
                "configuration_complete": securite.configuration_complete(),
                "precedente": numero - 1 if numero > 1 else None,
                "suivante": numero + 1 if len(page) > PAR_PAGE else None,
                "peut_regler": request.user.has_perm(REGLER),
                "nb_alertes": rs.alertes_ouvertes().count(),
            },
        )
    )


# --- Fiche et actions ------------------------------------------------------------------------------------


TYPES_EVENEMENT = {
    "creee": _l("Demande créée"),
    "rappel": _l("Appel"),
    "confirmee": _l("Confirmation"),
    "annulee": _l("Annulation"),
    "expiree": _l("Expiration"),
    "convertie": _l("Conversion en commande"),
    "jeton_renouvele": _l("Nouveau lien de suivi"),
    "derogation": _l("Dérogation"),
    "prolongation": _l("Prolongation du réexamen"),
}


def _fiche(request, demande, **extra):
    etats = dict(Etat.choices)
    evenements = [
        {
            "e": e,
            "type": TYPES_EVENEMENT.get(e.type, e.type),
            "de": etats.get(e.de_etat, e.de_etat),
            "vers": etats.get(e.vers_etat, e.vers_etat),
        }
        for e in demande.evenements.select_related("acteur").order_by("cree_le")
    ]
    return _sans_cache(
        render(
            request,
            "workshop/reservations/detail.html",
            {
                "actif": "reservations",
                "demande": demande,
                "lignes": demande.lignes.all(),
                "evenements": evenements,
                "rappel_possible": demande.etat in (Etat.RECUE, Etat.RAPPELEE),
                "maintenant": timezone.now(),
                "remises": demande.remises.all(),
                "peut_convertir": request.user.has_perm(CONVERTIR) and rs.convertible(demande),
                "peut_convertir_droit": request.user.has_perm(CONVERTIR),
                "zones": list(ZoneLivraison.objects.livrables(demande.marche)) if rs.convertible(demande) else [],
                "affectation": AffectationCommande.objects.select_related("commande").filter(demande=demande).first(),
                "prolongations_max": ParametresReservation.courant().prolongations_max,
                **extra,
            },
        )
    )


@never_cache
@require_http_methods(["GET"])
@permission(TRAITER)
def detail(request, pk):
    demande = get_object_or_404(DemandeReservation, pk=pk)
    if demande.etat in ETATS_ACTIFS and demande.detention_jusqu_a <= timezone.now() and rs.expirer_une(demande.pk):
        demande.refresh_from_db()  # filet : la passe de tâches n'est pas encore passée
    return _fiche(request, demande)


@never_cache
@require_POST
@permission(TRAITER)
def action(request, pk):
    demande = get_object_or_404(DemandeReservation, pk=pk)
    quoi = request.POST.get("action", "")
    try:
        if quoi == "rappel":
            joint = request.POST.get("joint") == "1"
            rs.noter_rappel(demande.pk, acteur=request.user, joint=joint, note=request.POST.get("note", ""))
            messages.success(request, _("Rappel noté."))
        elif quoi == "confirmer":
            rs.confirmer(demande.pk, acteur=request.user, verification_attestee=request.POST.get("verifiee") == "1")
            messages.success(request, _("Demande confirmée : le stock reste retenu jusqu'au plafond absolu."))
        elif quoi == "annuler":
            _d, fait = rs.annuler(demande.pk, motif=request.POST.get("motif", ""), acteur=request.user)
            messages.success(request, _("Demande annulée, stock remis en vente.") if fait else _("Déjà annulée."))
        elif quoi == "lien":
            jeton = rs.renouveler_jeton(demande.pk, acteur=request.user)
            demande.refresh_from_db()
            # Rendu direct (pas de redirection) : le lien n'est ni stocké en session ni dans un message.
            return _fiche(request, demande, lien_suivi=_lien_suivi(jeton))
        elif quoi == "convertir":
            zone = request.POST.get("zone", "")
            commande, creee = rs.convertir_en_commande(
                demande.pk,
                acteur=request.user,
                zone_id=int(zone) if zone.isdigit() else None,
                accord_client=request.POST.get("accord_client") == "1",
                repere=request.POST.get("repere", ""),
            )
            messages.success(
                request,
                (
                    _("Commande %(r)s créée : stock affecté, aucun paiement lancé.")
                    if creee
                    else _("Déjà convertie en %(r)s.")
                )
                % {"r": commande.reference},
            )
            reponse = redirect("workshop:commande", reference=commande.reference)
            reponse.status_code = 303
            return reponse
        elif quoi == "prolonger":
            vues = request.POST.get("prolongations_vues", "")
            rs.prolonger_affectation(
                demande.pk,
                acteur=request.user,
                motif=request.POST.get("motif", ""),
                prolongations_vues=int(vues) if vues.isdigit() else None,
            )
            messages.success(request, _("Échéance de réexamen prolongée."))
        else:
            messages.error(request, _("Action inconnue."))
    except rs.DemandeRefusee as refus:
        messages.error(request, refus.message)
    except rs.IncoherenceStock:
        rs.journal.exception("incohérence de stock sur la demande %s", demande.pk)
        messages.error(request, _("Incohérence de stock détectée : action refusée, signalez-la à la Direction."))
    reponse = redirect("workshop:reservation", pk=demande.pk)
    reponse.status_code = 303
    return reponse


# --- Saisie assistée ---------------------------------------------------------------------------------------


class FormulaireAssiste(SaisieMixin, forms.Form):
    sku = forms.CharField(label=_l("SKU"), max_length=40)
    quantite = forms.IntegerField(label=_l("Quantité"), min_value=1, initial=1)
    prenom = forms.CharField(label=_l("Prénom"), max_length=60)
    nom = forms.CharField(label=_l("Nom"), max_length=60)
    telephone = forms.CharField(label=_l("Téléphone"), max_length=20)
    ville = forms.CharField(label=_l("Ville"), max_length=80)
    quartier = forms.CharField(label=_l("Quartier"), max_length=80)
    email = forms.CharField(label=_l("E-mail (facultatif)"), max_length=120, required=False)
    origine = forms.ChoiceField(
        label=_l("Origine"),
        choices=[
            (Origine.APPEL, Origine.APPEL.label),
            (Origine.WHATSAPP, Origine.WHATSAPP.label),
            (Origine.AUTRE, Origine.AUTRE.label),
        ],
    )
    cle = forms.CharField(widget=forms.HiddenInput, max_length=64)
    derogation = forms.CharField(
        label=_l("Dérogation (Direction) : motif"),
        max_length=200,
        required=False,
        help_text=_l("Lève le plafond par numéro et les limites de quantité. Jamais le contrôle du stock disponible."),
    )

    def __init__(self, *args, autoriser_derogation=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not autoriser_derogation:
            del self.fields["derogation"]


@never_cache
@require_http_methods(["GET", "POST"])
@permission(TRAITER)
def nouvelle(request):
    statut = 200
    autoriser = request.user.has_perm(REGLER)
    if request.method == "POST":
        form = FormulaireAssiste(request.POST, autoriser_derogation=autoriser)
        if form.is_valid():
            d = form.cleaned_data
            try:
                resultat = rs.creer_demande(
                    rs.DonneesDemande(
                        sku=d["sku"].strip().upper(),
                        quantite=d["quantite"],
                        prenom=d["prenom"],
                        nom=d["nom"],
                        telephone=d["telephone"],
                        ville=d["ville"],
                        quartier=d["quartier"],
                        email=d["email"],
                        origine=d["origine"],
                    ),
                    canal=CanalEntree.ASSISTEE,
                    cle_idempotence=d["cle"],
                    acteur=request.user,
                    derogation_motif=d.get("derogation", ""),
                )
            except rs.DemandeRefusee as refus:
                for champ, message in (refus.champs or {}).items():
                    form.add_error(champ if champ in form.fields else None, message)
                if not refus.champs:
                    form.add_error(None, refus.message)
                statut = STATUTS_REFUS.get(refus.code, 400)
            else:
                messages.success(
                    request,
                    _("Demande %(r)s créée. Générez un lien de suivi si le client souhaite suivre en ligne.")
                    % {"r": resultat.demande.reference},
                )
                reponse = redirect("workshop:reservation", pk=resultat.demande.pk)
                reponse.status_code = 303
                return reponse
        else:
            statut = 400
    else:
        form = FormulaireAssiste(
            initial={"cle": secrets.token_urlsafe(24), "quantite": 1, "origine": Origine.APPEL},
            autoriser_derogation=autoriser,
        )
    return _sans_cache(
        render(
            request,
            "workshop/reservations/nouvelle.html",
            {"actif": "reservations", "form": form, "parametres": ParametresReservation.courant()},
            status=statut,
        )
    )


# --- Réglages ------------------------------------------------------------------------------------------------


class FormulaireParametres(SaisieMixin, forms.ModelForm):
    class Meta:
        model = ParametresReservation
        fields = list(rs.CHAMPS_PARAMETRES)


class FormulairePlage(SaisieMixin, forms.ModelForm):
    jour = forms.TypedChoiceField(label=_l("Jour"), coerce=int, choices=list(enumerate(JOURS_SEMAINE)))

    class Meta:
        model = PlageHoraire
        fields = ["jour", "ouverture", "fermeture"]
        widgets = {
            "ouverture": forms.TimeInput(attrs={"type": "time"}),
            "fermeture": forms.TimeInput(attrs={"type": "time"}),
        }


def _plages():
    plages = PlageHoraire.objects.order_by("jour", "ouverture")
    return [f"{p.jour}:{p.ouverture:%H:%M}-{p.fermeture:%H:%M}" for p in plages]


def _limites():
    return [
        f"{sku}<={n}"
        for sku, n in LimiteProduit.objects.order_by("variante__sku").values_list("variante__sku", "quantite_max")
    ]


def _historiser_plages(avant, acteur):
    HistoriqueParametres.objects.create(avant={"plages": avant}, apres={"plages": _plages()}, auteur=acteur)


@never_cache
@require_http_methods(["GET", "POST"])
@permission(REGLER)
def reglages(request):
    parametres = ParametresReservation.courant()
    form, plage = FormulaireParametres(instance=parametres), FormulairePlage()
    statut = 200
    if request.method == "POST":
        quoi = request.POST.get("action", "")
        if quoi == "parametres":
            form = FormulaireParametres(request.POST, instance=ParametresReservation.courant())
            if form.is_valid():
                _p, change = rs.modifier_parametres(
                    {c: form.cleaned_data[c] for c in rs.CHAMPS_PARAMETRES}, acteur=request.user
                )
                messages.success(request, _("Paramètres enregistrés.") if change else _("Aucun changement."))
                return redirect("workshop:reservations_reglages")
            statut = 400
        elif quoi == "plage":
            plage = FormulairePlage(request.POST)
            if plage.is_valid():
                with transaction.atomic():
                    avant = _plages()
                    plage.save()
                    _historiser_plages(avant, request.user)
                messages.success(request, _("Plage horaire ajoutée."))
                return redirect("workshop:reservations_reglages")
            statut = 400
        elif quoi == "limite_produit":
            variante = Variante.objects.filter(sku=request.POST.get("sku", "").strip().upper()).first()
            valeur = request.POST.get("quantite_max", "")
            if variante is None or not valeur.isdigit() or not 1 <= int(valeur) <= 99:
                messages.error(request, _("SKU inconnu ou quantité invalide (1 à 99)."))
            else:
                with transaction.atomic():
                    avant = _limites()
                    LimiteProduit.objects.update_or_create(variante=variante, defaults={"quantite_max": int(valeur)})
                    HistoriqueParametres.objects.create(
                        avant={"limites": avant}, apres={"limites": _limites()}, auteur=request.user
                    )
                messages.success(request, _("Limite enregistrée."))
            return redirect("workshop:reservations_reglages")
        elif quoi == "supprimer_limite":
            identifiant = request.POST.get("limite", "")
            with transaction.atomic():
                avant = _limites()
                n = LimiteProduit.objects.filter(pk=int(identifiant)).delete()[0] if identifiant.isdigit() else 0
                if n:
                    HistoriqueParametres.objects.create(
                        avant={"limites": avant}, apres={"limites": _limites()}, auteur=request.user
                    )
            messages.success(request, _("Limite retirée."))
            return redirect("workshop:reservations_reglages")
        elif quoi == "supprimer_plage":
            with transaction.atomic():
                avant = _plages()
                identifiant = request.POST.get("plage", "")
                n = PlageHoraire.objects.filter(pk=int(identifiant)).delete()[0] if identifiant.isdigit() else 0
                if n:
                    _historiser_plages(avant, request.user)
            messages.success(request, _("Plage horaire retirée."))
            return redirect("workshop:reservations_reglages")
    marche = rs.marche_principal()
    publiees = Variante.objects.select_related("produit").filter(produit__statut="publie")
    produits = [
        {"variante": v, "lien": _lien_reserver(v.sku)}
        for v in publiees.order_by("produit__nom", "sku")[:200]
        if rs.reservable(v, parametres, marche)
    ]
    return _sans_cache(
        render(
            request,
            "workshop/reservations/reglages.html",
            {
                "actif": "reservations_reglages",
                "form": form,
                "form_plage": plage,
                "plages": [(p, p.libelle_jour) for p in PlageHoraire.objects.order_by("jour", "ouverture")],
                "historique": HistoriqueParametres.objects.select_related("auteur").order_by("-cree_le")[:20],
                "etat": rs.etat_retour_arriere(),
                "configuration_complete": securite.configuration_complete(),
                "produits": produits,
                "limites": LimiteProduit.objects.select_related("variante__produit").order_by("variante__sku"),
            },
            status=statut,
        )
    )


# --- Alertes locales (R-37, R-45) -------------------------------------------------------------------------------


@never_cache
@require_http_methods(["GET", "POST"])
@permission(TRAITER)
def alertes(request):
    if request.method == "POST":
        identifiant = request.POST.get("alerte", "")
        if identifiant.isdigit() and rs.acquitter_alerte(int(identifiant), acteur=request.user):
            messages.success(request, _("Alerte acquittée."))
        reponse = redirect("workshop:reservations_alertes")
        reponse.status_code = 303
        return reponse
    return _sans_cache(
        render(
            request,
            "workshop/reservations/alertes.html",
            {
                "actif": "reservations",
                "ouvertes": rs.alertes_ouvertes()[:100],
                "acquittees": rs.AlerteLocale.objects.filter(acquittee_le__isnull=False)
                .select_related("acquittee_par")
                .order_by("-acquittee_le")[:30],
                "reexamens": rs.affectations_a_reexaminer().select_related("commande", "demande")[:100],
            },
        )
    )
