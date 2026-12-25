"""BEAUTY — cartes cadeaux : catalogue (B098), personnalisation et achat (B099), mes cartes (B100)."""

import secrets
from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from core import verrous
from core.pages import contexte_page, retour_panier
from core.reseau import ip_client
from customers import limitation
from customers import services as comptes
from customers.views import _page, connexion_requise
from orders import services as commandes
from orders.models import Commande
from orders.session import memoriser_commande
from payments import services as paiements
from payments.reprise import cle_formulaire, reprendre_commande

from . import services
from .models import CarteCadeau, StatutCarte


class AchatForm(forms.Form):
    destinataire_nom = forms.CharField(label=_("Prénom du destinataire"), max_length=80, required=False)
    destinataire_email = forms.EmailField(label=_("E-mail du destinataire"), max_length=120, required=False)
    message = forms.CharField(
        label=_("Message personnel"), max_length=300, required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
    nom = forms.CharField(label=_("Votre nom"), max_length=96)
    email = forms.EmailField(label=_("Votre e-mail (reçu)"), max_length=120)
    telephone = forms.CharField(label=_("Votre téléphone Mobile Money"), max_length=20)
    operateur = forms.ChoiceField(label=_("Opérateur"), choices=[("mtn", "MTN MoMo"), ("orange", "Orange Money")])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for champ in self.fields.values():
            if not isinstance(champ.widget, forms.CheckboxInput):
                champ.widget.attrs.setdefault("class", "saisie")

    cgv = forms.BooleanField(
        label=_("J’accepte les conditions de vente et la validité de la carte."),
        error_messages={"required": _("Acceptez les conditions pour continuer.")},
    )


def _validite():
    return settings.NEVARYS_CARTE_VALIDITE_MOIS


@require_http_methods(["GET"])
def catalogue(request):
    montants = services.montants_proposes()
    return render(
        request,
        "giftcards/catalogue.html",
        {**contexte_page(request), "montants": montants, "validite": _validite(), "titre_page": _("Cartes cadeaux")},
    )


@never_cache
@require_http_methods(["GET", "POST"])
def personnaliser(request, montant):
    if montant not in services.montants_proposes():
        return redirect("cartes_cadeaux")
    client = getattr(request, "client", None)
    initial = {
        "nom": client.nom_affiche if client else "",
        "email": client.email if client else "",
        "telephone": client.telephone if client else "",
    }
    form = AchatForm(request.POST or None, initial=initial)
    cle = cle_formulaire(request, "webcc")
    if cle is None:
        return _personnaliser(request, montant, form, client, None)
    # E02-K K05 : double clic ou renvoi ; le second envoi mène à la commande déjà créée.
    try:
        with verrous.une_demande_a_la_fois("carte-web", cle):
            deja = Commande.objects.filter(cle_idempotence=cle).first()
            if deja is not None:
                return reprendre_commande(request, deja)
            return _personnaliser(request, montant, form, client, cle)
    except verrous.DemandeEnCours:
        return limitation.reponse_indisponible(request, html=True)


def _personnaliser(request, montant, form, client, cle):
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            commande, carte = services.acheter(
                montant,
                commandes.Coordonnees(d["nom"], d["telephone"], d["email"], "", "", ""),
                d["operateur"],
                client=client,
                destinataire_nom=d["destinataire_nom"],
                destinataire_email=d["destinataire_email"],
                message=d["message"],
                cle_idempotence=cle,
            )
        except services.CarteRefusee as refus:
            erreurs = refus.args[0]
            if isinstance(erreurs, dict):
                for champ, message in erreurs.items():
                    form.add_error(champ if champ in form.fields else None, message)
            else:
                form.add_error(None, str(erreurs))
        else:
            memoriser_commande(request, commande)  # le retour du paiement retrouve la commande de ce navigateur
            tentative = paiements.initier(paiements.tentative_active(commande) or commande.tentatives.first())
            if tentative.url_paiement and tentative.statut == "en_attente":
                return redirect(tentative.url_paiement)
            return redirect("suivi", jeton=commandes.jeton_de(commande))
    return render(
        request,
        "giftcards/personnaliser.html",
        {
            **contexte_page(request),
            "form": form,
            "montant": montant,
            "validite": _validite(),
            "cle_envoi": secrets.token_urlsafe(18),
            "titre_page": _("Personnaliser ma carte"),
        },
    )


@require_POST
def panier_carte(request):
    """Ajoute ou retire la carte cadeau du panier. Les essais sont limités par adresse IP."""
    if request.POST.get("action") == "retirer":
        request.session.pop("carte_cadeau", None)
        return retour_panier(request)
    saisi = (request.POST.get("code") or "").strip().upper()[:24]
    ip, fenetre = ip_client(request), timedelta(hours=1)
    if not saisi:
        request.session.pop("carte_cadeau", None)
        return retour_panier(request)
    if not comptes.consommer("carte-code", ip, settings.NEVARYS_CARTE_ESSAIS_CODE, fenetre).autorise:
        messages.error(request, _("Trop d'essais. Réessayez dans une heure."))
        return retour_panier(request)
    request.session["carte_cadeau"] = saisi  # l'évaluation du panier dit si elle est utilisable
    return retour_panier(request)


def _contexte_compte(request):
    return {"section": "cartes"}


@connexion_requise
@require_http_methods(["GET", "POST"])
def mes_cartes(request):
    erreur = ""
    if request.method == "POST":
        ip, fenetre = ip_client(request), timedelta(hours=1)
        if not comptes.consommer("carte-code", ip, settings.NEVARYS_CARTE_ESSAIS_CODE, fenetre).autorise:
            erreur = _("Trop d'essais. Réessayez dans une heure.")
        else:
            try:
                carte = services.rattacher(request.client, request.POST.get("code", ""))
                messages.success(request, _("La carte %(r)s est ajoutée à votre compte.") % {"r": carte.reference})
                return redirect("compte_cartes")
            except services.CarteRefusee as refus:
                erreur = str(refus)
    cartes = (
        CarteCadeau.objects.filter(proprietaire=request.client)
        .exclude(statut=StatutCarte.EN_ATTENTE)
        .order_by("-cree_le")
    )
    return _page(
        request,
        "giftcards/mes_cartes.html",
        {**_contexte_compte(request), "cartes": cartes, "erreur": erreur, "titre_page": _("Mes cartes cadeaux")},
        statut=422 if erreur else 200,
    )


@connexion_requise
@require_http_methods(["GET", "POST"])
def carte(request, reference):
    objet = get_object_or_404(CarteCadeau, reference=reference, proprietaire=request.client)
    if request.method == "POST" and request.POST.get("action") == "noter":
        services.confirmer_notee(objet)
        messages.success(request, _("Code effacé de nos serveurs : conservez-le précieusement."))
        return redirect("compte_carte", reference=reference)
    objet.refresh_from_db()
    return _page(
        request,
        "giftcards/carte.html",
        {
            **_contexte_compte(request),
            "carte": objet,
            "mouvements": objet.mouvements.all()[:50],
            "raison": services.utilisable(objet) if objet.statut != StatutCarte.EN_ATTENTE else "",
            "titre_page": objet.reference,
        },
    )
