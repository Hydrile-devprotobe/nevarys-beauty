"""BEAUTY — coffrets, Box, configurateur, abonnements (D05). Renouvellement manuel : le client règle chaque échéance."""

from datetime import timedelta

from django import forms
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from catalog import vitrine
from catalog.models import Nature, Produit, ZoneLivraison, marche_actif
from core.pages import contexte_page
from customers.views import connexion_requise
from orders import services as commandes
from orders.session import memoriser_commande
from payments import services as paiements

from . import services as bs
from .models import Abonnement, FormuleAbonnement


def _produit_compose(slug, nature):
    marche = marche_actif()
    produit = Produit.objects.vendus(marche).filter(slug=slug, nature=nature).first()
    if produit is None:
        raise Http404
    return produit, marche


def _lignes_composition(variante):
    liens = list(variante.composants.select_related("composant__produit"))
    return [x for x in liens if not x.optionnel], [x for x in liens if x.optionnel]


def _fiche(produit, marche):
    variante = produit.variantes.filter(actif=True, prix__marche=marche).order_by("ordre", "id").first()
    fixes, choix = _lignes_composition(variante)
    prix = variante.prix.filter(marche=marche).first()
    return {
        "produit": produit,
        "variante": variante,
        "fixes": fixes,
        "choix": choix,
        "prix": prix.montant if prix else None,
        "disponible": variante.disponible,
        "images": [i.media for i in produit.images.select_related("media")],
    }


def _liste(request, nature, gabarit, titre):
    marche = marche_actif()
    fiches = [_fiche(p, marche) for p in vitrine.produits(marche, natures=(nature,))]
    return render(request, gabarit, {**contexte_page(request), "fiches": fiches, "titre_page": titre})


# --- Coffrets (B033, B034, B039) ---


@require_http_methods(["GET"])
def coffrets(request):
    return _liste(request, Nature.COFFRET, "boxes/coffrets.html", _("Coffrets"))


@require_http_methods(["GET"])
def coffret(request, slug):
    produit, marche = _produit_compose(slug, Nature.COFFRET)
    return render(request, "boxes/coffret.html", {**contexte_page(request), **_fiche(produit, marche)})


# --- Box (B035, B036, B037, B038) ---


@require_http_methods(["GET"])
def liste_box(request):
    marche = marche_actif()
    fiches = []
    for p in vitrine.produits(marche, natures=(Nature.BOX,)):
        fiche = _fiche(p, marche)
        fiche["formules"] = list(p.formules.filter(actif=True))
        fiches.append(fiche)
    return render(request, "boxes/liste_box.html", {**contexte_page(request), "fiches": fiches, "titre_page": _("Box")})


@require_http_methods(["GET"])
def box(request, slug):
    produit, marche = _produit_compose(slug, Nature.BOX)
    fiche = _fiche(produit, marche)
    fiche["formules"] = list(produit.formules.filter(actif=True))
    return render(request, "boxes/box.html", {**contexte_page(request), **fiche})


@never_cache
@require_http_methods(["GET", "POST"])
def configurer(request, slug):
    """Configurateur : le client choisit exactement `nb_choix` articles parmi ceux proposés (validation serveur)."""
    produit, marche = _produit_compose(slug, Nature.BOX)
    if not produit.nb_choix:
        return redirect("box_detail", slug=slug)
    fiche = _fiche(produit, marche)
    erreur = ""
    choisis = (
        request.POST.getlist("selection")
        if request.method == "POST"
        else request.session.get("box_config", {}).get(slug, {}).get("selection", [])
    )
    perso = {
        "message": request.POST.get("message_cadeau", "") if request.method == "POST" else "",
        "destinataire": request.POST.get("destinataire", "") if request.method == "POST" else "",
    }
    if request.method == "POST":
        try:
            commandes.besoins_de(fiche["variante"], 1, choisis)
        except commandes.CommandeRefusee as refus:
            erreur = refus.message
        else:
            action = request.POST.get("action")
            if action == "abonner":
                request.session["box_config"] = {slug: {"selection": choisis, "personnalisation": perso}}
                return redirect("box_abonner", slug=slug)
            commandes.ajouter_au_panier(
                commandes.panier_de_session(request.session, creer=True),
                fiche["variante"],
                selection=choisis,
                personnalisation=perso,
            )
            messages.success(request, _("%(p)s ajouté au panier.") % {"p": produit.nom})
            return redirect("panier")
    disponibles = {x.composant.sku: x.composant.disponible >= x.quantite for x in fiche["choix"]}
    return render(
        request,
        "boxes/configurer.html",
        {
            **contexte_page(request),
            **fiche,
            "choisis": choisis,
            "erreur": erreur,
            "disponibles": disponibles,
            "perso": perso,
        },
    )


# --- Souscription (B040, B041, B042) ---


class AdresseAbonnementForm(forms.Form):
    formule = forms.ModelChoiceField(
        label=_l("Formule"), queryset=FormuleAbonnement.objects.none(), widget=forms.RadioSelect, empty_label=None
    )
    nom = forms.CharField(label=_l("Nom du destinataire"), max_length=96)
    telephone = forms.CharField(label=_l("Téléphone de livraison"), max_length=20)
    zone = forms.ModelChoiceField(
        label=_l("Ville de livraison"), queryset=ZoneLivraison.objects.none(), empty_label=None
    )
    quartier = forms.CharField(label=_l("Quartier"), max_length=80)
    repere = forms.CharField(label=_l("Repère de livraison"), max_length=96, required=False)
    operateur = forms.ChoiceField(
        label=_l("Opérateur Mobile Money"),
        choices=[("mtn", "MTN MoMo"), ("orange", "Orange Money")],
        widget=forms.RadioSelect,
    )

    def __init__(self, *args, produit, marche, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["formule"].queryset = produit.formules.filter(actif=True)
        self.fields["zone"].queryset = ZoneLivraison.objects.livrables(marche)
        for nom in ("nom", "telephone", "quartier", "repere"):
            self.fields[nom].widget.attrs["class"] = "saisie"
        self.fields["zone"].widget.attrs["class"] = "saisie"

    def clean(self):
        donnees = super().clean()
        zone, quartier = donnees.get("zone"), (donnees.get("quartier") or "").strip()
        if zone is not None and quartier:
            connus = {commandes._normaliser_texte(q): q for q in zone.quartiers}
            if connus:
                trouve = connus.get(commandes._normaliser_texte(quartier))
                if trouve is None:
                    self.add_error(
                        "quartier",
                        _("Nous ne livrons pas encore ce quartier. Quartiers desservis : %(q)s.")
                        % {"q": ", ".join(zone.quartiers)},
                    )
                else:
                    donnees["quartier"] = trouve
        telephone = commandes.telephone_e164(donnees.get("telephone", ""), "CM")
        if donnees.get("telephone") and not telephone:
            self.add_error("telephone", _("Saisissez un numéro camerounais valide, par exemple 6 99 00 00 00."))
        donnees["telephone"] = telephone or ""
        return donnees


@never_cache
@connexion_requise
@require_http_methods(["GET", "POST"])
def abonner(request, slug):
    produit, marche = _produit_compose(slug, Nature.BOX)
    config = request.session.get("box_config", {}).get(slug, {})
    selection = config.get("selection", [])
    if produit.nb_choix and not selection:
        messages.info(request, _("Choisissez d'abord le contenu de votre Box."))
        return redirect("box_configurer", slug=slug)
    client = request.client
    defaut = next((a for a in client.adresses.select_related("zone") if a.par_defaut), None)
    initial = {"nom": client.nom_affiche, "telephone": client.telephone}
    if defaut:
        initial.update(
            nom=defaut.nom_complet,
            telephone=defaut.telephone,
            zone=defaut.zone_id,
            quartier=defaut.quartier,
            repere=defaut.repere,
        )
    form = AdresseAbonnementForm(request.POST or None, produit=produit, marche=marche, initial=initial)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            bs.verifier_formule(d["formule"], selection)
        except bs.AbonnementRefuse as refus:
            form.add_error(None, str(refus))
        else:
            request.session["abonnement_brouillon"] = {
                "slug": slug,
                "formule": d["formule"].pk,
                "selection": selection,
                "personnalisation": config.get("personnalisation", {}),
                "adresse": {
                    "nom": d["nom"],
                    "telephone": d["telephone"],
                    "zone": d["zone"].pk,
                    "quartier": d["quartier"],
                    "repere": d["repere"],
                },
                "operateur": d["operateur"],
            }
            return redirect("abonnement_recap")
    fiche = _fiche(produit, marche)
    return render(
        request,
        "boxes/abonner.html",
        {
            **contexte_page(request),
            **fiche,
            "form": form,
            "formules": list(produit.formules.filter(actif=True)),
            "selection": selection,
            "noindex": True,
        },
    )


@never_cache
@connexion_requise
@require_http_methods(["GET", "POST"])
def recapitulatif(request):
    brouillon = request.session.get("abonnement_brouillon")
    if not brouillon:
        return redirect("box_liste")
    formule = get_object_or_404(FormuleAbonnement.objects.select_related("box"), pk=brouillon["formule"], actif=True)
    zone = get_object_or_404(ZoneLivraison, pk=brouillon["adresse"]["zone"])
    marche = marche_actif()
    fiche = _fiche(formule.box, marche)
    if request.method == "POST":
        try:
            abonnement, _echeance = bs.souscrire(
                request.client,
                formule,
                brouillon["selection"],
                brouillon["personnalisation"],
                {**brouillon["adresse"], "zone": zone},
                brouillon["operateur"],
            )
        except bs.AbonnementRefuse as refus:
            messages.error(request, str(refus))
            return redirect("box_abonner", slug=formule.box.slug)
        request.session.pop("abonnement_brouillon", None)
        request.session.pop("box_config", None)
        return redirect("compte_abonnement_confirmation", pk=abonnement.pk)
    from entreprise.models import ProfilEntreprise  # noqa: F401

    return render(
        request,
        "boxes/recapitulatif.html",
        {**contexte_page(request), **fiche, "formule": formule, "brouillon": brouillon, "zone": zone, "noindex": True},
    )


def _abonnement_du_client(request, pk):
    return get_object_or_404(Abonnement.objects.select_related("formule__box", "zone"), pk=pk, client=request.client)


@never_cache
@connexion_requise
@require_http_methods(["GET"])
def confirmation(request, pk):
    abonnement = bs.synchroniser(_abonnement_du_client(request, pk))
    premiere = abonnement.echeances.order_by("numero").first()
    return render(
        request,
        "boxes/confirmation.html",
        {
            **contexte_page(request),
            "abonnement": abonnement,
            "premiere": premiere,
            "titre_page": _("Abonnement"),
            "section": "abonnements",
            "actif": "compte",
            "noindex": True,
        },
    )


def _payer(request, abonnement):
    try:
        commande = bs.renouveler(abonnement)
    except bs.AbonnementRefuse as refus:
        messages.error(request, str(refus))
        return redirect("compte_abonnement", pk=abonnement.pk)
    if commande.statut_paiement == "paye":
        messages.info(request, _("Cette échéance est déjà réglée."))
        return redirect("compte_abonnement", pk=abonnement.pk)
    memoriser_commande(request, commande)
    tentative = paiements.initier(paiements.tentative_active(commande) or commande.tentatives.first())
    if tentative.url_paiement and tentative.statut == "en_attente":
        return redirect(tentative.url_paiement)
    return redirect("suivi", jeton=commandes.jeton_de(commande))


# --- Espace client (B043, B044, B045) ---


@never_cache
@connexion_requise
@require_http_methods(["GET"])
def liste_compte(request):
    abonnements = [bs.synchroniser(a) for a in request.client.abonnements.select_related("formule__box")]
    return render(
        request,
        "boxes/compte_liste.html",
        {
            **contexte_page(request),
            "abonnements": abonnements,
            "titre_page": _("Mes abonnements"),
            "section": "abonnements",
            "actif": "compte",
            "noindex": True,
        },
    )


@never_cache
@connexion_requise
@require_http_methods(["GET"])
def detail_compte(request, pk):
    abonnement = bs.synchroniser(_abonnement_du_client(request, pk))
    ouverte = abonnement.echeances.filter(payee_le__isnull=True, annulee_le__isnull=True).order_by("numero").first()
    reglable_des = ouverte.date_echeance - timedelta(days=abonnement.formule.rappel_jours) if ouverte else None
    return render(
        request,
        "boxes/compte_detail.html",
        {
            **contexte_page(request),
            "abonnement": abonnement,
            "echeances": [
                (e, commandes.jeton_de(e.commande) if e.commande else None)
                for e in abonnement.echeances.select_related("commande")
            ],
            "titre_page": _("Mon abonnement"),
            "section": "abonnements",
            "actif": "compte",
            "noindex": True,
            "ouverte": ouverte,
            "reglable": bool(ouverte) and reglable_des <= timezone.localdate(),
            "reglable_des": reglable_des,
        },
    )


@require_POST
@connexion_requise
def payer(request, pk):
    return _payer(request, _abonnement_du_client(request, pk))


def _action(request, pk, fonction, message):
    abonnement = _abonnement_du_client(request, pk)
    try:
        fonction(abonnement)
    except bs.AbonnementRefuse as refus:
        messages.error(request, str(refus))
    else:
        messages.success(request, message)
    return redirect("compte_abonnement", pk=pk)


@require_POST
@connexion_requise
def suspendre(request, pk):
    return _action(
        request, pk, bs.suspendre, _("Abonnement suspendu : aucune échéance ne sera émise et rien ne sera prélevé.")
    )


@require_POST
@connexion_requise
def reprendre(request, pk):
    return _action(
        request,
        pk,
        bs.reprendre,
        _("Abonnement repris : réglez l'échéance en cours pour recevoir votre prochaine Box."),
    )


@never_cache
@connexion_requise
@require_http_methods(["GET", "POST"])
def resilier(request, pk):
    abonnement = _abonnement_du_client(request, pk)
    if request.method == "POST":
        return _action(request, pk, bs.resilier, _("Abonnement résilié. Rien ne sera prélevé."))
    if not abonnement.ouvert:
        return redirect("compte_abonnement", pk=pk)
    return render(
        request,
        "boxes/resilier.html",
        {
            **contexte_page(request),
            "abonnement": abonnement,
            "titre_page": _("Résilier"),
            "section": "abonnements",
            "actif": "compte",
            "noindex": True,
        },
    )


class ModificationForm(forms.Form):
    formule = forms.ModelChoiceField(
        label=_l("Formule"), queryset=FormuleAbonnement.objects.none(), widget=forms.RadioSelect, empty_label=None
    )
    operateur = forms.ChoiceField(
        label=_l("Opérateur Mobile Money"),
        choices=[("mtn", "MTN MoMo"), ("orange", "Orange Money")],
        widget=forms.RadioSelect,
    )
    quartier = forms.CharField(label=_l("Quartier"), max_length=80)
    repere = forms.CharField(label=_l("Repère de livraison"), max_length=96, required=False)

    def __init__(self, *args, abonnement, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["formule"].queryset = abonnement.formule.box.formules.filter(actif=True)
        for nom in ("quartier", "repere"):
            self.fields[nom].widget.attrs["class"] = "saisie"


@never_cache
@connexion_requise
@require_http_methods(["GET", "POST"])
def modifier(request, pk):
    abonnement = _abonnement_du_client(request, pk)
    if not abonnement.ouvert:
        return redirect("compte_abonnement", pk=pk)
    box = abonnement.formule.box
    fiche = _fiche(box, marche_actif())
    form = ModificationForm(
        request.POST or None,
        abonnement=abonnement,
        initial={
            "formule": abonnement.formule_id,
            "operateur": abonnement.operateur,
            "quartier": abonnement.quartier,
            "repere": abonnement.repere,
        },
    )
    if request.method == "POST" and form.is_valid():
        selection = request.POST.getlist("selection") if box.nb_choix else None
        quartier = form.cleaned_data["quartier"].strip()
        connus = {commandes._normaliser_texte(q): q for q in abonnement.zone.quartiers}
        if connus and commandes._normaliser_texte(quartier) not in connus:
            form.add_error(
                "quartier",
                _("Nous ne livrons pas encore ce quartier. Quartiers desservis : %(q)s.")
                % {"q": ", ".join(abonnement.zone.quartiers)},
            )
        else:
            quartier = connus.get(commandes._normaliser_texte(quartier), quartier)
            try:
                bs.modifier(
                    abonnement,
                    selection=selection,
                    adresse={"quartier": quartier, "repere": form.cleaned_data["repere"]},
                    operateur=form.cleaned_data["operateur"],
                    formule=form.cleaned_data["formule"],
                )
            except bs.AbonnementRefuse as refus:
                form.add_error(None, str(refus))
            else:
                messages.success(
                    request, _("Abonnement modifié. Les changements s'appliquent aux prochaines échéances.")
                )
                return redirect("compte_abonnement", pk=pk)
    return render(
        request,
        "boxes/modifier.html",
        {
            **contexte_page(request),
            **fiche,
            "abonnement": abonnement,
            "form": form,
            "titre_page": _("Modifier"),
            "section": "abonnements",
            "actif": "compte",
            "noindex": True,
            "choisis": request.POST.getlist("selection") if request.method == "POST" else abonnement.selection,
        },
    )
