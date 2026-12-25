"""WORKSHOP — Box, coffrets, formules, abonnés, renouvellements, préparation et statistiques (D05)."""

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Prefetch, Q, prefetch_related_objects
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views.decorators.http import require_http_methods, require_POST

from boxes import services as bs
from boxes import stats
from boxes.models import Abonnement, Echeance, FormuleAbonnement, Periodicite, StatutAbonnement
from catalog import publication
from catalog.models import Categorie, ComposantVariante, Famille, Nature, Prix, Produit, Statut, Variante, marche_actif
from catalog.vitrine import compositions_a_lire
from operations.models import AuditEvent, journaliser
from operations.outbox import mettre_en_file
from orders.models import Commande, StatutLogistique, StatutPaiement

from .catalogue import permission

PAR_PAGE = 30


# --- Gestion des Box et coffrets (W093, W094, W095) ---


@require_http_methods(["GET"])
@permission("accounts.gerer_catalogue")
def liste(request):
    produits = list(
        Produit.objects.filter(nature__in=[Nature.COFFRET, Nature.BOX])
        .select_related("categorie")
        .annotate(
            nb_formules=Count("formules", filter=Q(formules__actif=True), distinct=True),
            nb_abonnes=Count(
                "formules__abonnements",
                filter=Q(formules__abonnements__statut=StatutAbonnement.ACTIF),
                distinct=True,
            ),
        )
        .prefetch_related(Prefetch("variantes", Variante.objects.order_by("ordre", "id"), to_attr="variantes_lues"))
        .order_by("nature", "nom")
    )
    premieres = [p.variantes_lues[0] for p in produits if p.variantes_lues]
    prefetch_related_objects(premieres, compositions_a_lire())
    lignes = []
    for p in produits:
        variante = p.variantes_lues[0] if p.variantes_lues else None
        lignes.append(
            {
                "produit": p,
                "disponible": variante.disponible if variante else 0,
                "composants": len(variante.composants_lus) if variante else 0,
                "formules": p.nb_formules if p.nature == Nature.BOX else None,
                "abonnes": p.nb_abonnes if p.nature == Nature.BOX else None,
            }
        )
    return render(request, "workshop/box/liste.html", {"actif": "box", "lignes": lignes})


class NouvelleBoxForm(forms.Form):
    nature = forms.ChoiceField(
        label=_l("Nature"), choices=[(Nature.COFFRET, _l("Coffret")), (Nature.BOX, _l("Box"))], widget=forms.RadioSelect
    )
    nom = forms.CharField(label=_l("Nom"), max_length=120)
    accroche = forms.CharField(label=_l("Description courte"), max_length=200)
    prix = forms.IntegerField(label=_l("Prix (FCFA, taxes incluses)"), min_value=1, required=False)
    nb_choix = forms.IntegerField(
        label=_l("Articles à choisir (Box configurable, 0 = composition fixe)"),
        min_value=0,
        max_value=12,
        initial=0,
        required=False,
    )

    def __init__(self, *args, peut_prix=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["prix"].disabled = not peut_prix
        for nom, champ in self.fields.items():
            if nom != "nature":
                champ.widget.attrs["class"] = "saisie"


def _categorie(nature):
    nom, slug = (_("Box"), "box") if nature == Nature.BOX else (_("Coffrets"), "coffrets")
    return Categorie.objects.get_or_create(slug=slug, defaults={"nom": nom, "famille": Famille.COMPOSE})[0]


def _sku_libre(base):
    base = slugify(base).upper().replace("-", "")[:14] or "BOX"
    sku, n = base, 2
    while Variante.objects.filter(sku=sku).exists():
        sku, n = f"{base[:12]}{n}", n + 1
    return sku


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_catalogue")
def nouvelle(request):
    form = NouvelleBoxForm(request.POST or None, peut_prix=request.user.has_perm("accounts.modifier_prix"))
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            base = slugify(d["nom"])[:120] or "box"
            slug, n = base, 2
            while Produit.objects.filter(slug=slug).exists():
                slug, n = f"{base}-{n}", n + 1
            produit = Produit.objects.create(
                nom=d["nom"],
                slug=slug,
                categorie=_categorie(d["nature"]),
                accroche=d["accroche"],
                nature=d["nature"],
                nb_choix=(d["nb_choix"] or 0) if d["nature"] == Nature.BOX else 0,
            )
            variante = Variante.objects.create(
                produit=produit, sku=_sku_libre(("BOX-" if d["nature"] == Nature.BOX else "COF-") + slug)
            )
            if d["prix"] and request.user.has_perm("accounts.modifier_prix"):
                Prix.objects.create(variante=variante, marche=marche_actif(), montant=d["prix"])
            journaliser(
                AuditEvent.Action.BOX_MODIFIEE,
                acteur=request.user,
                cible=produit,
                operation="creation",
                nature=d["nature"],
            )
        messages.success(request, _("Brouillon créé. Composez-le, ajoutez les visuels, puis publiez."))
        return redirect("workshop:box_modifier", pk=produit.pk)
    return render(request, "workshop/box/nouvelle.html", {"actif": "box", "form": form})


class FicheBoxForm(forms.ModelForm):
    prix = forms.IntegerField(label=_l("Prix (FCFA, taxes incluses)"), min_value=1, required=False)

    class Meta:
        model = Produit
        fields = ["nom", "accroche", "description", "nb_choix"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, peut_prix=True, prix_actuel=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["prix"].initial = prix_actuel
        self.fields["prix"].disabled = not peut_prix
        for champ in self.fields.values():
            champ.widget.attrs["class"] = "saisie"
        if self.instance.nature != Nature.BOX:
            del self.fields["nb_choix"]


class ComposantForm(forms.ModelForm):
    class Meta:
        model = ComposantVariante
        fields = ["composant", "quantite", "optionnel"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["composant"].queryset = (
            Variante.objects.filter(produit__nature=Nature.SIMPLE, actif=True)
            .select_related("produit")
            .order_by("produit__nom", "sku")
        )
        self.fields["composant"].label_from_instance = lambda v: f"{v.produit.nom} — {v.libelle} ({v.sku})"
        self.fields["composant"].widget.attrs["class"] = "saisie"
        self.fields["quantite"].widget.attrs.update({"class": "saisie", "min": 1, "max": 99})


class ComposantsFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        vus = set()
        for form in self.forms:
            if not getattr(form, "cleaned_data", None) or form.cleaned_data.get("DELETE"):
                continue
            composant = form.cleaned_data.get("composant")
            if composant is None:
                continue
            if composant.pk in vus:
                raise forms.ValidationError(_("Un même article ne peut figurer qu'une fois dans la composition."))
            vus.add(composant.pk)
            if form.cleaned_data.get("optionnel") and self.instance.produit.nature != Nature.BOX:
                raise forms.ValidationError(_("Seule une Box peut proposer des articles au choix."))
        if len(vus) > 12:
            raise forms.ValidationError(_("12 articles au maximum par coffret ou Box."))


def formset_composition(**kwargs):
    return inlineformset_factory(
        Variante,
        ComposantVariante,
        form=ComposantForm,
        formset=ComposantsFormSet,
        fk_name="parent",
        extra=3,
        can_delete=True,
        **kwargs,
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_catalogue")
def modifier(request, pk):
    produit = get_object_or_404(
        Produit.objects.select_related("categorie"), pk=pk, nature__in=[Nature.COFFRET, Nature.BOX]
    )
    variante = produit.variantes.order_by("ordre", "id").first()
    marche = marche_actif()
    prix = Prix.objects.filter(variante=variante, marche=marche).first()
    peut_prix = request.user.has_perm("accounts.modifier_prix")
    form = FicheBoxForm(
        request.POST or None,
        instance=produit,
        peut_prix=peut_prix,
        prix_actuel=prix.montant if prix else None,
        prefix="fiche",
    )
    formset = formset_composition()(request.POST or None, instance=variante, prefix="compo")
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        try:
            with transaction.atomic():
                form.save()
                formset.save()
                if peut_prix and form.cleaned_data.get("prix"):
                    Prix.objects.update_or_create(
                        variante=variante, marche=marche, defaults={"montant": form.cleaned_data["prix"]}
                    )
                produit.refresh_from_db()
                if (
                    produit.nature == Nature.BOX
                    and produit.nb_choix
                    and variante.composants.filter(optionnel=True).count() < produit.nb_choix
                ):
                    raise forms.ValidationError(
                        _("Prévoyez au moins autant d'articles au choix que d'articles à choisir.")
                    )
                if produit.statut == Statut.PUBLIE and (absents := publication.manques(produit, marche)):
                    raise forms.ValidationError(
                        _("Une fiche publiée doit rester complète. Manque : %(m)s.") % {"m": ", ".join(absents)}
                    )
                journaliser(
                    AuditEvent.Action.BOX_MODIFIEE,
                    acteur=request.user,
                    cible=produit,
                    operation="modification",
                    champs=sorted(form.changed_data),
                    composition=bool(formset.has_changed()),
                )
        except forms.ValidationError as erreur:
            form.add_error(None, erreur)
        else:
            messages.success(request, _("Enregistré."))
            return redirect("workshop:box_modifier", pk=produit.pk)
    return render(
        request,
        "workshop/box/modifier.html",
        {
            "actif": "box",
            "produit": produit,
            "variante": variante,
            "form": form,
            "formset": formset,
            "controles": publication.controles(produit, marche),
            "formules": produit.formules.all() if produit.nature == Nature.BOX else [],
            "disponible": variante.disponible if variante else 0,
            "peut_publier": request.user.has_perm("accounts.publier_catalogue"),
        },
    )


# --- Formules (W096) ---


class FormuleForm(forms.ModelForm):
    class Meta:
        model = FormuleAbonnement
        fields = ["box", "libelle", "periodicite", "rappel_jours", "actif"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["box"].queryset = Produit.objects.filter(nature=Nature.BOX).order_by("nom")
        for nom, champ in self.fields.items():
            if nom != "actif":
                champ.widget.attrs["class"] = "saisie"
        self.fields["rappel_jours"].widget.attrs.update({"min": 0, "max": 30})


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_catalogue")
def formules(request):
    form = FormuleForm(request.POST or None, initial={"actif": True, "rappel_jours": 5})
    if request.method == "POST" and form.is_valid():
        formule = form.save()
        journaliser(AuditEvent.Action.BOX_MODIFIEE, acteur=request.user, cible=formule, operation="formule_creee")
        messages.success(request, _("Formule créée."))
        return redirect("workshop:box_formules")
    return render(
        request,
        "workshop/box/formules.html",
        {
            "actif": "box",
            "form": form,
            "formules": FormuleAbonnement.objects.select_related("box").order_by("box__nom", "ordre"),
        },
    )


@require_POST
@permission("accounts.gerer_catalogue")
def formule_basculer(request, pk):
    formule = get_object_or_404(FormuleAbonnement, pk=pk)
    formule.actif = not formule.actif
    formule.save(update_fields=["actif"])
    journaliser(
        AuditEvent.Action.BOX_MODIFIEE,
        acteur=request.user,
        cible=formule,
        operation="formule_active" if formule.actif else "formule_desactivee",
    )
    messages.success(
        request,
        _("Formule proposée aux clients.")
        if formule.actif
        else _("Formule retirée de la vente. Les abonnés actuels sont conservés."),
    )
    return redirect("workshop:box_formules")


# --- Abonnés, détail, renouvellements, fins (W097, W098, W099, W102) ---


def _abonnes(request, statuts):
    qs = Abonnement.objects.select_related("formule__box", "client").order_by("-cree_le")
    if statuts:
        qs = qs.filter(statut__in=statuts)
    statut = request.GET.get("statut", "")
    if statut in StatutAbonnement.values and (not statuts or statut in statuts):
        qs = qs.filter(statut=statut)
    formule = request.GET.get("formule", "")
    if formule.isdigit():
        qs = qs.filter(formule_id=int(formule))
    return Paginator(qs, PAR_PAGE).get_page(request.GET.get("page")), statut, formule


@require_http_methods(["GET"])
@permission("accounts.voir_abonnes")
def abonnes(request):
    page, statut, formule = _abonnes(request, None)
    return render(
        request,
        "workshop/box/abonnes.html",
        {
            "actif": "abonnes",
            "page": page,
            "abonnes": page.object_list,
            "statut": statut,
            "statuts": StatutAbonnement.choices,
            "formule": formule,
            "formules": FormuleAbonnement.objects.select_related("box"),
            "titre": _("Abonnés"),
            "voir_coordonnees": request.user.has_perm("accounts.voir_coordonnees_clients"),
        },
    )


@require_http_methods(["GET"])
@permission("accounts.voir_abonnes")
def fins(request):
    page, statut, formule = _abonnes(request, [StatutAbonnement.SUSPENDU, StatutAbonnement.RESILIE])
    return render(
        request,
        "workshop/box/abonnes.html",
        {
            "actif": "abonnes",
            "page": page,
            "abonnes": page.object_list,
            "statut": statut,
            "statuts": [
                (v, libelle)
                for v, libelle in StatutAbonnement.choices
                if v in (StatutAbonnement.SUSPENDU, StatutAbonnement.RESILIE)
            ],
            "formule": formule,
            "formules": FormuleAbonnement.objects.select_related("box"),
            "titre": _("Suspensions et résiliations"),
            "fins": True,
            "voir_coordonnees": request.user.has_perm("accounts.voir_coordonnees_clients"),
        },
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.voir_abonnes")
def abonne(request, pk):
    abonnement = get_object_or_404(Abonnement.objects.select_related("formule__box", "client", "zone"), pk=pk)
    if request.method == "POST":
        if not request.user.has_perm("accounts.gerer_abonnes"):
            raise PermissionDenied
        action = request.POST.get("action")
        try:
            if action == "suspendre":
                bs.suspendre(
                    abonnement,
                    request.POST.get("motif", "Suspendu par l'équipe")[:120] or "Suspendu par l'équipe",
                    par=request.user.get_username(),
                )
            elif action == "resilier":
                bs.resilier(
                    abonnement,
                    request.POST.get("motif", "Résilié par l'équipe")[:120] or "Résilié par l'équipe",
                    par=request.user.get_username(),
                )
            else:
                raise bs.AbonnementRefuse(_("Action inconnue."))
        except bs.AbonnementRefuse as refus:
            messages.error(request, str(refus))
        else:
            messages.success(request, _("Abonnement mis à jour."))
        return redirect("workshop:abonne", pk=pk)
    bs.synchroniser(abonnement)
    abonnement.refresh_from_db()
    return render(
        request,
        "workshop/box/abonne.html",
        {
            "actif": "abonnes",
            "abonnement": abonnement,
            "echeances": abonnement.echeances.select_related("commande"),
            "peut_gerer": request.user.has_perm("accounts.gerer_abonnes"),
            "voir_coordonnees": request.user.has_perm("accounts.voir_coordonnees_clients"),
        },
    )


@require_http_methods(["GET"])
@permission("accounts.voir_abonnes")
def renouvellements(request):
    jour = timezone.localdate()
    etat = request.GET.get("etat", "ouvertes")
    qs = Echeance.objects.select_related("abonnement__formule__box", "commande").order_by("date_echeance", "id")
    if etat == "ouvertes":
        qs = qs.filter(payee_le__isnull=True, annulee_le__isnull=True, abonnement__statut=StatutAbonnement.ACTIF)
    elif etat == "retard":
        qs = qs.filter(
            payee_le__isnull=True,
            annulee_le__isnull=True,
            date_echeance__lt=jour,
            abonnement__statut=StatutAbonnement.ACTIF,
        )
    elif etat == "payees":
        qs = qs.filter(payee_le__isnull=False).order_by("-payee_le")
    else:
        etat = "ouvertes"
        qs = qs.filter(payee_le__isnull=True, annulee_le__isnull=True, abonnement__statut=StatutAbonnement.ACTIF)
    page = Paginator(qs, PAR_PAGE).get_page(request.GET.get("page"))
    return render(
        request,
        "workshop/box/renouvellements.html",
        {
            "actif": "abonnes",
            "page": page,
            "echeances": page.object_list,
            "etat": etat,
            "etats": [("ouvertes", _("À venir et ouvertes")), ("retard", _("En retard")), ("payees", _("Payées"))],
            "peut_gerer": request.user.has_perm("accounts.gerer_abonnes"),
            "jour": jour,
        },
    )


@require_POST
@permission("accounts.gerer_abonnes")
def relancer(request, pk):
    echeance = get_object_or_404(Echeance.objects.select_related("abonnement"), pk=pk)
    if echeance.payee_le or echeance.annulee_le or echeance.abonnement.statut != StatutAbonnement.ACTIF:
        messages.error(request, _("Cette échéance ne peut plus être relancée."))
    else:
        mettre_en_file(
            "abonnement_rappel",
            f"abonnement-rappel:{echeance.pk}:{timezone.now():%Y%m%d%H%M%S}",
            echeance.abonnement.client.email,
            abonnement=echeance.abonnement_id,
            echeance=echeance.pk,
        )
        echeance.rappel_envoye_le = timezone.now()
        echeance.save(update_fields=["rappel_envoye_le"])
        journaliser(AuditEvent.Action.ABONNEMENT, acteur=request.user, cible=echeance.abonnement, operation="relance")
        messages.success(request, _("Rappel renvoyé au client."))
    return redirect("workshop:box_renouvellements")


# --- Préparation et expédition (W100, W101) ---


def _commandes_box(statuts):
    return (
        Commande.objects.filter(
            statut_paiement=StatutPaiement.PAYE,
            annulee_le__isnull=True,
            statut_logistique__in=statuts,
            lignes__variante__produit__nature__in=[Nature.COFFRET, Nature.BOX],
        )
        .distinct()
        .prefetch_related("lignes__variante__composants__composant__produit")
        .order_by("paye_le")
    )


def _liste_picking(commande):
    """Articles à prélever pour les coffrets et Box de la commande (composition fixe + sélection du client)."""
    resultat = []
    for ligne in commande.lignes.all():
        if ligne.variante.produit.nature == Nature.SIMPLE:
            continue
        items = []
        try:
            from orders.services import besoins_de

            for variante_id, unites in sorted(besoins_de(ligne.variante, ligne.quantite, ligne.selection).items()):
                v = Variante.objects.select_related("produit").get(pk=variante_id)
                items.append((v.sku, f"{v.produit.nom} — {v.libelle}", unites))
        except Exception:  # noqa: BLE001 — composition modifiée depuis : on l'indique sans bloquer la préparation
            items = []
        resultat.append({"ligne": ligne, "items": items})
    return resultat


@require_http_methods(["GET"])
@permission("accounts.voir_commandes")
def preparation(request):
    commandes = list(_commandes_box([StatutLogistique.A_PREPARER, StatutLogistique.EN_PREPARATION])[:100])
    return render(
        request,
        "workshop/box/preparation.html",
        {"actif": "box", "commandes": [(c, _liste_picking(c)) for c in commandes]},
    )


@require_http_methods(["GET"])
@permission("accounts.voir_commandes")
def expedition(request):
    commandes = list(_commandes_box([StatutLogistique.EXPEDIEE])[:100])
    return render(request, "workshop/box/expedition.html", {"actif": "box", "commandes": commandes})


# --- Tableau et statistiques (W092, W103) ---


@require_http_methods(["GET"])
@permission("accounts.voir_agregats_crm")
def tableau(request):
    return render(
        request,
        "workshop/box/tableau.html",
        {"actif": "abonnements", "t": stats.tableau(), "statuts": dict(StatutAbonnement.choices)},
    )


@require_http_methods(["GET"])
@permission("accounts.voir_agregats_crm")
def statistiques(request):
    return render(
        request,
        "workshop/box/statistiques.html",
        {"actif": "abonnements", "s": stats.statistiques(), "periodicites": dict(Periodicite.choices)},
    )
