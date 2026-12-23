"""BEAUTY — parcours client de réservation (sans compte, sans panier, sans paiement).

Sécurité des liens de suivi :
- le jeton (32 octets CSPRNG) n'apparaît que dans l'URL d'entrée `/reservation/suivi/<jeton>/` ; cette URL
  vérifie le jeton, le garde en session (base de données côté serveur) puis redirige (303) vers
  `/reservation/suivi/`, une page sans secret dans l'URL ;
- l'URL d'entrée répond avec `Referrer-Policy: no-referrer` et `Cache-Control: no-store` ; les pages
  de suivi et de confirmation avec `no-store`. La page de suivi garde la politique du site
  (`same-origin`) : un `no-referrer` sur une page portant un formulaire ferait envoyer `Origin: null`
  et casserait la protection CSRF (voir storefront/tests/test_achat.py) ;
- aucune donnée personnelle dans les URL ; l'annulation en ligne n'est possible que depuis l'appareil
  d'origine (cookie HttpOnly dédié, comparé par HMAC) ; ailleurs, le client est orienté vers l'équipe.
"""

import secrets

from django import forms
from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from catalog.models import Variante
from core.pages import contexte_page
from core.reseau import ip_client

from . import securite
from . import services as rs
from .models import Origine, ParametresReservation, PlageHoraire

SESSION_CONFIRMATION = "resa_confirmation"
SESSION_SUIVI = "resa_suivi"
DUREE_COOKIE_APPAREIL = 60 * 60 * 24 * 30
# Code HTTP par motif de refus du service (400 par défaut : saisie).
STATUTS_REFUS = {
    "limite": 429,
    "stock": 409,
    "saturation": 409,
    "prix": 409,
    "plafond": 409,
    "idempotence": 409,
    "occupe": 503,
}


class FormulaireDemande(forms.Form):
    quantite = forms.IntegerField(label=_("Quantité"), min_value=1, initial=1)
    prenom = forms.CharField(label=_("Prénom"), max_length=60)
    nom = forms.CharField(label=_("Nom"), max_length=60)
    telephone = forms.CharField(
        label=_("Téléphone"), max_length=20, help_text=_("Numéro camerounais, nous vous appelons pour confirmer.")
    )
    ville = forms.CharField(label=_("Ville"), max_length=80)
    quartier = forms.CharField(label=_("Quartier"), max_length=80)
    email = forms.CharField(
        label=_("E-mail"), max_length=120, required=False, help_text=_("Facultatif : pour recevoir un accusé.")
    )
    cle = forms.CharField(widget=forms.HiddenInput, max_length=64)
    prix = forms.IntegerField(widget=forms.HiddenInput, required=False)
    # Promotions affichées au client (DEC-297) : un changement entre l'affichage et l'envoi est refusé (409).
    promos = forms.CharField(widget=forms.HiddenInput, required=False, max_length=200)


def _entetes_secrets(reponse, referrer=False):
    reponse["Cache-Control"] = "no-store"
    if referrer:
        reponse["Referrer-Policy"] = "no-referrer"
    return reponse


def _parametres_ou_404():
    parametres = ParametresReservation.courant()
    if not parametres.mode_actif or not securite.configuration_complete():
        raise Http404  # parcours désactivé : la route se comporte comme absente (retour arrière sans trace)
    return parametres


def _contact(parametres, reference=""):
    """Contacts affichés UNIQUEMENT s'ils sont configurés en base. WhatsApp : lien de contact manuel."""
    whatsapp = "".join(c for c in parametres.whatsapp_contact if c.isdigit())
    texte = f"?text=Demande%20{reference}" if reference else ""
    return {
        "telephone_contact": parametres.telephone_contact,
        "whatsapp_url": f"https://wa.me/{whatsapp}{texte}" if whatsapp else "",
        "horaires": list(PlageHoraire.objects.order_by("jour", "ouverture")),
        "message_horaires": parametres.message_horaires,
    }


LIBELLES_CLIENT = {  # les notes internes de l'équipe (détail des rappels) ne sont jamais montrées au client
    "creee": _("Demande reçue"),
    "rappel": _("Appel de notre équipe"),
    "confirmee": _("Demande confirmée"),
    "annulee": _("Demande annulée"),
    "expiree": _("Délai écoulé : article remis en vente"),
    "convertie": _("Commande créée"),
}


def _chronologie(demande):
    return [
        {"libelle": LIBELLES_CLIENT[e.type], "le": e.cree_le}
        for e in demande.evenements.order_by("cree_le")
        if e.type in LIBELLES_CLIENT
    ]


def _telephone_masque(telephone):
    """+237699000111 → « +237 6•• •• •1 11 » : assez pour se reconnaître, pas pour divulguer."""
    if len(telephone) < 8:
        return "•••"
    local = telephone[-9:]
    return f"+237 {local[0]}•• •• •{local[-3]} {local[-2:]}"


def _secret_appareil(request):
    secret = request.COOKIES.get(securite.COOKIE_APPAREIL, "")
    return secret if securite.jeton_bien_forme(secret) else ""


@never_cache
@require_http_methods(["GET", "POST"])
def reserver(request, sku):
    parametres = _parametres_ou_404()
    variante = Variante.objects.select_related("produit").filter(sku=sku.upper()).first()
    # En POST, seul le service tranche (rejeu d'abord, puis stock en 409) : la dernière unité retenue par la
    # première requête d'un double envoi ne doit pas transformer le rejeu en 404.
    if variante is None or (request.method != "POST" and not rs.reservable(variante, parametres)):
        raise Http404
    produit = variante.produit
    try:
        prix = rs._variante_vendable(variante, rs.marche_principal(), parametres)
    except rs.DemandeRefusee as refus:
        raise Http404 from refus
    origine = Origine.LIEN_PRODUIT if request.GET.get("o") == "lien" else Origine.FICHE_PRODUIT
    secret = _secret_appareil(request) or securite.nouveau_secret_appareil()
    statut = 200
    offre = None
    if request.method == "POST":
        form = FormulaireDemande(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            try:
                resultat = rs.creer_demande(
                    rs.DonneesDemande(
                        sku=variante.sku,
                        quantite=d["quantite"],
                        prenom=d["prenom"],
                        nom=d["nom"],
                        telephone=d["telephone"],
                        ville=d["ville"],
                        quartier=d["quartier"],
                        email=d["email"],
                        prix_attendu=d["prix"],
                        promotions_attendues=d["promos"] if "promos" in request.POST else None,
                        origine=request.POST.get("origine")
                        if request.POST.get("origine") in Origine.values
                        else origine,
                    ),
                    cle_idempotence=d["cle"],
                    reseau=ip_client(request),  # adresse vue par le proxy approuvé ; IPv6 regroupée par /64
                    secret_appareil=secret,
                )
            except rs.DemandeRefusee as refus:
                for champ, message in (refus.champs or {}).items():
                    form.add_error(champ if champ in form.fields else None, message)
                if not refus.champs:
                    form.add_error(None, refus.message)
                if refus.code == "prix":
                    # Nouvelle offre affichée pour la quantité demandée : le renvoi vaut acceptation explicite.
                    offre = rs.offre_affichee(variante, prix, d["quantite"])
                    form.data = form.data.copy()
                    form.data["prix"] = prix
                    form.data["promos"] = offre["signature"]
                statut = STATUTS_REFUS.get(refus.code, 400)
            else:
                if resultat.jeton is None:  # rejeu d'une demande déjà terminée : la session n'est pas écrasée
                    form.add_error(
                        None,
                        _("Cette demande %(r)s est déjà terminée (%(e)s). Pour réserver à nouveau, rechargez la page.")
                        % {"r": resultat.demande.reference, "e": resultat.demande.get_etat_display()},
                    )
                    statut = 409
            if statut == 200 and request.method == "POST":
                from affiliation import attribution

                attribution.attribuer_depuis_session(request, demande=resultat.demande)  # ne lève jamais
                # Le jeton brut ne reste en session que jusqu'au premier affichage de la confirmation ;
                # le suivi ne garde que la clé du JetonSuivi (jamais le jeton en clair en base).
                request.session[SESSION_CONFIRMATION] = resultat.jeton
                trouve = rs.jeton_valide(resultat.jeton)
                request.session[SESSION_SUIVI] = trouve.pk if trouve else None
                reponse = redirect("resa_confirmee")
                reponse.status_code = 303
                reponse.set_cookie(
                    securite.COOKIE_APPAREIL,
                    secret,
                    max_age=DUREE_COOKIE_APPAREIL,
                    httponly=True,
                    secure=settings.SESSION_COOKIE_SECURE,
                    samesite="Lax",
                )
                return reponse
        else:
            statut = 400
    else:
        form = FormulaireDemande(
            initial={
                "cle": secrets.token_urlsafe(24),
                "prix": prix,
                "quantite": 1,
                "promos": rs.offre_affichee(variante, prix)["signature"],
            }
        )
    zones = rs.zones_desservies(rs.marche_principal())
    reponse = render(
        request,
        "reservations/reserver.html",
        {
            **contexte_page(request),
            "form": form,
            "variante": variante,
            "produit": produit,
            "prix": prix,
            "offre": offre or rs.offre_affichee(variante, prix),
            "origine": origine,
            "zones": zones,
            "parametres": parametres,
            "detention_heures": parametres.detention_minutes // 60,
            "detention_minutes": parametres.detention_minutes % 60,
            **_contact(parametres),
        },
        status=statut,
    )
    return reponse


def _demande_suivie(request):
    return rs.demande_par_jeton_id(request.session.get(SESSION_SUIVI))


@never_cache
def confirmee(request):
    """Affiche une seule fois le lien privé, puis retire le jeton brut de la session (appareil partagé)."""
    jeton = request.session.pop(SESSION_CONFIRMATION, "")
    demande = rs.demande_par_jeton(jeton) if jeton else None
    if demande is None:
        return redirect("resa_suivi_page")
    parametres = ParametresReservation.courant()
    reponse = render(
        request,
        "reservations/confirmee.html",
        {
            **contexte_page(request),
            "demande": demande,
            "ligne": demande.lignes.first(),
            "lien_suivi": request.build_absolute_uri(reverse("resa_suivi", args=[jeton])),
            "telephone_masque": _telephone_masque(demande.telephone),
            **_contact(parametres, demande.reference),
        },
    )
    return _entetes_secrets(reponse)


@never_cache
def suivi_entree(request, jeton):
    """URL d'entrée portant le jeton : vérifie, mémorise en session, redirige vers une page sans secret."""
    demande = rs.demande_par_jeton(jeton)
    if demande is None:
        reponse = render(request, "reservations/lien_invalide.html", contexte_page(request), status=404)
        return _entetes_secrets(reponse, referrer=True)
    trouve = rs.jeton_valide(jeton)
    request.session[SESSION_SUIVI] = trouve.pk if trouve else None
    reponse = redirect("resa_suivi_page")
    reponse.status_code = 303
    return _entetes_secrets(reponse, referrer=True)


@never_cache
def suivi(request):
    demande = _demande_suivie(request)
    if demande is None:
        request.session.pop(SESSION_SUIVI, None)
        reponse = render(request, "reservations/lien_invalide.html", contexte_page(request), status=404)
        return _entetes_secrets(reponse)
    parametres = ParametresReservation.courant()
    reponse = render(
        request,
        "reservations/suivi.html",
        {
            **contexte_page(request),
            "demande": demande,
            "ligne": demande.lignes.first(),
            "evenements": _chronologie(demande),
            "telephone_masque": _telephone_masque(demande.telephone),
            "appareil_d_origine": rs.appareil_d_origine(demande, _secret_appareil(request)),
            **_contact(parametres, demande.reference),
        },
    )
    return _entetes_secrets(reponse)


@never_cache
@require_POST
def annuler(request):
    demande = _demande_suivie(request)
    if demande is None:
        raise Http404
    if not rs.appareil_d_origine(demande, _secret_appareil(request)):
        messages.error(request, _("L'annulation en ligne se fait depuis le téléphone qui a envoyé la demande."))
        return redirect("resa_suivi_page")
    try:
        _d, fait = rs.annuler(demande.pk, motif="", par_client=True)
    except rs.DemandeRefusee as refus:
        messages.error(request, refus.message)
    else:
        if fait:
            messages.success(request, _("Demande annulée. L'article est remis en vente."))
    reponse = redirect("resa_suivi_page")
    reponse.status_code = 303
    return reponse
