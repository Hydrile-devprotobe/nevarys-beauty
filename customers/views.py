"""Pages /compte/ de BEAUTY (D01). Toutes les réponses d'authentification sont uniformes (pas d'énumération)."""

import json
from datetime import timedelta
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from catalog import recommandations, vitrine
from catalog.models import Produit, marche_actif
from core.pages import contexte_page
from core.reseau import ip_client
from operations.models import AuditEvent, journaliser
from orders.services import etapes_livraison, jeton_de

from . import services
from .forms import (
    AdresseForm,
    ChangerMotDePasseForm,
    CodeForm,
    ConnexionForm,
    EmailSeulForm,
    InscriptionForm,
    MotDePasseSeulForm,
    NouveauMotDePasseForm,
    PreferencesForm,
    ProfilForm,
)
from .models import AdresseClient, Client, ObjetCode, TypeConsentement

PAR_PAGE = 10
FENETRE_REINIT = timedelta(minutes=15)


def _page(request, gabarit, contexte=None, statut=200):
    return render(
        request,
        gabarit,
        {**contexte_page(request), "noindex": True, "actif": "compte", **(contexte or {})},
        status=statut,
    )


def connexion_requise(vue):
    @wraps(vue)
    @never_cache
    def enveloppe(request, *args, **kwargs):
        if request.client is None:
            if request.session.pop("client_session_expiree", False) or request.client_session_expiree:
                messages.info(request, _("Votre session a expiré par sécurité. Reconnectez-vous pour continuer."))
            suite = request.get_full_path() if request.method == "GET" else ""
            adresse = reverse("compte_connexion") + (f"?suivant={suite}" if suite else "")
            return redirect(adresse)
        return vue(request, *args, **kwargs)

    return enveloppe


def _suivant(request):
    cible = request.POST.get("suivant") or request.GET.get("suivant") or ""
    ok = url_has_allowed_host_and_scheme(cible, allowed_hosts={request.get_host()}, require_https=request.is_secure())
    return cible if ok and cible.startswith("/") and not cible.startswith("//") else ""


def _anonyme(vue):
    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if request.client is not None:
            return redirect("compte")
        return vue(request, *args, **kwargs)

    return enveloppe


# --- Inscription et vérification de l'e-mail (B008, B010, B012) ------------------------------


@never_cache
@_anonyme
@require_http_methods(["GET", "POST"])
def inscription(request):
    form = InscriptionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        if not services.consommer("inscription-ip", ip_client(request), 10, timedelta(hours=1)).autorise:
            form.add_error(None, _("Trop de tentatives. Réessayez dans une heure."))
        else:
            try:
                services.inscrire(d["email"], d["mot_de_passe"], d["prenom"], d["nom"], d["telephone"], d["actualites"])
            except services.InscriptionRefusee as refus:
                for champ, erreurs in refus.erreurs.items():
                    for e in erreurs:
                        form.add_error(champ, e)
            else:
                from loyalty import parrainage

                parrainage.rattacher(d["email"], request.session.pop("code_parrain", ""))
                request.session["client_attente"] = {
                    "email": d["email"].strip().lower(),
                    "objet": ObjetCode.INSCRIPTION,
                }
                return redirect("compte_verification")
    return _page(request, "customers/inscription.html", {"form": form, "titre_page": _("Créer un compte")})


def _en_attente(request, objet):
    attente = request.session.get("client_attente")
    if not attente or attente.get("objet") != objet:
        return None, None
    client = Client.objects.filter(email=attente["email"], supprime_le__isnull=True).first()
    return attente, client


@never_cache
@_anonyme
@require_http_methods(["GET", "POST"])
def verification(request):
    attente, client = _en_attente(request, ObjetCode.INSCRIPTION)
    if attente is None:
        return redirect("compte_inscription")
    form = CodeForm(request.POST or None)
    if request.method == "POST":
        if request.POST.get("action") == "renvoyer":
            envoye = client is not None and not client.verifie and services.envoyer_code(client, ObjetCode.INSCRIPTION)
            if client is not None and not client.verifie and not envoye:
                messages.error(
                    request, _("Trop de demandes de code. Patientez quelques minutes avant d'en demander un autre.")
                )
            else:
                messages.success(request, _("Si le compte existe, un nouveau code vient d'être envoyé."))
            return redirect("compte_verification")
        if form.is_valid():
            resultat = (
                services.verifier_code(client, ObjetCode.INSCRIPTION, form.cleaned_data["code"])
                if client
                else "invalide"
            )
            if resultat == services.RESULTAT_OK:
                rattachees = services.confirmer_email(client)
                services.ouvrir_session(request, client)
                request.session.pop("client_attente", None)
                if rattachees:
                    messages.success(
                        request,
                        _("%(n)d commande(s) passée(s) avec cette adresse ont été rattachées à votre compte.")
                        % {"n": rattachees},
                    )
                return redirect("compte_bienvenue")
            form.add_error("code", _(_MESSAGES_CODE[resultat]))
    return _page(
        request,
        "customers/verification.html",
        {
            "form": form,
            "email": attente["email"],
            "minutes": settings.NEVARYS_CLIENT_OTP_MINUTES,
            "essais": settings.NEVARYS_CLIENT_OTP_ESSAIS,
            "titre_page": _("Vérifier votre e-mail"),
        },
    )


_MESSAGES_CODE = {
    services.RESULTAT_INVALIDE: "Code incorrect. Vérifiez le dernier e-mail reçu.",
    services.RESULTAT_EXPIRE: "Ce code a expiré ou n'existe pas. Demandez-en un nouveau.",
    services.RESULTAT_BLOQUE: "Trop d'essais pour ce code. Demandez-en un nouveau.",
}


@connexion_requise
@require_http_methods(["GET"])
def bienvenue(request):
    return _page(request, "customers/bienvenue.html", {"titre_page": _("Bienvenue")})


# --- Connexion et déconnexion (B007, B013, B087) -----------------------------------------------


@never_cache
@_anonyme
@require_http_methods(["GET", "POST"])
def connexion(request):
    if request.session.pop("client_session_expiree", False):
        messages.info(request, _("Votre session a expiré par sécurité. Reconnectez-vous pour continuer."))
    form = ConnexionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        client, motif = services.authentifier(
            form.cleaned_data["email"], form.cleaned_data["mot_de_passe"], ip_client(request)
        )
        if motif == "ok":
            services.ouvrir_session(request, client)
            return redirect(_suivant(request) or "compte")
        if motif == "non_verifie":
            request.session["client_attente"] = {"email": client.email, "objet": ObjetCode.INSCRIPTION}
            services.envoyer_code(client, ObjetCode.INSCRIPTION)
            messages.info(request, _("Confirmez d'abord votre e-mail avec le code que nous venons de vous envoyer."))
            return redirect("compte_verification")
        if motif == "bride":
            form.add_error(
                None, _("Trop de tentatives. Patientez quelques minutes ou réinitialisez votre mot de passe.")
            )
        else:
            form.add_error(None, _("Adresse e-mail ou mot de passe incorrect."))
    return _page(
        request, "customers/connexion.html", {"form": form, "suivant": _suivant(request), "titre_page": _("Connexion")}
    )


@never_cache
@require_http_methods(["GET", "POST"])
def deconnexion(request):
    if request.method == "POST":
        services.fermer_session(request)
        messages.success(request, _("Vous êtes déconnecté."))
        return redirect("accueil")
    if request.client is None:
        return redirect("compte_connexion")
    return _page(request, "customers/deconnexion.html", {"titre_page": _("Déconnexion")})


# --- Mot de passe oublié (B009, B011) ----------------------------------------------------------------


@never_cache
@_anonyme
@require_http_methods(["GET", "POST"])
def mot_de_passe_oublie(request):
    form = EmailSeulForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip().lower()
        if services.consommer("reinit-ip", ip_client(request), 10, timedelta(hours=1)).autorise:
            client = Client.objects.filter(email=email, supprime_le__isnull=True).first()
            if client is not None:
                services.envoyer_code(client, ObjetCode.REINITIALISATION)
        request.session["client_attente"] = {"email": email, "objet": ObjetCode.REINITIALISATION}
        return redirect("compte_reinitialisation_code")
    return _page(request, "customers/mot_de_passe_oublie.html", {"form": form, "titre_page": _("Mot de passe oublié")})


@never_cache
@_anonyme
@require_http_methods(["GET", "POST"])
def reinitialisation_code(request):
    attente, client = _en_attente(request, ObjetCode.REINITIALISATION)
    if attente is None:
        return redirect("compte_mot_de_passe_oublie")
    form = CodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        resultat = (
            services.verifier_code(client, ObjetCode.REINITIALISATION, form.cleaned_data["code"])
            if client
            else "invalide"
        )
        if resultat == services.RESULTAT_OK:
            request.session["client_reinit"] = {
                "id": client.pk,
                "jusqua": int((timezone.now() + FENETRE_REINIT).timestamp()),
            }
            request.session.pop("client_attente", None)
            return redirect("compte_reinitialisation")
        form.add_error("code", _(_MESSAGES_CODE[resultat]))
    return _page(
        request,
        "customers/reinitialisation_code.html",
        {
            "form": form,
            "email": attente["email"],
            "minutes": settings.NEVARYS_CLIENT_OTP_MINUTES,
            "titre_page": _("Saisir le code"),
        },
    )


@never_cache
@_anonyme
@require_http_methods(["GET", "POST"])
def reinitialisation(request):
    autorisation = request.session.get("client_reinit") or {}
    client = Client.objects.filter(pk=autorisation.get("id"), supprime_le__isnull=True).first()
    if client is None or autorisation.get("jusqua", 0) < timezone.now().timestamp():
        request.session.pop("client_reinit", None)
        messages.error(request, _("La réinitialisation a expiré. Recommencez la procédure."))
        return redirect("compte_mot_de_passe_oublie")
    form = NouveauMotDePasseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        erreurs = services.valider_mot_de_passe(form.cleaned_data["mot_de_passe"], client)
        if erreurs:
            for e in erreurs:
                form.add_error("mot_de_passe", e)
        else:
            services.changer_mot_de_passe(client, form.cleaned_data["mot_de_passe"])
            services.confirmer_email(client)  # le code a prouvé la maîtrise de l'adresse
            services.reinitialiser_limite("connexion", client.email)
            request.session.pop("client_reinit", None)
            messages.success(request, _("Mot de passe modifié. Connectez-vous avec le nouveau mot de passe."))
            return redirect("compte_connexion")
    return _page(request, "customers/reinitialisation.html", {"form": form, "titre_page": _("Nouveau mot de passe")})


# --- Espace client ---------------------------------------------------------------------------------------


def _fidelite(client):
    """Points et niveau réels ; None tant que le programme n'est pas ouvert commercialement."""
    from loyalty import services as fidelite
    from loyalty.models import ParametresFidelite

    if not ParametresFidelite.charger().actif:
        return None
    return {"points": fidelite.solde(client), **fidelite.progression(client)}


@connexion_requise
@require_http_methods(["GET"])
def tableau(request):
    client = request.client
    commandes = client.commandes.order_by("-cree_le")
    derniere = commandes.prefetch_related("lignes__variante__produit__images__media").first()
    favoris = client.favoris.values_list("produit_id", flat=True)
    abonnements = client.abonnements.filter(statut__in=["actif", "suspendu"]).select_related("formule__box")
    return _page(
        request,
        "customers/tableau.html",
        {
            "titre_page": _("Mon compte"),
            "derniere": derniere,
            "derniere_jeton": jeton_de(derniere) if derniere else "",
            "derniere_etapes": etapes_livraison(derniere) if derniere else [],
            "nb_commandes": commandes.count(),
            "nb_favoris": len(favoris),
            "nb_abonnements": abonnements.count(),
            "abonnement": abonnements.order_by("prochaine_echeance", "pk").first(),
            "favoris": list(vitrine.produits(marche_actif()).filter(pk__in=favoris)[:3]),
            "fidelite": _fidelite(client),
            "section": "tableau",
        },
    )


@connexion_requise
@require_http_methods(["GET", "POST"])
def profil(request):
    client = request.client
    form = ProfilForm(
        request.POST or None, initial={"prenom": client.prenom, "nom": client.nom, "telephone": client.telephone}
    )
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        client.prenom, client.nom, client.telephone = d["prenom"].strip(), d["nom"].strip(), d["telephone"]
        client.save(update_fields=["prenom", "nom", "telephone", "maj_le"])
        messages.success(request, _("Profil mis à jour."))
        return redirect("compte_profil")
    return _page(request, "customers/profil.html", {"form": form, "titre_page": _("Mon profil"), "section": "profil"})


@connexion_requise
@require_http_methods(["GET"])
def adresses(request):
    return _page(
        request,
        "customers/adresses.html",
        {
            "adresses": request.client.adresses.select_related("zone"),
            "maximum": AdresseClient.MAXIMUM,
            "titre_page": _("Mes adresses"),
            "section": "adresses",
        },
    )


@connexion_requise
@require_http_methods(["GET", "POST"])
def adresse_modifier(request, pk=None):
    client = request.client
    adresse = get_object_or_404(AdresseClient, pk=pk, client=client) if pk else None
    if adresse is None and client.adresses.count() >= AdresseClient.MAXIMUM:
        messages.error(request, _("Vous avez atteint le maximum de %(n)d adresses.") % {"n": AdresseClient.MAXIMUM})
        return redirect("compte_adresses")
    form = AdresseForm(
        request.POST or None,
        instance=adresse,
        initial={
            "par_defaut": adresse.par_defaut if adresse else False,
            "nom_complet": client.nom_affiche,
            "telephone": client.telephone,
        },
    )
    if request.method == "POST" and form.is_valid():
        objet = form.save(commit=False)
        try:
            services.enregistrer_adresse(client, objet, form.cleaned_data["par_defaut"])
        except ValidationError as exc:
            form.add_error(None, exc.message)
        else:
            messages.success(request, _("Adresse enregistrée."))
            return redirect("compte_adresses")
    return _page(
        request,
        "customers/adresse_form.html",
        {
            "form": form,
            "adresse": adresse,
            "titre_page": _("Modifier l'adresse") if adresse else _("Nouvelle adresse"),
            "section": "adresses",
        },
    )


@connexion_requise
@require_POST
def adresse_supprimer(request, pk):
    adresse = get_object_or_404(AdresseClient, pk=pk, client=request.client)
    services.supprimer_adresse(request.client, adresse)
    messages.success(request, _("Adresse supprimée."))
    return redirect("compte_adresses")


@connexion_requise
@require_POST
def adresse_defaut(request, pk):
    adresse = get_object_or_404(AdresseClient, pk=pk, client=request.client)
    services.enregistrer_adresse(request.client, adresse, True)
    messages.success(request, _("Adresse par défaut mise à jour."))
    return redirect("compte_adresses")


@connexion_requise
@require_http_methods(["GET", "POST"])
def preferences(request):
    client = request.client
    form = PreferencesForm(
        request.POST if request.method == "POST" else None,
        initial={"actualites": services.etat_consentement(client, TypeConsentement.ACTUALITES)},
    )
    if request.method == "POST" and form.is_valid():
        services.consigner(client, TypeConsentement.ACTUALITES, form.cleaned_data["actualites"])
        messages.success(request, _("Préférences enregistrées."))
        return redirect("compte_preferences")
    return _page(
        request, "customers/preferences.html", {"form": form, "titre_page": _("Préférences"), "section": "preferences"}
    )


@connexion_requise
@require_http_methods(["GET"])
def securite(request):
    return _page(request, "customers/securite.html", {"titre_page": _("Sécurité"), "section": "securite"})


@connexion_requise
@require_POST
def deconnecter_partout(request):
    services.invalider_sessions(request.client)
    request.session[services.CLE_VERSION] = request.client.version_session  # cet appareil reste connecté
    journaliser(AuditEvent.Action.CLIENT_SESSIONS_FERMEES, acteur_libelle="client", cible=request.client)
    messages.success(request, _("Tous les autres appareils ont été déconnectés."))
    return redirect("compte_securite")


@connexion_requise
@require_http_methods(["GET", "POST"])
def mot_de_passe(request):
    client = request.client
    form = ChangerMotDePasseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if services.limite_atteinte("mdp", client.pk, 5, timedelta(minutes=15)):
            form.add_error(None, _("Trop de tentatives. Patientez quelques minutes."))
        elif not client.verifier_mot_de_passe(form.cleaned_data["actuel"]):
            services.compter("mdp", client.pk, timedelta(minutes=15))
            form.add_error("actuel", _("Le mot de passe actuel est incorrect."))
        else:
            erreurs = services.valider_mot_de_passe(form.cleaned_data["mot_de_passe"], client)
            for e in erreurs:
                form.add_error("mot_de_passe", e)
            if not erreurs:
                services.changer_mot_de_passe(client, form.cleaned_data["mot_de_passe"])
                request.session[services.CLE_VERSION] = client.version_session
                messages.success(request, _("Mot de passe modifié. Les autres appareils ont été déconnectés."))
                return redirect("compte_securite")
    return _page(
        request,
        "customers/mot_de_passe.html",
        {"form": form, "titre_page": _("Modifier le mot de passe"), "section": "securite"},
    )


# --- Confidentialité, export, suppression (B085, B086) -------------------------------------------------------


@connexion_requise
@require_http_methods(["GET"])
def confidentialite(request):
    return _page(
        request,
        "customers/confidentialite.html",
        {
            "titre_page": _("Confidentialité et données"),
            "section": "confidentialite",
            "consentements": request.client.consentements.all()[:20],
        },
    )


@connexion_requise
@require_POST
def export(request):
    donnees = services.exporter_donnees(request.client)
    journaliser(AuditEvent.Action.CLIENT_DONNEES_EXPORTEES, acteur_libelle="client", cible=request.client)
    reponse = HttpResponse(
        json.dumps(donnees, ensure_ascii=False, indent=2), content_type="application/json; charset=utf-8"
    )
    reponse["Content-Disposition"] = 'attachment; filename="nevarys-mes-donnees.json"'
    reponse["Cache-Control"] = "no-store"
    return reponse


@connexion_requise
@require_http_methods(["GET", "POST"])
def suppression(request):
    client = request.client
    form = MotDePasseSeulForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if services.limite_atteinte("mdp", client.pk, 5, timedelta(minutes=15)):
            form.add_error(None, _("Trop de tentatives. Patientez quelques minutes."))
        elif not client.verifier_mot_de_passe(form.cleaned_data["mot_de_passe"]):
            services.compter("mdp", client.pk, timedelta(minutes=15))
            form.add_error("mot_de_passe", _("Le mot de passe est incorrect."))
        else:
            if services.envoyer_code(client, ObjetCode.SUPPRESSION):
                request.session["client_suppression"] = int(
                    (timezone.now() + timedelta(minutes=settings.NEVARYS_CLIENT_OTP_MINUTES)).timestamp()
                )
                return redirect("compte_suppression_code")
            form.add_error(None, _("Trop de demandes de code. Patientez quelques minutes."))
    return _page(
        request,
        "customers/suppression.html",
        {"form": form, "titre_page": _("Supprimer mon compte"), "section": "confidentialite"},
    )


@connexion_requise
@require_http_methods(["GET", "POST"])
def suppression_code(request):
    client = request.client
    if request.session.get("client_suppression", 0) < timezone.now().timestamp():
        return redirect("compte_suppression")
    form = CodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        resultat = services.verifier_code(client, ObjetCode.SUPPRESSION, form.cleaned_data["code"])
        if resultat == services.RESULTAT_OK:
            services.supprimer_compte(client)
            services.fermer_session(request)
            request.session.pop("client_suppression", None)
            messages.success(request, _("Votre compte a été supprimé et vos données personnelles anonymisées."))
            return redirect("accueil")
        form.add_error("code", _(_MESSAGES_CODE[resultat]))
    return _page(
        request,
        "customers/suppression_code.html",
        {
            "form": form,
            "minutes": settings.NEVARYS_CLIENT_OTP_MINUTES,
            "titre_page": _("Confirmer la suppression"),
            "section": "confidentialite",
        },
    )


# --- Commandes (B066, B070) ----------------------------------------------------------------------------------------


@connexion_requise
@require_http_methods(["GET"])
def commandes(request):
    client = request.client
    filtre = request.GET.get("statut", "")
    liste = client.commandes.order_by("-cree_le")
    if filtre in ("paye", "en_attente", "echoue", "expire"):
        liste = liste.filter(statut_paiement=filtre)
    elif filtre == "livre":
        liste = liste.filter(statut_logistique="livree")
    try:
        numero = max(1, int(request.GET.get("page", 1)))
    except ValueError:
        numero = 1
    total = liste.count()
    debut = (numero - 1) * PAR_PAGE
    page = [(c, jeton_de(c)) for c in liste[debut : debut + PAR_PAGE]]
    il_y_a_un_an = timezone.now() - timedelta(days=365)
    payees = client.commandes.filter(statut_paiement="paye", cree_le__gte=il_y_a_un_an)
    depense = sum(c.total for c in payees)
    return _page(
        request,
        "customers/commandes.html",
        {
            "page": page,
            "filtre": filtre,
            "numero": numero,
            "precedente": numero - 1 if numero > 1 else None,
            "suivante": numero + 1 if debut + PAR_PAGE < total else None,
            "total": total,
            "nb_payees_12m": payees.count(),
            "depense_12m": depense,
            "titre_page": _("Mes commandes"),
            "section": "commandes",
        },
    )


# --- Favoris (B031, B032) --------------------------------------------------------------------------------


@never_cache
@require_POST
def favori_basculer(request):
    """Bascule d'un favori. Un visiteur sans compte est invité à se connecter ; aucun état n'est conservé pour lui."""
    marche = marche_actif()
    produit = get_object_or_404(Produit.objects.vendus(marche), slug=request.POST.get("produit", ""))
    retour = _suivant(request) or reverse("produit", args=[produit.slug])
    if request.client is None:
        messages.info(request, _("Connectez-vous ou créez un compte pour enregistrer vos favoris."))
        return redirect(f"{reverse('compte_connexion')}?suivant={retour}")
    if services.basculer_favori(request.client, produit):
        messages.success(request, _("%(p)s ajouté à vos favoris.") % {"p": produit.nom})
    else:
        messages.success(request, _("%(p)s retiré de vos favoris.") % {"p": produit.nom})
    return redirect(retour)


@connexion_requise
@require_http_methods(["GET"])
def favoris(request):
    marche = marche_actif()
    ordre = {pk: i for i, pk in enumerate(request.client.favoris.values_list("produit_id", flat=True))}
    liste = sorted(vitrine.produits(marche).filter(favoris__client=request.client), key=lambda p: ordre.get(p.pk, 0))
    ids = set(ordre)
    retires = len(ids) - len(liste)  # favoris dont la fiche n'est plus en vente
    reco = recommandations.recommander(marche, client=request.client, limite=4)
    return _page(
        request,
        "customers/favoris.html",
        {"produits": liste, "retires": retires, "recos": reco, "titre_page": _("Mes favoris"), "section": "favoris"},
    )
