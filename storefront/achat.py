"""BEAUTY — achat invité : panier, livraison et paiement, suivi, SAV."""

import hashlib
import logging
import secrets

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from catalog.models import Variante, ZoneLivraison, marche_actif
from core import verrous
from core.pages import retour_panier
from core.reseau import ip_client
from customers import limitation
from giftcards import services as cartes
from operations.outbox import mettre_en_file
from orders import apres_vente
from orders import services as commandes
from orders.models import Commande, DemandeSAV, Politique, StatutPaiement, TypeSAV
from orders.session import memoriser_commande
from payments import services as paiements
from payments.fournisseurs import simule
from payments.models import PaiementSimule, StatutTentative, TentativePaiement
from promotions import services as promos
from reviews import services as avis_services

from .views import _contexte

journal = logging.getLogger("nevarys.achat")
STATUT_PUBLIC = {
    "en_attente": "pending",
    "paye": "paid",
    "echoue": "failed",
    "expire": "expired",
    "a_verifier": "review",
}
LIVRAISON_PUBLIQUE = {
    "a_preparer": "preparing",
    "en_preparation": "preparing",
    "expediee": "shipped",
    "livree": "delivered",
    "retournee": "returned",  # LOT 04 (R-49) : colis revenu au dépôt ; ni remboursement ni paiement
}


def _evaluer_promotions(request, lignes, email=""):
    """Promotions du panier : remises automatiques et code saisi (le serveur reste seul juge)."""
    vendables = [{"variante": lg["variante"], "total": lg["total"]} for lg in lignes if lg["vendable"]]
    return promos.evaluer(vendables, request.session.get("code_promo", ""), email)


def _evaluer_carte(request, a_payer):
    """Carte cadeau saisie au panier : (carte, montant applicable, erreur). N'écrit rien."""
    code = request.session.get("carte_cadeau", "")
    if not code:
        return None, 0, ""
    return cartes.evaluer(code, a_payer)


def _commande_en_cours(request):
    ids = request.session.get("commandes", [])
    return (
        Commande.objects.filter(pk__in=ids, statut_paiement__in=["en_attente", "a_verifier"]).first() if ids else None
    )


# --- Panier -----------------------------------------------------------------


@never_cache
@require_GET
def panier(request):
    marche = marche_actif()
    lignes = commandes.lignes_du_panier(commandes.panier_de_session(request.session), marche)
    sous_total = sum(lg["total"] for lg in lignes if lg["vendable"])
    bloquant = any(not lg["vendable"] or lg["disponible"] < lg["quantite"] for lg in lignes)
    evaluation = _evaluer_promotions(request, lignes)
    carte_panier, carte_montant, carte_erreur = _evaluer_carte(request, sous_total - evaluation.remise)
    fenetre = request.GET.get("fenetre") == "1"  # même contenu, sans la page autour (tiroir du panier)
    return render(
        request,
        "storefront/achat/_sac.html" if fenetre else "storefront/achat/panier.html",
        {
            **_contexte(request),
            "lignes": lignes,
            "sous_total": sous_total,
            "evaluation": evaluation,
            "remise": evaluation.remise,
            "sous_total_net": sous_total - evaluation.remise,
            "code_promo": request.session.get("code_promo", ""),
            "carte": carte_panier,
            "carte_montant": carte_montant,
            "carte_erreur": carte_erreur,
            "code_carte": request.session.get("carte_cadeau", ""),
            "bloquant": bloquant,
            "noindex": True,
            "en_cours": _commande_en_cours(request),
            "frais_min": min((z.frais for z in ZoneLivraison.objects.livrables(marche)), default=None)
            if marche
            else None,
        },
    )


def _page_produit(produit):
    """Adresse de la fiche : coffrets et Box ont leurs propres pages."""
    if produit.nature == "coffret":
        return reverse("coffret", args=[produit.slug])
    if produit.nature == "box":
        return reverse("box_detail", args=[produit.slug])
    return reverse("produit", args=[produit.slug])


def _quantite_demandee(request, variante):
    """Quantité saisie, ramenée entre 1 et le stock disponible (le panier et la commande revérifient)."""
    try:
        voulue = int(request.POST.get("quantite", 1))
    except ValueError:
        voulue = 1
    return max(1, min(voulue, commandes.QUANTITE_MAX, variante.disponible))


@require_POST
def panier_ajouter(request):
    marche = marche_actif()
    variante = (
        Variante.objects.filter(sku=request.POST.get("sku", "").upper(), actif=True).select_related("produit").first()
    )
    if variante is None or variante.produit.statut != "publie" or not variante.prix.filter(marche=marche).exists():
        raise Http404
    if variante.disponible < 1:
        messages.error(request, _("Cet article est en rupture de stock."))
        if request.POST.get("fenetre") == "1":
            return retour_panier(request)
        return redirect("produit", slug=variante.produit.slug)
    selection = [x for x in request.POST.getlist("selection") if x][:20]
    personnalisation = {
        "message": request.POST.get("message_cadeau", ""),
        "destinataire": request.POST.get("destinataire", ""),
    }
    try:
        if selection or variante.composants.exists():
            commandes.besoins_de(variante, 1, selection)  # sélection valide pour cet article, sinon refus explicite
    except commandes.CommandeRefusee as refus:
        messages.error(request, refus.message)
        return redirect(_page_produit(variante.produit))
    commandes.ajouter_au_panier(
        commandes.panier_de_session(request.session, creer=True),
        variante,
        quantite=_quantite_demandee(request, variante),
        selection=selection,
        personnalisation=personnalisation,
    )
    messages.success(request, _("%(p)s ajouté au panier.") % {"p": variante.produit.nom})
    return redirect("commande") if request.POST.get("suite") == "commande" else retour_panier(request)


@require_POST
def panier_modifier(request):
    panier_obj = commandes.panier_de_session(request.session)
    if panier_obj is not None:
        ligne = panier_obj.lignes.filter(variante__sku=request.POST.get("sku", "").upper()).first()
        if ligne is not None:
            action = request.POST.get("action")
            if action == "retirer" or (action == "moins" and ligne.quantite <= 1):
                ligne.delete()
            else:
                ligne.quantite = max(1, min(commandes.QUANTITE_MAX, ligne.quantite + (1 if action == "plus" else -1)))
                ligne.save(update_fields=["quantite"])
    return retour_panier(request)


# --- Livraison et paiement --------------------------------------------------------


class CommandeForm(forms.Form):
    zone = forms.ChoiceField(label=_l("Ville de livraison"), widget=forms.RadioSelect)
    quartier = forms.CharField(label=_l("Quartier"), max_length=80)
    repere = forms.CharField(
        label=_l("Repère de livraison"),
        max_length=96,
        required=False,
        help_text=_l("Aide le livreur à trouver l’adresse."),
    )
    nom = forms.CharField(label=_l("Nom complet"), max_length=96)
    telephone = forms.CharField(
        label=_l("Téléphone de livraison"),
        max_length=20,
        help_text=_l("Numéro camerounais. Il peut différer du compte Mobile Money débité."),
    )
    email = forms.EmailField(
        label=_l("E-mail pour le reçu"),
        max_length=120,
        help_text=_l("Reçu et lien de suivi. Aucune prospection sans votre accord."),
    )
    operateur = forms.ChoiceField(
        label=_l("Opérateur Mobile Money"),
        widget=forms.RadioSelect,
        choices=[("mtn", "MTN MoMo"), ("orange", "Orange Money")],
    )
    cgv = forms.BooleanField(
        label=_l("J’accepte les conditions de vente et la politique de retours."),
        error_messages={"required": _l("Acceptez les conditions de vente pour continuer.")},
    )
    total_attendu = forms.IntegerField(widget=forms.HiddenInput, required=False)

    def __init__(self, *args, zones=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["zone"].choices = [(z.slug, z.libelle) for z in zones]
        attributs = {"nom": "name", "telephone": "tel-national", "email": "email", "repere": "off"}
        for nom, champ in self.fields.items():
            if not isinstance(champ.widget, (forms.RadioSelect, forms.CheckboxInput, forms.HiddenInput)):
                champ.widget.attrs.setdefault("class", "saisie")
            if nom in attributs:
                champ.widget.attrs["autocomplete"] = attributs[nom]
        self.fields["telephone"].widget.attrs.update({"inputmode": "tel"})


def _valeurs_initiales(client, adresses_client, adresse_id):
    """Préremplit la livraison depuis le compte : adresse choisie (?adresse=), sinon adresse par défaut."""
    if client is None:
        return {}
    initial = {
        "nom": client.nom_affiche if (client.prenom or client.nom) else "",
        "telephone": client.telephone,
        "email": client.email,
    }
    choisie = None
    if adresse_id and adresse_id.isdigit():
        choisie = next((a for a in adresses_client if a.pk == int(adresse_id)), None)
    choisie = choisie or next((a for a in adresses_client if a.par_defaut), None)
    if choisie is not None:
        initial.update(
            nom=choisie.nom_complet,
            telephone=choisie.telephone,
            zone=choisie.zone.slug,
            quartier=choisie.quartier,
            repere=choisie.repere,
        )
    return initial


@never_cache
@require_http_methods(["GET", "POST"])
def commande(request):
    # V03-04 : toute réservation métier non validée (erreur, refus, exception) est libérée à la sortie.
    try:
        reponse = _commande(request)
    except Exception:
        limitation.liberer(request)
        raise
    limitation.liberer(request)
    return reponse


def _cle_envoi(request):
    """Clé d'idempotence du formulaire web, propre à la session : un renvoi ramène à la commande déjà créée."""
    saisie = request.POST.get("cle_envoi", "") if request.method == "POST" else ""
    if not 8 <= len(saisie) <= 64 or not request.session.session_key:
        return None
    return "web-" + hashlib.sha256(f"{request.session.session_key}|{saisie}".encode()).hexdigest()


def _reprendre_commande(request, commande):
    """Renvoi du même formulaire : même destination que le premier envoi, rien n'est recréé."""
    request.session.pop("code_promo", None)
    request.session.pop("carte_cadeau", None)
    memoriser_commande(request, commande)
    tentative = paiements.tentative_active(commande)
    if tentative is not None and tentative.url_paiement and tentative.statut == "en_attente":
        return redirect(tentative.url_paiement)
    return redirect("suivi", jeton=commandes.jeton_de(commande))


def _commande(request):
    cle = _cle_envoi(request)
    if cle is None:
        return _passer_commande(request, None)
    # E02-K K05 : double clic ou renvoi ; le second envoi attend la fin du premier et mène à la même commande.
    try:
        with verrous.une_demande_a_la_fois("commande-web", cle):
            deja = Commande.objects.filter(cle_idempotence=cle).first()
            if deja is not None:
                return _reprendre_commande(request, deja)
            return _passer_commande(request, cle)
    except verrous.DemandeEnCours:
        return limitation.reponse_indisponible(request, html=True)


def _passer_commande(request, cle):
    if request.method == "POST":  # E02-A A02 : seule la soumission de commande est comptée (affichage libre)
        # Tentative : adresse (toute soumission). Métier : session, vérifiée ici et consommée après création seulement.
        metier = []
        if request.session.session_key:
            metier = [
                (
                    "session",
                    limitation.pseudonyme(request.session.session_key),
                    settings.NEVARYS_DEBIT["commande"]["session"],
                )
            ]
        refus = limitation.verifier(request, "commande", metier=metier, html=True)
        if refus is not None:
            return refus
    marche = marche_actif()
    panier_obj = commandes.panier_de_session(request.session)
    lignes = commandes.lignes_du_panier(panier_obj, marche)
    if not lignes:
        return redirect("panier")
    if any(not lg["vendable"] or lg["disponible"] < lg["quantite"] for lg in lignes):
        messages.error(request, _("Vérifiez la disponibilité des articles de votre panier."))
        return redirect("panier")
    zones = list(ZoneLivraison.objects.livrables(marche))
    sous_total = sum(lg["total"] for lg in lignes)
    client = getattr(request, "client", None)
    adresses_client = list(client.adresses.select_related("zone")) if client else []
    email_promo = (request.POST.get("email") or (client.email if client else "")).strip().lower()
    evaluation = _evaluer_promotions(request, lignes, email_promo)
    sous_total_net = sous_total - evaluation.remise
    form = CommandeForm(
        request.POST or None,
        zones=zones,
        initial=_valeurs_initiales(client, adresses_client, request.GET.get("adresse")),
    )
    zone_choisie = next(
        (z for z in zones if z.slug == (request.POST.get("zone") or form.initial.get("zone") or "")), None
    )
    frais_carte = zone_choisie.frais if zone_choisie else 0
    carte_panier, carte_montant, carte_erreur = _evaluer_carte(request, sous_total_net + frais_carte)
    avis_prix = None
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        coordonnees = commandes.Coordonnees(d["nom"], d["telephone"], d["email"], d["zone"], d["quartier"], d["repere"])
        demandes = [
            commandes.LigneDemandee(
                lg["variante"].sku, lg["quantite"], lg["prix"], tuple(lg["selection"]), lg["personnalisation"]
            )
            for lg in lignes
        ]
        try:
            nouvelle = commandes.creer_commande(
                marche,
                demandes,
                coordonnees,
                d["operateur"],
                "web",
                fournisseur=settings.NEVARYS_PAIEMENT_ADAPTATEUR,
                total_attendu=d["total_attendu"],
                code_promo=request.session.get("code_promo", ""),
                code_carte=request.session.get("carte_cadeau", ""),
                cgv=d["cgv"],
                cle_idempotence=cle,
            )
            limitation.valider(request)  # quota métier définitif : la commande vient d'être créée
        except commandes.CommandeRefusee as refus:
            if refus.code == "stock":
                messages.error(request, refus.message)
                return redirect("panier")
            if refus.code == "promo":
                request.session.pop("code_promo", None)  # code devenu invalide : retiré, le client est prévenu
                messages.error(request, refus.message)
                return redirect("commande")
            if refus.code == "carte":
                request.session.pop("carte_cadeau", None)  # carte devenue inutilisable : retirée, le client est prévenu
                messages.error(request, refus.message)
                return redirect("commande")
            if refus.code == "prix":
                avis_prix = refus.message
            for champ, message in refus.champs.items():
                if champ in form.fields:
                    form.add_error(champ, message)
                else:
                    form.add_error(None, message)
        else:
            if client is not None:
                Commande.objects.filter(pk=nouvelle.pk, client__isnull=True).update(client=client)
            panier_obj.lignes.all().delete()
            request.session.pop("code_promo", None)
            request.session.pop("carte_cadeau", None)
            memoriser_commande(request, nouvelle)
            from affiliation import attribution

            attribution.attribuer_depuis_session(request, commande=nouvelle)  # LOT 04 : ne lève jamais
            a_payer = paiements.tentative_active(nouvelle) or nouvelle.tentatives.first()
            if a_payer is None:  # intégralement réglée par carte cadeau
                return redirect("suivi", jeton=commandes.jeton_de(nouvelle))
            tentative = paiements.initier(a_payer)
            if tentative.url_paiement and tentative.statut == "en_attente":
                return redirect(tentative.url_paiement)
            return redirect("suivi", jeton=commandes.jeton_de(nouvelle))
    frais = zone_choisie.frais if zone_choisie else None
    return render(
        request,
        "storefront/achat/commande.html",
        {
            **_contexte(request),
            "cle_envoi": secrets.token_urlsafe(18),
            "form": form,
            "lignes": lignes,
            "zones": zones,
            "zone_choisie": zone_choisie,
            "sous_total": sous_total,
            "frais": frais,
            "total": max(0, sous_total_net + (frais or 0) - carte_montant),
            "carte": carte_panier,
            "carte_montant": carte_montant,
            "carte_erreur": carte_erreur,
            "carte_solde": carte_panier.solde if carte_panier and not carte_erreur else 0,
            "remise": evaluation.remise,
            "evaluation": evaluation,
            "sous_total_net": sous_total_net,
            "avis_prix": avis_prix,
            "simulation": settings.NEVARYS_PAIEMENT_ADAPTATEUR == "simule",
            "noindex": True,
            "quartier_saisi": request.POST.get("quartier", "") or form.initial.get("quartier", ""),
            "adresses_client": adresses_client,
            "client": client,
        },
    )


# --- Retour du prestataire : vérification serveur, jamais confirmation -------------------


@never_cache
@require_GET
def retour_paiement(request):
    reference = (request.GET.get("reference") or request.GET.get("trxref") or "")[:40]
    tentative = TentativePaiement.objects.filter(reference_marchande=reference).select_related("commande").first()
    if tentative is None:
        tentative = (
            TentativePaiement.objects.filter(reference_fournisseur=reference).select_related("commande").first()
            if reference
            else None
        )
    if tentative is not None:
        paiements.verifier(tentative)  # relit le statut ; le paramètre d'URL n'est jamais cru
        if str(tentative.commande_id) in request.session.get("commandes", []):
            return redirect("suivi", jeton=commandes.jeton_de(tentative.commande))
    application = tentative is not None and tentative.commande.canal == "app"
    return render(
        request, "storefront/achat/retour.html", {**_contexte(request), "noindex": True, "application": application}
    )


# --- Suivi invité -------------------------------------------------------------


def _commande_ou_404(jeton):
    commande_obj = commandes.commande_par_jeton(jeton)
    if commande_obj is None:
        raise Http404
    return commande_obj


def _peut_verifier(commande_obj, secondes):
    t = paiements.tentative_active(commande_obj)
    return t is not None and (t.verifie_le is None or (timezone.now() - t.verifie_le).total_seconds() >= secondes)


@never_cache
@require_http_methods(["GET", "POST"])
def suivi(request, jeton):
    commande_obj = _commande_ou_404(jeton)
    memoriser_commande(request, commande_obj)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "actualiser" and _peut_verifier(commande_obj, 5):
            paiements.verifier(paiements.tentative_active(commande_obj))
        elif action == "rouvrir":
            t = paiements.tentative_active(commande_obj)
            if t and t.url_paiement and commande_obj.statut_paiement == StatutPaiement.EN_ATTENTE:
                return redirect(t.url_paiement)
        elif action == "panier" and commande_obj.statut_paiement in (StatutPaiement.ECHOUE, StatutPaiement.EXPIRE):
            commandes.restaurer_panier(request.session, commande_obj)
            return redirect("panier")
        return redirect("suivi", jeton=jeton)
    commande_obj.refresh_from_db()
    t = paiements.tentative_active(commande_obj)
    derniere = t or commande_obj.tentatives.order_by("-cree_le", "-pk").first()
    reponse = render(
        request,
        "storefront/achat/suivi.html",
        {
            **_contexte(request),
            "commande": commande_obj,
            "jeton": jeton,
            "tentative": t,
            "paiement_annule": bool(
                derniere
                and derniere.statut == StatutTentative.ANNULEE
                and commande_obj.statut_paiement != StatutPaiement.PAYE
            ),
            "statut": STATUT_PUBLIC[commande_obj.statut_paiement],
            "livraison": LIVRAISON_PUBLIQUE.get(commande_obj.statut_logistique),
            "lignes": commande_obj.lignes.all(),
            "cartes": list(commande_obj.cartes_vendues.filter(statut="active")) if commande_obj.numerique else [],
            "etat_lignes": avis_services.etat_des_lignes(commande_obj),
            "peut_annuler": apres_vente.peut_annuler(commande_obj)[0],
            "peut_retour": apres_vente.retour_possible(commande_obj)[0],
            "remboursement_du": apres_vente.remboursement_du(commande_obj),
            "remboursements": commande_obj.remboursements.all(),
            "demandes": commande_obj.demandes_sav.all(),
            "evenements": commande_obj.evenements.all(),
            "noindex": True,
            "operateur": commande_obj.get_operateur_display(),
            "lien": settings.NEVARYS_BEAUTY_URL + reverse("suivi", args=[jeton]),
        },
    )
    # Referrer-Policy globale « same-origin » : le jeton n'est jamais transmis à un tiers.
    return reponse


@never_cache
@require_GET
def suivi_statut(request, jeton):
    """Interrogé par la page de suivi toutes les 10 s pendant l'attente."""
    commande_obj = _commande_ou_404(jeton)
    if commande_obj.statut_paiement == StatutPaiement.EN_ATTENTE and _peut_verifier(commande_obj, 15):
        paiements.verifier(paiements.tentative_active(commande_obj))
        commande_obj.refresh_from_db()
    return JsonResponse(
        {
            "statut": STATUT_PUBLIC[commande_obj.statut_paiement],
            "livraison": LIVRAISON_PUBLIQUE.get(commande_obj.statut_logistique),
        }
    )


@never_cache
@require_http_methods(["GET", "POST"])
def retrouver(request):
    erreur = None
    if request.method == "POST":
        cle = f"retrouver:{ip_client(request)}"
        essais = cache.get(cle, 0)
        if essais >= 5:
            erreur = _("Trop d’essais. Réessayez dans 15 minutes.")
        else:
            reference = request.POST.get("reference", "").strip().upper()[:16]
            telephone = commandes.telephone_e164(request.POST.get("telephone", ""))
            trouvee = Commande.objects.filter(reference=reference, telephone=telephone).first() if telephone else None
            if trouvee is not None:
                cache.delete(cle)
                return redirect("suivi", jeton=commandes.jeton_de(trouvee))
            cache.set(cle, essais + 1, 15 * 60)
            erreur = _("Aucune commande ne correspond à ces informations.")
    ids = request.session.get("commandes", [])
    recentes = Commande.objects.filter(pk__in=ids)[:3] if ids else []
    return render(
        request,
        "storefront/achat/retrouver.html",
        {
            **_contexte(request),
            "erreur": erreur,
            "noindex": True,
            "recentes": [(c, commandes.jeton_de(c)) for c in recentes],
        },
    )


# --- SAV et règles ----------------------------------------------------------------


class SAVForm(forms.Form):
    type = forms.ChoiceField(label=_l("Votre demande concerne"), choices=TypeSAV.choices, widget=forms.RadioSelect)
    message = forms.CharField(
        label=_l("Message"), max_length=2000, widget=forms.Textarea(attrs={"class": "saisie", "rows": 4})
    )


@never_cache
@require_http_methods(["GET", "POST"])
def sav(request, jeton):
    commande_obj = _commande_ou_404(jeton)
    form = SAVForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        articles = [
            {"sku": lg.sku, "quantite": lg.quantite}
            for lg in commande_obj.lignes.all()
            if request.POST.get(f"article-{lg.sku}")
        ]
        demande = DemandeSAV.objects.create(
            numero="SAV-" + "".join(secrets.choice(commandes.ALPHABET) for _ in range(6)),
            commande=commande_obj,
            type=form.cleaned_data["type"],
            message=form.cleaned_data["message"],
            articles=articles,
        )
        commandes.evenement(commande_obj, "sav_ouvert", _("Demande %(n)s reçue") % {"n": demande.numero})
        mettre_en_file(
            "accuse_sav", f"accuse_sav:{demande.pk}", commande_obj.email, commande=str(commande_obj.pk), sav=demande.pk
        )
        messages.success(
            request,
            _("Demande %(n)s enregistrée. Un accusé de réception vous est envoyé par e-mail.") % {"n": demande.numero},
        )
        return redirect("suivi", jeton=jeton)
    return render(
        request,
        "storefront/achat/sav.html",
        {
            **_contexte(request),
            "commande": commande_obj,
            "jeton": jeton,
            "form": form,
            "noindex": True,
            "lignes": commande_obj.lignes.all(),
            "politiques": _politiques(),
        },
    )


def _politiques():
    marche = marche_actif()
    return list(Politique.objects.filter(marche=marche).order_by("type")) if marche else []


@require_GET
def aide(request):
    return render(
        request,
        "storefront/achat/aide.html",
        {
            **_contexte(request),
            "politiques": _politiques(),
            "zones": ZoneLivraison.objects.livrables(marche_actif()) if marche_actif() else [],
        },
    )


# --- Prestataire simulé (recette, hors production) ------------------------------------


def _simulation_active():
    return settings.NEVARYS_PAIEMENT_ADAPTATEUR == "simule" and settings.NEVARYS_ENV != "production"


@never_cache
@require_http_methods(["GET", "POST"])
def paiement_simule(request, reference):
    if not _simulation_active():
        raise Http404
    paiement = get_object_or_404(PaiementSimule, reference_fournisseur=reference)
    if request.method == "POST" and paiement.statut == "pending":
        action = request.POST.get("action")
        statut = {
            "autoriser": "complete",
            "sans_notification": "complete",
            "rejouer": "complete",
            "montant": "complete",
            "refuser": "failed",
            "annuler": "canceled",
        }.get(action)
        if statut:
            if action == "montant":
                paiement.montant_rapporte = paiement.montant - 1
            paiement.statut = statut
            paiement.save()
            if action != "sans_notification":
                corps, signature = simule.notification(paiement, f"payment.{statut}")
                for _i in range(2 if action == "rejouer" else 1):
                    paiements.traiter_notification("simule", corps, {"X-Notch-Signature": signature})
        return redirect(f"{reverse('retour_paiement')}?reference={paiement.reference_marchande}")
    tentative = TentativePaiement.objects.filter(reference_marchande=paiement.reference_marchande).first()
    return render(
        request,
        "storefront/achat/paiement_simule.html",
        {
            "paiement": paiement,
            "operateur": dict(mtn="MTN MoMo", orange="Orange Money").get(paiement.operateur),
            "commande": tentative.commande if tentative else None,
            "noindex": True,
        },
    )


# --- Notifications des prestataires ------------------------------------------------------


@csrf_exempt
@require_POST
def notification(request, fournisseur):
    if fournisseur not in ("notchpay", "simule") or (fournisseur == "simule" and not _simulation_active()):
        raise Http404
    code, resultat = paiements.traiter_notification(fournisseur, request.body, request.headers)
    journal.info("notification %s : %s", fournisseur, resultat)  # aucune donnée personnelle
    return HttpResponse(status=code)
