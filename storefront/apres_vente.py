"""BEAUTY — après-vente depuis le suivi : annulation, retour guidé, échange, remboursement, justificatif."""

from django import forms
from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from entreprise.services import profil_public
from orders import apres_vente as av
from orders import pdf
from orders.models import StatutPaiement, TypeSAV
from orders.services import commande_par_jeton

from .views import _contexte


def _commande(jeton):
    commande = commande_par_jeton(jeton)
    if commande is None:
        raise Http404
    return commande


def _rendu(request, gabarit, commande, jeton, **extra):
    return render(
        request,
        gabarit,
        {**_contexte(request), "commande": commande, "jeton": jeton, "noindex": True, "actif": "suivi", **extra},
    )


@never_cache
@require_http_methods(["GET", "POST"])
def annuler(request, jeton):
    commande = _commande(jeton)
    autorise, raison = av.peut_annuler(commande)
    if request.method == "POST":
        try:
            av.annuler(commande, par="client", motif=request.POST.get("motif", ""))
        except av.ApresVenteRefuse as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, _("Votre commande est annulée. Un e-mail de confirmation vous est envoyé."))
        return redirect("suivi", jeton=jeton)
    if not autorise:
        messages.info(request, str(raison))
        return redirect("suivi", jeton=jeton)
    return _rendu(
        request, "storefront/achat/annuler.html", commande, jeton, payee=commande.statut_paiement == StatutPaiement.PAYE
    )


class ChoixForm(forms.Form):
    message = forms.CharField(
        label=_l("Commentaire"),
        max_length=1000,
        required=False,
        widget=forms.Textarea(attrs={"class": "saisie", "rows": 3}),
    )


@never_cache
@require_http_methods(["GET", "POST"])
def retour(request, jeton, type_demande):
    if type_demande not in av.TYPES_RETOUR:
        raise Http404
    commande = _commande(jeton)
    autorise, raison = av.retour_possible(commande)
    if not autorise:
        messages.info(request, str(raison))
        return redirect("suivi", jeton=jeton)
    lignes = [
        {
            "ligne": ligne,
            "reste": reste,
            "remplacements": av.variantes_de_remplacement(ligne) if type_demande == TypeSAV.ECHANGE else [],
        }
        for ligne, reste in av.lignes_retournables(commande)
    ]
    form = ChoixForm(request.POST or None)
    erreur = ""
    valeurs = {}
    if request.method == "POST":
        choix = {}
        for item in lignes:
            sku = item["ligne"].sku
            valeurs[sku] = {
                "quantite": request.POST.get(f"quantite-{sku}", "0"),
                "motif": request.POST.get(f"motif-{sku}", ""),
                "souhait": request.POST.get(f"souhait-{sku}", ""),
            }
            try:
                quantite = int(valeurs[sku]["quantite"] or 0)
            except ValueError:
                quantite = 0
            choix[sku] = {**valeurs[sku], "quantite": quantite}
        if form.is_valid():
            try:
                demande = av.deposer_retour(commande, type_demande, choix, form.cleaned_data["message"])
            except av.ApresVenteRefuse as exc:
                erreur = str(exc)
            else:
                messages.success(
                    request,
                    _("Demande %(n)s enregistrée. Un accusé de réception vous est envoyé par e-mail.")
                    % {"n": demande.numero},
                )
                return redirect("suivi", jeton=jeton)
    return _rendu(
        request,
        "storefront/achat/retour_guide.html",
        commande,
        jeton,
        lignes=lignes,
        motifs=av.MOTIFS_RETOUR,
        form=form,
        erreur=erreur,
        valeurs=valeurs,
        echange=type_demande == TypeSAV.ECHANGE,
        jours=settings.NEVARYS_RETOUR_JOURS,
    )


@never_cache
@require_http_methods(["GET", "POST"])
def remboursement(request, jeton):
    commande = _commande(jeton)
    form = ChoixForm(request.POST or None)
    erreur = ""
    if request.method == "POST" and form.is_valid():
        try:
            demande = av.deposer_remboursement(commande, form.cleaned_data["message"])
        except av.ApresVenteRefuse as exc:
            erreur = str(exc)
        else:
            messages.success(
                request,
                _("Demande %(n)s enregistrée. Notre équipe vous répond sous 48 heures ouvrées.")
                % {"n": demande.numero},
            )
            return redirect("suivi", jeton=jeton)
    elif commande.statut_paiement != StatutPaiement.PAYE:
        messages.info(request, _("Aucun paiement confirmé : il n'y a rien à rembourser."))
        return redirect("suivi", jeton=jeton)
    return _rendu(request, "storefront/achat/remboursement.html", commande, jeton, form=form, erreur=erreur)


@never_cache
def justificatif(request, jeton):
    commande = _commande(jeton)
    if commande.statut_paiement != StatutPaiement.PAYE:
        raise Http404
    reponse = HttpResponse(pdf.justificatif(commande, profil_public()), content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="justificatif-{commande.reference}.pdf"'
    reponse["Cache-Control"] = "private, no-store"
    return reponse


@never_cache
@require_http_methods(["GET"])
def recu_paiement(request, jeton):
    """Reçu de paiement (B065) : preuve de l'encaissement Mobile Money, imprimable. Ce n'est pas une facture fiscale."""
    commande = _commande(jeton)
    if commande.statut_paiement != StatutPaiement.PAYE:
        raise Http404
    tentative = commande.tentatives.filter(statut="reussie").order_by("-verifie_le", "-pk").first()
    reponse = _rendu(
        request,
        "storefront/achat/recu.html",
        commande,
        jeton,
        tentative=tentative,
        entreprise=profil_public(),
        operateur=commande.get_operateur_display(),
    )
    reponse["Cache-Control"] = "private, no-store"
    return reponse
