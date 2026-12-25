"""WORKSHOP — catalogue : rédiger, ajouter les variantes et les visuels,
prévisualiser, publier. Droits vérifiés côté serveur sur chaque vue."""

import csv
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Case, Count, F, Min, Prefetch, Q, Sum, When
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse, set_urlconf
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from catalog import publication, vitrine
from catalog.models import Categorie, Collection, ImageProduit, Prix, Produit, Statut, Variante, marche_actif
from catalog.vitrine import compositions_a_lire, variantes_vendues_qs
from media.services import publier_si_documente
from media.traitement import importer
from operations.models import AuditEvent, journaliser

from . import pilotage
from .apercu import liens_vers_beauty
from .formulaires import (
    CollectionForm,
    CollectionProduitsFormSet,
    DocumentationVisuelForm,
    NouveauProduitForm,
    NouvelleCollectionForm,
    ProduitForm,
    VisuelForm,
    formset_variantes,
)


def permission(*perms):
    def decorateur(vue):
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            if not all(request.user.has_perm(p) for p in perms):
                raise PermissionDenied
            return vue(request, *args, **kwargs)

        # Lisible par la matrice rôles × routes (accounts/tests/test_matrice_routes.py) ; cumul si décorateurs empilés.
        enveloppe.permissions_requises = tuple(perms) + getattr(vue, "permissions_requises", ())
        return enveloppe

    return decorateur


class FicheIncomplete(Exception):
    def __init__(self, manques):
        super().__init__(", ".join(manques))
        self.manques = manques


# --- Liste --------------------------------------------------------------


def _cellule_csv(valeur):
    """Neutralise l'injection de formules (=, +, -, @) à l'ouverture dans un tableur."""
    texte = "" if valeur is None else str(valeur)
    return "'" + texte if texte[:1] in ("=", "+", "-", "@", "\t", "\r") else texte


@require_GET
@permission("accounts.gerer_catalogue")
def exporter(request):
    """Export CSV du catalogue (une ligne par variante) : lecture seule, aucune donnée client."""
    marche = marche_actif()
    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = 'attachment; filename="catalogue-nevarys.csv"'
    reponse.write("\ufeff")  # BOM : accents corrects à l'ouverture dans Excel
    ecrivain = csv.writer(reponse, delimiter=";")
    ecrivain.writerow(
        [
            "slug",
            "produit",
            "categorie",
            "statut",
            "sku",
            "variante",
            "prix",
            "devise",
            "stock_physique",
            "stock_reserve",
            "disponible",
            "actif",
        ]
    )
    prix_du_marche = Prefetch("prix", Prix.objects.filter(marche=marche).order_by("pk"), to_attr="prix_lus")
    variantes = (
        Variante.objects.select_related("produit", "produit__categorie")
        .prefetch_related(prix_du_marche, compositions_a_lire())
        .order_by("produit__nom", "ordre", "sku")
    )
    for v in variantes:
        prix = v.prix_lus[0] if v.prix_lus else None
        ecrivain.writerow(
            [
                _cellule_csv(x)
                for x in (
                    v.produit.slug,
                    v.produit.nom,
                    v.produit.categorie.nom,
                    v.produit.statut,
                    v.sku,
                    v.libelle,
                    prix.montant if prix else "",
                    marche.devise if marche else "",
                    v.stock_physique,
                    v.stock_reserve,
                    v.disponible,
                    "oui" if v.actif else "non",
                )
            ]
        )
    return reponse


FILTRES_PRODUITS = ("statut", "categorie", "collection", "stock", "q")
PRODUITS_PAR_PAGE = 20


@require_GET
@permission("accounts.gerer_catalogue")
def produits(request):
    """Product Atelier (W03) : liste filtrable, santé du catalogue et aperçu d'une fiche."""
    marche = marche_actif()
    # « ?alerte=incomplet » : ancienne adresse du même filtre, toujours acceptée.
    statut = "incomplet" if request.GET.get("alerte") == "incomplet" else request.GET.get("statut", "")
    categorie, collection_ = request.GET.get("categorie", ""), request.GET.get("collection", "")
    recherche = request.GET.get("q", "").strip()[:80]
    actives = Q(variantes__actif=True)
    base = (
        Produit.objects.select_related("categorie", "marque", "famille_olfactive")
        .annotate(
            nb_variantes=Count("variantes", distinct=True),
            prix_min=Min("variantes__prix__montant", filter=Q(variantes__prix__marche=marche)),
        )
        .prefetch_related("images__media", "variantes__prix", "collections")
        .order_by(Case(When(statut=Statut.PUBLIE, then=0), When(statut=Statut.BROUILLON, then=1), default=2), "nom")
    )
    # Sommes sans jointure sur les prix : une variante vendue sur deux marchés compterait double.
    stocks = dict(
        Produit.objects.values("pk")
        .annotate(n=Sum(F("variantes__stock_physique") - F("variantes__stock_reserve"), filter=actives))
        .values_list("pk", "n")
    )
    qs = base
    if statut in Statut.values:
        qs = qs.filter(statut=statut)
    elif statut == "sans_image":
        qs = qs.filter(images__isnull=True)
    if categorie:
        qs = qs.filter(categorie__slug=categorie)
    if collection_:
        qs = qs.filter(collections__slug=collection_)
    if request.GET.get("stock") in ("faible", *pilotage.STOCK):
        qs = qs.filter(pk__in=pilotage.produits_en_alerte(request.GET["stock"]))
    if recherche:
        qs = qs.filter(Q(nom__icontains=recherche) | Q(variantes__sku__icontains=recherche)).distinct()
    suivis = [p for p in base if p.statut != Statut.ARCHIVE]
    donnees = publication.donnees_controles(suivis, marche)
    incomplets = {p.pk: m for p in suivis if (m := publication.manques(p, marche, donnees))}
    if statut == "incomplet":
        qs = qs.filter(pk__in=incomplets)
    page = Paginator(qs, PRODUITS_PAR_PAGE).get_page(request.GET.get("page"))
    lignes = [
        {
            "produit": p,
            "manques": len(incomplets.get(p.pk, ())),
            "stock": max(0, stocks.get(p.pk) or 0) if p.nature == "simple" else None,
            "etat": pilotage.STATUTS_PRODUIT[p.statut][0],
            "symbole": pilotage.STATUTS_PRODUIT[p.statut][1],
            "apercu": pilotage.adresse(request, (*FILTRES_PRODUITS, "page"), fiche=p.pk) + "#fiche-produit",
        }
        for p in page
    ]
    rang = next((i for i, x in enumerate(lignes) if str(x["produit"].pk) == request.GET.get("fiche")), 0)
    total = Produit.objects.count()
    options = [(v, t) for v, t in Statut.choices] + [
        ("incomplet", _("Fiches incomplètes")),
        ("sans_image", _("Sans image")),
    ]
    filtres = [
        pilotage.filtre(
            request,
            FILTRES_PRODUITS,
            "categorie",
            _("Catégorie"),
            "i-etiquette",
            Categorie.objects.values_list("slug", "nom"),
            _("Toutes"),
        ),
        pilotage.filtre(request, FILTRES_PRODUITS, "statut", _("Statut"), "e-valide", options, _("Tous")),
        pilotage.filtre(
            request,
            FILTRES_PRODUITS,
            "collection",
            _("Collection"),
            "e-calque",
            Collection.objects.exclude(statut=Statut.ARCHIVE).values_list("slug", "nom"),
            _("Toutes"),
        ),
        pilotage.filtre(
            request,
            FILTRES_PRODUITS,
            "stock",
            _("Stock"),
            "w-cube",
            [("faible", _("Stock faible")), ("bas", _("Sous le seuil")), ("rupture", _("Rupture"))],
            _("Tous"),
        ),
    ]
    return render(
        request,
        "workshop/catalogue/liste.html",
        {
            "actif": "catalogue",
            "kpis": pilotage.atelier_kpis(),
            "page": page,
            "lignes": lignes,
            "filtres": filtres,
            "conserves": [(c, request.GET.get(c)) for c in FILTRES_PRODUITS if c != "q" and request.GET.get(c)],
            "parametres": pilotage.adresse(request, FILTRES_PRODUITS)[1:],
            "recherche": recherche,
            "total": total,
            "marche": marche,
            "vitrines": pilotage.collections_en_vitrine(),
            "sante": pilotage.sante_catalogue(
                len(incomplets),
                Produit.objects.exclude(statut=Statut.ARCHIVE).filter(images__isnull=True).count(),
                Produit.objects.filter(pk__in=pilotage.produits_en_alerte("faible")).count(),
            ),
            "fiche": pilotage.fiche_apercu(lignes[rang]["produit"], marche) if lignes else None,
            "fiche_avant": lignes[rang - 1]["apercu"] if lignes and rang else "",
            "fiche_apres": lignes[rang + 1]["apercu"] if rang + 1 < len(lignes) else "",
            "peut_publier": request.user.has_perm("accounts.publier_catalogue"),
        },
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_catalogue")
def nouveau(request):
    form = NouveauProduitForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        produit = form.save()
        journaliser(AuditEvent.Action.PRODUIT_CREE, acteur=request.user, cible=produit)
        messages.success(request, _("Brouillon créé. Ajoutez les variantes et les visuels."))
        return redirect("workshop:produit", pk=produit.pk)
    return render(request, "workshop/catalogue/nouveau.html", {"actif": "catalogue", "form": form})


# --- Édition ------------------------------------------------------------


def _formulaires(request, produit, marche, donnees=None):
    peut_prix = request.user.has_perm("accounts.modifier_prix")
    Formset = formset_variantes()
    return (
        ProduitForm(donnees, instance=produit, marche=marche, prefix="fiche"),
        Formset(
            donnees,
            instance=produit,
            prefix="variantes",
            form_kwargs={
                "marche": marche,
                "peut_modifier_prix": peut_prix,
                "famille": produit.categorie.famille if produit.categorie_id else None,
            },
        ),
    )


def _enregistrer(request, produit, marche, form, formset):
    avant = {f: getattr(produit, f) for f in form.changed_data if f != "zones_autorisees"}
    form.save()
    changements_prix = []
    for vform in formset.forms:
        if not getattr(vform, "cleaned_data", None) or not (vform.has_changed() or vform.instance.pk):
            continue
        if not vform.instance.pk and not vform.cleaned_data.get("sku"):
            continue
        variante = vform.save(commit=False)
        variante.produit = produit
        variante.save()
        montant = vform.cleaned_data.get("montant")
        if "montant" in vform.changed_data and not vform.fields["montant"].disabled:
            ancien = Prix.objects.filter(variante=variante, marche=marche).first()
            if montant:
                Prix.objects.update_or_create(variante=variante, marche=marche, defaults={"montant": montant})
            elif ancien:
                ancien.delete()
            changements_prix.append((variante.sku, ancien.montant if ancien else None, montant))
    if produit.statut == Statut.PUBLIE and (absents := publication.manques(produit, marche)):
        raise FicheIncomplete(absents)
    if form.changed_data:
        journaliser(
            AuditEvent.Action.PRODUIT_MODIFIE,
            acteur=request.user,
            cible=produit,
            champs=sorted(form.changed_data),
            avant={k: str(v)[:80] for k, v in avant.items()},
        )
    for sku, ancien, nouveau in changements_prix:
        journaliser(
            AuditEvent.Action.PRIX_MODIFIE,
            acteur=request.user,
            cible=produit,
            sku=sku,
            avant=ancien,
            apres=nouveau,
            devise=marche.devise,
        )


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_catalogue")
def produit(request, pk):
    produit = get_object_or_404(Produit.objects.select_related("categorie"), pk=pk)
    marche = marche_actif()
    if request.method == "POST":
        form, formset = _formulaires(request, produit, marche, request.POST)
        if form.is_valid() and formset.is_valid():
            try:
                with transaction.atomic():
                    _enregistrer(request, produit, marche, form, formset)
            except FicheIncomplete as exc:
                produit.refresh_from_db()
                messages.error(
                    request,
                    _("Modification refusée : une fiche publiée doit rester complète. Manque : %(m)s.")
                    % {"m": ", ".join(exc.manques)},
                )
            else:
                messages.success(request, _("Fiche enregistrée."))
                return redirect("workshop:produit", pk=produit.pk)
    else:
        form, formset = _formulaires(request, produit, marche)
    return render(
        request,
        "workshop/catalogue/produit.html",
        {
            "actif": "catalogue",
            "produit": produit,
            "form": form,
            "formset": formset,
            "marche": marche,
            "controles": publication.controles(produit, marche),
            "visuel_form": VisuelForm(),
            "images": produit.images.select_related("media"),
            "journal": AuditEvent.objects.filter(cible_type="catalog.Produit", cible_id=str(produit.pk))[:12],
            "peut_publier": request.user.has_perm("accounts.publier_catalogue"),
            "peut_prix": request.user.has_perm("accounts.modifier_prix"),
        },
    )


@require_POST
@permission("accounts.gerer_catalogue")
def ajouter_visuel(request, pk):
    produit = get_object_or_404(Produit, pk=pk)
    form = VisuelForm(request.POST, request.FILES)
    if form.is_valid():
        fichier = form.cleaned_data["fichier"]
        try:
            media = importer(
                fichier.read(),
                fichier.name,
                alt=form.cleaned_data["alt"],
                source=form.cleaned_data["source"],
                droits=form.cleaned_data["droits"],
                est_demo=form.cleaned_data["est_demo"],
                auteur=request.user,
            )
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            ordre = (produit.images.aggregate(m=Min("ordre"))["m"] or 0) + produit.images.count()
            ImageProduit.objects.create(produit=produit, media=media, ordre=ordre)
            journaliser(AuditEvent.Action.MEDIA_AJOUTE, acteur=request.user, cible=produit, media=str(media.cle))
            if produit.statut == Statut.PUBLIE:
                publier_si_documente(media, request.user)
            messages.success(request, _("Visuel ajouté. Dérivés générés au format 4:5."))
    else:
        messages.error(request, " ".join(e for erreurs in form.errors.values() for e in erreurs))
    return redirect(reverse("workshop:produit", args=[produit.pk]) + "#visuels")


@require_POST
@permission("accounts.gerer_catalogue")
def modifier_visuel(request, pk, image_pk):
    produit = get_object_or_404(Produit, pk=pk)
    image = get_object_or_404(ImageProduit.objects.select_related("media"), pk=image_pk, produit=produit)
    if request.POST.get("action") == "retirer":
        restantes = produit.images.exclude(pk=image.pk)
        if produit.statut == Statut.PUBLIE and not any(i.media.publiable for i in restantes):
            messages.error(request, _("Une fiche publiée garde au moins un visuel documenté."))
        else:
            image.delete()
            messages.success(request, _("Visuel retiré de la fiche (le fichier reste dans la médiathèque)."))
    elif request.POST.get("action") == "principal":
        plus_petit = produit.images.aggregate(m=Min("ordre"))["m"] or 0
        image.ordre = max(0, plus_petit - 1) if plus_petit else 0
        produit.images.exclude(pk=image.pk).filter(ordre__lte=image.ordre).update(ordre=image.ordre + 1)
        image.save(update_fields=["ordre"])
        messages.success(request, _("Visuel principal mis à jour."))
    else:
        form = DocumentationVisuelForm(request.POST)
        if form.is_valid():
            media = image.media
            media.alt, media.droits = form.cleaned_data["alt"], form.cleaned_data["droits"]
            media.source = form.cleaned_data["source"] or media.source
            if produit.statut == Statut.PUBLIE and not media.publiable:
                messages.error(request, _("Un visuel d’une fiche publiée garde son texte alternatif et ses droits."))
            else:
                media.save(update_fields=["alt", "droits", "source"])
                journaliser(AuditEvent.Action.MEDIA_MODIFIE, acteur=request.user, cible=media)
                if produit.statut == Statut.PUBLIE:
                    publier_si_documente(media, request.user)
                messages.success(request, _("Visuel documenté."))
    return redirect(reverse("workshop:produit", args=[produit.pk]) + "#visuels")


# --- Aperçu et publication ----------------------------------------------


@require_GET
@permission("accounts.gerer_catalogue")
def apercu(request, pk):
    """Rendu du gabarit public, privé (WORKSHOP), même pour un brouillon."""
    produit = get_object_or_404(Produit.objects.select_related("categorie"), pk=pk)
    marche = marche_actif()
    variantes = list(variantes_vendues_qs(marche).filter(produit=produit)) if marche else []
    sku = request.GET.get("variante", "").upper()
    choisie = next((v for v in variantes if v.sku == sku), None) or next(
        (v for v in variantes if v.disponible), variantes[0] if variantes else None
    )
    set_urlconf("nevarys.urls_beauty")  # liens et images du gabarit public
    try:
        html = render_to_string(
            "storefront/_fiche.html",
            {
                "produit": produit,
                "variantes": variantes,
                "choisie": choisie,
                "marche": marche,
                "images": [i.media for i in produit.images.select_related("media")],
                "zones": vitrine.zones(marche, produit),
                "apercu": True,
                "action_variante": request.path,
                "noindex": True,
            },
            request=request,
        )
    finally:
        set_urlconf(request.urlconf)
    return render(
        request,
        "workshop/catalogue/apercu.html",
        {
            "actif": "catalogue",
            "produit": produit,
            "contenu": liens_vers_beauty(html),
            "manques": publication.manques(produit, marche),
            "sans_variante": not variantes,
        },
    )


@require_POST
@permission("accounts.gerer_catalogue", "accounts.publier_catalogue")
def publier(request, pk):
    produit = get_object_or_404(Produit, pk=pk)
    try:
        publication.publier(produit, request.user)
    except publication.PublicationRefusee as exc:
        messages.error(request, _("Publication refusée. Manque : %(m)s.") % {"m": ", ".join(exc.manques)})
    else:
        messages.success(request, _("Fiche publiée sur BEAUTY. Action tracée dans l’historique."))
    return redirect("workshop:produit", pk=produit.pk)


@require_POST
@permission("accounts.gerer_catalogue", "accounts.publier_catalogue")
def changer_statut(request, pk):
    produit = get_object_or_404(Produit, pk=pk)
    if request.POST.get("statut") == Statut.ARCHIVE:
        publication.archiver(produit, request.user)
        messages.success(request, _("Fiche archivée : retirée de BEAUTY et de l’application."))
    elif request.POST.get("statut") == Statut.BROUILLON:
        publication.repasser_en_brouillon(produit, request.user)
        messages.success(request, _("Fiche repassée en brouillon : retirée de BEAUTY."))
    return redirect("workshop:produit", pk=produit.pk)


# --- Collections ----------------------------------------------------------


@require_GET
@permission("accounts.gerer_catalogue")
def collections(request):
    return render(
        request,
        "workshop/catalogue/collections.html",
        {
            "actif": "collections",
            "collections": Collection.objects.annotate(nb=Count("produits")).select_related("visuel"),
        },
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_catalogue")
def nouvelle_collection(request):
    """Brouillon de collection : invisible sur BEAUTY jusqu'à sa publication."""
    form = NouvelleCollectionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        journaliser(AuditEvent.Action.COLLECTION_CREEE, acteur=request.user, cible=obj)
        messages.success(request, _("Brouillon de collection créé. Ajoutez les produits, puis publiez."))
        return redirect("workshop:collection", pk=obj.pk)
    return render(request, "workshop/catalogue/nouvelle_collection.html", {"actif": "collections", "form": form})


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_catalogue")
def collection(request, pk):
    obj = get_object_or_404(Collection, pk=pk)
    form = CollectionForm(request.POST or None, instance=obj)
    formset = CollectionProduitsFormSet(request.POST or None, instance=obj, prefix="produits")
    if request.method == "POST":
        action = request.POST.get("statut")
        if action in Statut.values and action != obj.statut:
            if not request.user.has_perm("accounts.publier_catalogue"):
                raise PermissionDenied
            with transaction.atomic():
                obj.statut = action
                obj.save(update_fields=["statut", "modifie_le"])
                if action == Statut.PUBLIE:
                    publier_si_documente(obj.visuel, request.user)
                journaliser(AuditEvent.Action.COLLECTION_MODIFIEE, acteur=request.user, cible=obj, statut=action)
            messages.success(request, _("Statut de la collection : %(s)s.") % {"s": obj.get_statut_display()})
            return redirect("workshop:collection", pk=obj.pk)
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                form.save()
                formset.save()
                if obj.statut == Statut.PUBLIE and "visuel" in form.changed_data:
                    publier_si_documente(obj.visuel, request.user)
                if obj.mise_en_avant:
                    Collection.objects.exclude(pk=obj.pk).update(mise_en_avant=False)
                journaliser(
                    AuditEvent.Action.COLLECTION_MODIFIEE,
                    acteur=request.user,
                    cible=obj,
                    champs=sorted(form.changed_data),
                )
            messages.success(request, _("Collection enregistrée."))
            return redirect("workshop:collection", pk=obj.pk)
    return render(
        request,
        "workshop/catalogue/collection.html",
        {
            "actif": "collections",
            "collection": obj,
            "form": form,
            "formset": formset,
            "peut_publier": request.user.has_perm("accounts.publier_catalogue"),
            "url_publique": settings.NEVARYS_BEAUTY_URL
            + reverse("collection", urlconf="nevarys.urls_beauty", args=[obj.slug]),
        },
    )
