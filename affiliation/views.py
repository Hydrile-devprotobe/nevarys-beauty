"""Espace affilié (BEAUTY, /affilies/) : mobile-first, aucune donnée client, aucun solde, aucune commission.

Les commissions et les retraits NE SONT PAS ACTIVÉS (LOT 05/06) : l'interface de sécurité des futurs changements de
numéro et retraits est PRÉPARÉE (ré-authentification) mais n'exécute rien."""

from functools import wraps
from urllib.parse import quote

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import prefetch_related_objects
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from accounts.mfa import qr_code_data_uri
from catalog.models import Produit
from core.pages import contexte_page
from core.reseau import ip_client

from . import attribution, canaux, comptes, liens, recuperation, second_facteur, tableau
from .forms import (
    CandidatureForm,
    CodeForm,
    CodeSecondFacteurForm,
    ConnexionForm,
    EmailRecuperationForm,
    LienForm,
    MotDePasseForm,
    NouveauMotDePasseForm,
    ReauthForm,
)
from .models import LienAffilie, ParametresAffiliation, StatutAffilie, UsageDefi


def _reseau(request):
    return ip_client(request)


def _page(request, gabarit, contexte=None, statut=200):
    reponse = render(
        request,
        gabarit,
        {**contexte_page(request), "noindex": True, "actif": "affilies", **(contexte or {})},
        status=statut,
    )
    reponse["Referrer-Policy"] = (
        "same-origin"  # aucune adresse transmise à l'extérieur ; pas de no-referrer (casserait la protection CSRF)
    )
    return reponse


def connecte_requis(vue):
    """Session d'affilié ouverte (mot de passe), que le second facteur soit présenté ou non."""

    @wraps(vue)
    @never_cache
    def enveloppe(request, *args, **kwargs):
        if request.affilie is None:
            if request.affilie_session_expiree:
                messages.info(request, _("Votre session a expiré par sécurité. Reconnectez-vous."))
            return redirect("affilie_connexion")
        return vue(request, *args, **kwargs)

    return enveloppe


def affilie_requis(vue):
    """Session ouverte ET, pour un affilié actif, second facteur présenté (ou enrôlement à faire)."""

    @wraps(vue)
    @connecte_requis
    def enveloppe(request, *args, **kwargs):
        if second_facteur.requis(request.affilie) and not comptes.session_verifiee(request):
            if second_facteur.facteur(request.affilie.pk) is None:
                return redirect("affilie_double_authentification")
            comptes.fermer_session(request)  # appareil associé depuis l'ouverture : reconnexion complète
            return redirect("affilie_connexion")
        return vue(request, *args, **kwargs)

    return enveloppe


def actif_requis(vue):
    @wraps(vue)
    @affilie_requis
    def enveloppe(request, *args, **kwargs):
        if request.affilie.statut != StatutAffilie.ACTIF:
            messages.info(request, _("Cette page est réservée aux comptes actifs. Voici l'état de votre compte."))
            return redirect("affilie_espace")
        return vue(request, *args, **kwargs)

    return enveloppe


@require_http_methods(["GET"])
def charte(request):
    from .comptes import VERSION_CHARTE

    return _page(request, "affiliation/charte.html", {"version": VERSION_CHARTE})


@require_http_methods(["GET"])
def presentation(request):
    return _page(
        request,
        "affiliation/presentation.html",
        {
            "parametres": ParametresAffiliation.courants(),
            "form": ConnexionForm(),
            "nb_produits": Produit.objects.filter(statut="publie").count(),
            "fenetre": attribution.fenetre_effective_libelle(),
        },
    )


@never_cache
@sensitive_post_parameters("mot_de_passe")
@require_http_methods(["GET", "POST"])
def candidature(request):
    if request.affilie is not None:
        return redirect("affilie_espace")
    parametres = ParametresAffiliation.courants()
    form = CandidatureForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            comptes.candidater(
                email=d["email"],
                mot_de_passe=d["mot_de_passe"],
                nom_affiche=d["nom_affiche"],
                telephone=d["telephone"],
                canal=d["canal"],
                charte=d["charte"],
                reseau=_reseau(request),
            )
        except comptes.CandidatureRefusee as refus:
            for champ, message in refus.erreurs.items():
                form.add_error(champ if champ in form.fields else None, message)
            return _page(request, "affiliation/candidature.html", {"form": form, "parametres": parametres}, 400)
        # Réponse UNIFORME (adresse nouvelle ou déjà connue) : aucune énumération.
        messages.success(request, _("Candidature enregistrée. Connectez-vous pour la soumettre à l'équipe."))
        return redirect("affilie_connexion")
    return _page(
        request,
        "affiliation/candidature.html",
        {"form": form, "parametres": parametres},
        200 if request.method == "GET" or form.is_valid() else 400,
    )


@never_cache
@sensitive_post_parameters("mot_de_passe")
@require_http_methods(["GET", "POST"])
def connexion(request):
    if request.affilie is not None:
        return redirect("affilie_espace")
    form = ConnexionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        affilie, motif = comptes.authentifier(
            form.cleaned_data["email"], form.cleaned_data["mot_de_passe"], _reseau(request)
        )
        if motif == "bride":
            form.add_error(None, _("Trop de tentatives. Réessayez dans quelques minutes."))
            return _page(request, "affiliation/connexion.html", {"form": form}, 429)
        if affilie is None or affilie.statut in (StatutAffilie.REFUSE, StatutAffilie.REVOQUE):
            form.add_error(  # message unique : aucune énumération ; renvoie vers l'équipe pour tout accès bloqué
                None,
                _(
                    "Adresse ou mot de passe incorrect, ou accès non disponible. "
                    "En cas de doute, écrivez à l'équipe depuis la page Contact."
                ),
            )
            return _page(request, "affiliation/connexion.html", {"form": form}, 400)
        if second_facteur.facteur(affilie.pk) is not None:
            comptes.mettre_en_attente(request, affilie)
            return redirect("affilie_connexion_code")
        comptes.ouvrir_session(request, affilie)
        return redirect("affilie_espace")
    return _page(
        request,
        "affiliation/connexion.html",
        {"form": form},
        200 if request.method == "GET" or form.is_valid() else 400,
    )


@never_cache
@sensitive_post_parameters("code")
@require_http_methods(["GET", "POST"])
def connexion_code(request):
    affilie = comptes.en_attente(request)
    if affilie is None:
        comptes.fermer_session(request)
        return redirect("affilie_connexion")
    form = CodeSecondFacteurForm(request.POST or None)
    statut = 200
    if request.method == "POST":
        statut = 400
        if form.is_valid():
            try:
                genre = second_facteur.verifier(affilie.pk, form.cleaned_data["code"])
            except second_facteur.SecondFacteurRefuse as refus:
                form.add_error(None, refus.message)
                statut = 429
            else:
                if genre:
                    comptes.ouvrir_session(request, affilie, facteur=genre)
                    return redirect("affilie_espace")
                form.add_error("code", _("Code invalide ou déjà utilisé."))
    return _page(request, "affiliation/connexion_code.html", {"form": form}, statut)


def _verifier_adresse(request, a):
    """Enrôlement renforcé : la clé n'est montrée et associée qu'après saisie du code envoyé à l'adresse."""
    statut, erreur, action = 200, "", request.POST.get("action", "") if request.method == "POST" else ""
    try:
        if action == "envoyer_code":
            second_facteur.envoyer_code_enrolement(request, a)
            messages.success(request, _("Code envoyé à votre adresse."))
            return redirect("affilie_double_authentification")
        if action == "verifier_code":
            second_facteur.verifier_code_enrolement(request, a, request.POST.get("code_courriel", ""))
            return redirect("affilie_double_authentification")
    except second_facteur.SecondFacteurRefuse as refus:
        statut, erreur = {"bride": 429, "canal": 503}.get(refus.code, 400), refus.message
    return _page(
        request,
        "affiliation/double_authentification.html",
        {"affilie": a, "rubrique": "compte", "verification": True, "erreur": erreur},
        statut=statut,
    )


@connecte_requis
@sensitive_post_parameters("code")
@require_http_methods(["GET", "POST"])
def double_authentification(request):
    """Enrôlement (premier appareil) ou remplacement. Remplacer exige un code récent ou un code de secours."""
    a = request.affilie
    existant = second_facteur.facteur(a.pk)
    if existant and not (comptes.facteur_recent(request) or request.session.get(comptes.CLE_2F_SECOURS)):
        messages.info(request, _("Confirmez d'abord avec votre application d'authentification actuelle."))
        return redirect("affilie_securite")
    if not comptes.reauth_recente(request):
        if existant:
            messages.info(request, _("Confirmez d'abord votre mot de passe."))
            return redirect("affilie_securite")
        comptes.fermer_session(request)
        messages.info(request, _("Reconnectez-vous pour associer votre application."))
        return redirect("affilie_connexion")
    if not second_facteur.adresse_verifiee(request, a):
        return _verifier_adresse(request, a)
    form = CodeSecondFacteurForm(request.POST or None)
    form.fields["code"].help_text = _("Les 6 chiffres affichés par l'application que vous associez.")
    statut = 200
    if request.method == "POST":
        statut = 400
        if form.is_valid():
            try:
                codes = second_facteur.confirmer(a.pk, form.cleaned_data["code"])
            except second_facteur.SecondFacteurRefuse as refus:
                form.add_error(None, refus.message)
                statut = 429 if refus.code == "bride" else 400
            else:
                a.refresh_from_db()
                comptes.ouvrir_session(request, a, facteur="totp")
                return _page(
                    request, "affiliation/codes_secours.html", {"codes": codes, "affilie": a, "rubrique": "compte"}
                )
    appareil = second_facteur.preparer(a.pk)
    return _page(
        request,
        "affiliation/double_authentification.html",
        {
            "form": form,
            "affilie": a,
            "rubrique": "compte",
            "remplacement": existant is not None,
            "secret": second_facteur.secret_lisible(appareil.cle_en_attente),
            "qr": qr_code_data_uri(second_facteur.adresse_otpauth(a, appareil.cle_en_attente)),
        },
        statut,
    )


@require_POST
@never_cache
def deconnexion(request):
    comptes.fermer_session(request)
    messages.info(request, _("Vous êtes déconnecté."))
    return redirect("affilies")


@affilie_requis
@require_http_methods(["GET", "POST"])
def espace(request):
    a = request.affilie
    if request.method == "POST" and request.POST.get("action") == "soumettre":
        try:
            comptes.soumettre(a.pk)
        except comptes.CandidatureRefusee as refus:
            messages.error(request, refus.erreurs.get("__all__", _("Dossier incomplet.")))
        else:
            messages.success(request, _("Candidature soumise. L'équipe l'examine : aucune réponse automatique."))
        return redirect("affilie_espace")
    contexte = {"affilie": a, "statuts": StatutAffilie, "rubrique": "pilotage"}
    if a.statut != StatutAffilie.ACTIF:
        return _page(request, "affiliation/statut.html", contexte)
    contexte.update(
        {
            "ventes": tableau.ventes(a),
            "commissions": tableau.commissions(a),
            "dernieres": tableau.dernieres_commissions(a),
            "quota": tableau.liens_actifs(a),
            "a_promouvoir": Produit.objects.filter(statut="publie")
            .prefetch_related("images__media")
            .order_by("-modifie_le")
            .first(),
            "capture_active": attribution.capture_active(),
        }
    )
    return _page(request, "affiliation/espace.html", contexte)


@actif_requis
@require_http_methods(["GET", "POST"])
def liste_liens(request):
    a = request.affilie
    choisi = request.GET.get("produit", "")[:140]
    form = LienForm(request.POST or None, initial={"produit": choisi, "canal": a.canal_principal})
    if request.method == "POST":
        if form.is_valid():
            try:
                liens.creer_lien(a.pk, produit_slug=form.cleaned_data["produit"], canal=form.cleaned_data["canal"])
            except liens.LienRefuse as refus:
                messages.error(request, refus.message)
            else:
                messages.success(
                    request, _("Lien créé. Copiez-le et partagez-le vous-même : rien n'est envoyé automatiquement.")
                )
            return redirect("affilie_liens")
    items = []
    for lien in LienAffilie.objects.filter(affilie=a).select_related("produit")[:50]:
        url = request.build_absolute_uri(liens.chemin(lien)) if lien.valide() else ""
        texte = liens.message_de_partage(lien, url) if url else ""
        items.append(
            {
                "lien": lien,
                "url": url,
                "message": texte,
                "whatsapp": "https://wa.me/?text=" + quote(texte, safe="") if texte else "",
            }
        )
    # Produits à promouvoir : une seule lecture du catalogue publié (nom, adresse, catégorie), puis filtre et page de
    # quatre ; les photos ne sont lues que pour les cartes affichées. « Promouvoir » préremplit le formulaire.
    publies = list(
        Produit.objects.filter(statut="publie")
        .select_related("categorie")
        .only("nom", "slug", "categorie")
        .order_by("nom")
    )
    recherche, categorie = request.GET.get("q", "").strip()[:60], request.GET.get("categorie", "")[:80]
    page_produits = Paginator(
        [
            p
            for p in publies
            if recherche.casefold() in p.nom.casefold() and (not categorie or p.categorie.slug == categorie)
        ],
        4,
    ).get_page(request.GET.get("p"))
    choisi = next((p for p in publies if p.slug == form["produit"].value()), None)
    prefetch_related_objects([*page_produits, *([choisi] if choisi else [])], "images__media")
    dernier = next((i for i in items if i["url"]), None)
    return _page(
        request,
        "affiliation/liens.html",
        {
            "items": items,
            "dernier": dernier,
            "qr": qr_code_data_uri(dernier["url"]) if dernier else "",
            "form": form,
            "produits": publies[:60],
            "choisi": choisi,
            "page_produits": page_produits,
            "categories": sorted({p.categorie for p in publies}, key=lambda c: (c.ordre, c.nom)),
            "categorie": categorie,
            "recherche": recherche,
            "affilie": a,
            "rubrique": "promotion",
            "capture_active": attribution.capture_active(),
            "liens_max": ParametresAffiliation.courants().liens_max,
        },
    )


@actif_requis
@require_http_methods(["GET", "POST"])
def revoquer(request, pk):
    lien = LienAffilie.objects.filter(pk=pk, affilie=request.affilie).select_related("produit").first()
    if lien is None:
        raise Http404  # même réponse qu'un lien inexistant (IDOR)
    if request.method == "GET":  # étape de confirmation : un lien déjà partagé ne se révoque pas d'un seul appui
        return _page(
            request,
            "affiliation/lien_revoquer.html",
            {"lien": lien, "affilie": request.affilie, "rubrique": "promotion"},
        )
    try:
        liens.revoquer_lien(pk, affilie_id=request.affilie.pk)
    except (liens.LienRefuse, LienAffilie.DoesNotExist):
        raise Http404 from None
    nom = lien.produit.nom if lien.produit_id else _("Toute la boutique")
    messages.success(request, _("Lien révoqué (%(nom)s) : il ne produira plus d'attribution.") % {"nom": nom})
    return redirect("affilie_liens")


SEUIL_DETAIL = tableau.SEUIL_DETAIL


@actif_requis
@require_http_methods(["GET"])
def statistiques(request):
    ventes = tableau.ventes(request.affilie)
    return _page(
        request,
        "affiliation/statistiques.html",
        {
            "affilie": request.affilie,
            "rubrique": "performances",
            **ventes,
            "commissions": tableau.commissions(request.affilie),
            "capture_active": attribution.capture_active(),
        },
    )


@affilie_requis
@sensitive_post_parameters("mot_de_passe", "actuel", "nouveau")
@require_http_methods(["GET", "POST"])
def securite_compte(request):
    a = request.affilie
    mdp_form, reauth_form, code_form = MotDePasseForm(), ReauthForm(), CodeForm()
    facteur_form = CodeSecondFacteurForm(prefix=None)
    facteur = second_facteur.facteur(a.pk)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "second_facteur":
            facteur_form = CodeSecondFacteurForm(request.POST)
            if facteur_form.is_valid():
                try:
                    genre = second_facteur.verifier(a.pk, facteur_form.cleaned_data["code"])
                except second_facteur.SecondFacteurRefuse as refus:
                    facteur_form.add_error(None, refus.message)
                else:
                    if genre:
                        comptes.noter_facteur(request, genre)
                        messages.success(request, _("Double authentification confirmée."))
                        return redirect("affilie_securite")
                    facteur_form.add_error("code", _("Code invalide ou déjà utilisé."))
        elif action == "reauth":
            reauth_form = ReauthForm(request.POST)
            if reauth_form.is_valid():
                if comptes.reauthentifier(request, a, reauth_form.cleaned_data["mot_de_passe"], _reseau(request)):
                    messages.success(request, _("Identité reconfirmée pour quelques minutes."))
                    return redirect("affilie_securite")
                reauth_form.add_error(None, _("Mot de passe incorrect ou trop de tentatives."))
        elif action == "mot_de_passe":
            mdp_form = MotDePasseForm(request.POST)
            if mdp_form.is_valid():
                if facteur and not (comptes.facteur_recent(request) or request.session.get(comptes.CLE_2F_SECOURS)):
                    mdp_form.add_error(None, _("Confirmez d'abord avec votre application d'authentification."))
                elif not comptes.reauth_recente(request):
                    mdp_form.add_error(None, _("Confirmez d'abord votre identité (formulaire ci-dessus)."))
                elif not comptes.reauthentifier(request, a, mdp_form.cleaned_data["actuel"], _reseau(request)):
                    mdp_form.add_error("actuel", _("Mot de passe actuel incorrect ou trop de tentatives."))
                else:
                    erreurs = comptes.valider_mot_de_passe(mdp_form.cleaned_data["nouveau"], a)
                    if erreurs:
                        mdp_form.add_error("nouveau", " ".join(erreurs))
                    else:
                        comptes.changer_mot_de_passe(a.pk, mdp_form.cleaned_data["nouveau"])
                        comptes.fermer_session(request)
                        messages.success(request, _("Mot de passe modifié. Reconnectez-vous."))
                        return redirect("affilie_connexion")
        elif action == "verifier_email":
            try:
                recuperation.envoyer_verification_email(a, request.build_absolute_uri)
                messages.info(
                    request, _("Lien de confirmation adressé (démonstration : aucun e-mail réel n'est envoyé).")
                )
            except recuperation.DefiRefuse as refus:
                messages.error(request, refus.message)
            return redirect("affilie_securite")
        elif action == "envoyer_code":
            try:
                recuperation.envoyer_code_telephone(a)
                messages.info(
                    request,
                    _("Code adressé (démonstration : aucun SMS réel). Valable 10 minutes, 5 essais au plus."),
                )
            except recuperation.DefiRefuse as refus:
                messages.error(request, refus.message)
            return redirect("affilie_securite")
        elif action == "confirmer_code":
            code_form = CodeForm(request.POST)
            if code_form.is_valid():
                try:
                    recuperation.confirmer_code_telephone(a, code_form.cleaned_data["code"])
                    messages.success(request, _("Numéro confirmé (démonstration)."))
                    return redirect("affilie_securite")
                except recuperation.DefiRefuse as refus:
                    code_form.add_error("code", refus.message)
        elif action == "deconnecter_partout":
            comptes.invalider_sessions(a.pk)
            comptes.fermer_session(request)
            messages.success(request, _("Toutes vos sessions sont fermées."))
            return redirect("affilie_connexion")
    return _page(
        request,
        "affiliation/securite.html",
        {
            "affilie": a,
            "mdp_form": mdp_form,
            "reauth_form": reauth_form,
            "reauth_ok": comptes.reauth_recente(request),
            "code_form": code_form,
            "facteur_form": facteur_form,
            "facteur": facteur,
            "facteur_recent": comptes.facteur_recent(request),
            "email_masque": canaux.masquer(a.email),
            "telephone_masque": canaux.masquer(a.telephone),
            "quota": tableau.liens_actifs(a),
            "premier_lien": LienAffilie.objects.filter(affilie=a).exists(),
            "commissions": tableau.regle_affichee(),
            "rubrique": "compte",
        },
    )


SEUIL_DETAIL_COMMISSIONS = SEUIL_DETAIL  # comme les statistiques : pas de détail qui révélerait le sort d'une vente


@actif_requis
@require_http_methods(["GET"])
def commissions_affilie(request):
    """LOT 05 : SES commissions SIMULÉES seulement (soldes dérivés du ledger), aucun détail client, aucun retrait."""
    from commissions.models import Commission

    contexte = {"affilie": request.affilie, "rubrique": "finance", **tableau.commissions(request.affilie)}
    if contexte["visible"]:
        qs = Commission.objects.filter(affilie=request.affilie).only(
            "statut", "montant_net", "eligible_le", "disponible_a_partir_du", "gelee_le", "validation_bloquee"
        )
        contexte["page"] = (
            Paginator(qs.order_by("-eligible_le", "-id"), 20).get_page(request.GET.get("page"))
            if contexte["detail"]
            else None
        )
    return _page(request, "affiliation/commissions.html", contexte)


@affilie_requis
@require_http_methods(["GET"])
def aide(request):
    return _page(
        request,
        "affiliation/aide.html",
        {
            "affilie": request.affilie,
            "rubrique": "assistance",
            "capture_active": attribution.capture_active(),
            "fenetre": attribution.fenetre_effective_libelle(),
            "simulation_visible": tableau.simulation_visible(),
        },
    )


# --- LOT 05 (R-53) : récupération du compte et vérifications (canaux SIMULÉS, réponses uniformes) -------------


@never_cache
@require_http_methods(["GET", "POST"])
def mot_de_passe_oublie(request):
    form = EmailRecuperationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        recuperation.demander_reinitialisation(form.cleaned_data["email"], _reseau(request), request.build_absolute_uri)
        messages.info(
            request,
            _(
                "Si un compte affilié correspond à cette adresse, un lien de réinitialisation valable une heure lui "
                "a été adressé. Aucun canal réel n'est encore branché : en cas de besoin, écrivez à l'équipe."
            ),
        )
        return redirect("affilie_connexion")
    from django.conf import settings

    canal = settings.NEVARYS_AFFILIE_CANAL == "simule"
    return _page(
        request,
        "affiliation/mot_de_passe_oublie.html",
        {"form": form, "canal": canal},
        200 if request.method == "GET" else 400,
    )


JETON_NEUTRE = "saisie"  # LOT 06 (M-2) : l'URL visible ne porte plus jamais le jeton
CLE_JETON_RESET = "affilie_jeton_reset"
CLE_JETON_VERIF = "affilie_jeton_verif"


def _jeton_vers_session(request, jeton, cle, nom_url):
    """Le jeton reçu par e-mail est rangé en session puis l'adresse est NETTOYÉE (redirection) : il n'apparaît ni dans
    l'historique du navigateur, ni dans les journaux d'accès au-delà de la première requête, ni dans le Referer."""
    if jeton != JETON_NEUTRE:
        request.session[cle] = jeton[:80]
        return redirect(nom_url, jeton=JETON_NEUTRE)
    return None


@never_cache
@sensitive_post_parameters("nouveau", "confirmation")
@require_http_methods(["GET", "POST"])
def reinitialiser(request, jeton):
    nettoyage = _jeton_vers_session(request, jeton, CLE_JETON_RESET, "affilie_reinitialiser")
    if nettoyage is not None:
        return nettoyage
    jeton = request.session.get(CLE_JETON_RESET, "")
    form = NouveauMotDePasseForm(request.POST or None)
    valide = bool(jeton) and recuperation.lien_valide(jeton, UsageDefi.REINITIALISATION)
    if request.method == "POST" and valide and form.is_valid():
        try:
            recuperation.reinitialiser(jeton, form.cleaned_data["nouveau"])
        except recuperation.DefiRefuse as refus:
            form.add_error("nouveau" if refus.code == "mot_de_passe" else None, refus.message)
        else:
            comptes.fermer_session(request)
            request.session.pop(CLE_JETON_RESET, None)
            messages.success(request, _("Mot de passe modifié. Toutes vos sessions ont été fermées : connectez-vous."))
            return redirect("affilie_connexion")
    statut = 200 if request.method == "GET" and valide else 400
    reponse = _page(request, "affiliation/reinitialiser.html", {"form": form, "valide": valide}, statut)
    return reponse


@never_cache
@require_http_methods(["GET", "POST"])
def verifier_email(request, jeton):
    """Confirmation par bouton (POST) : un aperçu automatique du lien par une messagerie ne consomme rien."""
    nettoyage = _jeton_vers_session(request, jeton, CLE_JETON_VERIF, "affilie_verifier_email")
    if nettoyage is not None:
        return nettoyage
    jeton = request.session.get(CLE_JETON_VERIF, "")
    valide = bool(jeton) and recuperation.lien_valide(jeton, UsageDefi.VERIFICATION_EMAIL)
    if request.method == "POST":
        try:
            recuperation.confirmer_email(jeton)
        except recuperation.DefiRefuse as refus:
            messages.error(request, refus.message)
        else:
            request.session.pop(CLE_JETON_VERIF, None)
            messages.success(request, _("Adresse e-mail confirmée (démonstration)."))
        return redirect("affilie_espace" if request.affilie else "affilie_connexion")
    return _page(request, "affiliation/verifier_email.html", {"valide": valide}, 200 if valide else 400)
