"""WORKSHOP — logistique avancée (D15) : checklist de préparation (W051), inventaire physique (W044),
réapprovisionnement (W046), import catalogue contrôlé (W025). Droit `gerer_inventaire` (Logistique, Direction) ;
l'import relève de `gerer_catalogue`."""

from django import forms
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from logistics import services
from logistics.models import (
    ITEMS_CHECKLIST,
    DemandeReappro,
    ImportProduits,
    Inventaire,
    ParametresLogistique,
    StatutInventaire,
)
from orders.models import Commande, StatutLogistique

from .catalogue import permission
from .formulaires import SaisieMixin

PERM = "accounts.gerer_inventaire"


# --- Checklist (W051) -------------------------------------------------------------------------------------------------


@require_http_methods(["GET"])
@permission(PERM)
def preparations(request):
    commandes = Commande.objects.filter(statut_logistique=StatutLogistique.EN_PREPARATION).order_by("paye_le")
    lignes = [(c, *services.progression(c)) for c in commandes[:100]]
    return render(
        request,
        "workshop/logistique/preparations.html",
        {"actif": "checklist", "lignes": lignes, "obligatoire": ParametresLogistique.charger().checklist_obligatoire},
    )


@require_http_methods(["GET", "POST"])
@permission(PERM)
def checklist(request, reference):
    commande = get_object_or_404(Commande, reference=reference)
    if request.method == "POST":
        try:
            if commande.statut_logistique != StatutLogistique.EN_PREPARATION:
                raise services.LogistiqueRefusee(_("La checklist se remplit pendant la préparation."))
            for cle, _libelle in ITEMS_CHECKLIST:
                services.cocher(commande, cle, request.POST.get(cle) == "on", request.user)
            messages.success(request, _("Checklist enregistrée."))
        except services.LogistiqueRefusee as refus:
            messages.error(request, str(refus))
        return redirect("workshop:checklist", reference=reference)
    items = services.checklist_de(commande).items
    points = [(cle, libelle, items.get(cle, {})) for cle, libelle in ITEMS_CHECKLIST]
    return render(
        request,
        "workshop/logistique/checklist.html",
        {
            "actif": "checklist",
            "commande": commande,
            "points": points,
            "complete": services.complete(commande),
            "modifiable": commande.statut_logistique == StatutLogistique.EN_PREPARATION,
        },
    )


# --- Inventaire physique (W044) ---------------------------------------------------------------------------------------


@require_http_methods(["GET", "POST"])
@permission(PERM)
def inventaires(request):
    if request.method == "POST":
        try:
            inventaire = services.ouvrir_inventaire(request.user, request.POST.get("note", ""))
            return redirect("workshop:inventaire", pk=inventaire.pk)
        except services.LogistiqueRefusee as refus:
            messages.error(request, str(refus))
            return redirect("workshop:inventaires")
    return render(
        request,
        "workshop/logistique/inventaires.html",
        {
            "actif": "inventaire",
            "liste": Inventaire.objects.all()[:50],
            "ouvert": Inventaire.objects.filter(statut=StatutInventaire.OUVERT).first(),
        },
    )


@require_http_methods(["GET", "POST"])
@permission(PERM)
def inventaire(request, pk):
    obj = get_object_or_404(Inventaire, pk=pk)
    erreur = ""
    if request.method == "POST":
        comptes = {k[2:]: v for k, v in request.POST.items() if k.startswith("c_")}
        motifs = {k[2:]: v for k, v in request.POST.items() if k.startswith("m_")}
        try:
            services.saisir(obj, comptes, motifs, request.user)
            if request.POST.get("action") == "clore":
                n = services.clore(obj, request.user)
                messages.success(
                    request, _("Inventaire clos : %(n)d écart(s) appliqué(s) par mouvements motivés.") % {"n": n}
                )
                return redirect("workshop:inventaire", pk=pk)
            messages.success(request, _("Comptage enregistré. Le stock n'est modifié qu'à la clôture."))
            return redirect("workshop:inventaire", pk=pk)
        except services.LogistiqueRefusee as refus:
            erreur = str(refus)
    parametres = ParametresLogistique.charger()
    lignes = list(obj.lignes.select_related("variante__produit"))
    return render(
        request,
        "workshop/logistique/inventaire.html",
        {
            "actif": "inventaire",
            "inventaire": obj,
            "lignes": lignes,
            "erreur": erreur,
            "seuil": parametres.seuil_ecart_validation,
            "peut_valider": request.user.has_perm("accounts.valider_inventaire"),
            "comptees": sum(1 for x in lignes if x.compte is not None),
            "ecarts": sum(1 for x in lignes if x.ecart),
        },
        status=422 if erreur else 200,
    )


# --- Réapprovisionnement (W046) ---------------------------------------------------------------------------------------


@require_http_methods(["GET", "POST"])
@permission(PERM)
def reappro(request):
    if request.method == "POST":
        try:
            action = request.POST.get("action")
            if action == "proposer":
                services.creer_demande(
                    int(request.POST.get("variante", "0")),
                    int(request.POST.get("quantite", "0")),
                    request.user,
                    request.POST.get("note", ""),
                )
                messages.success(
                    request, _("Demande enregistrée. Aucune commande n'est passée au fournisseur par la plateforme.")
                )
            elif action in ("commandee", "recue", "annulee"):
                services.changer_demande(
                    get_object_or_404(DemandeReappro, pk=request.POST.get("pk")), action, request.user
                )
                messages.success(
                    request, _("État mis à jour. Le stock n'est modifié que par une réception enregistrée dans Stock.")
                )
        except (services.LogistiqueRefusee, ValueError) as refus:
            messages.error(
                request, str(refus) if isinstance(refus, services.LogistiqueRefusee) else _("Valeur invalide.")
            )
        return redirect("workshop:reappro")
    return render(
        request,
        "workshop/logistique/reappro.html",
        {
            "actif": "reappro",
            "suggestions": services.suggestions(),
            "demandes": DemandeReappro.objects.select_related("variante__produit").exclude(
                statut__in=["recue", "annulee"]
            )[:50],
            "parametres": ParametresLogistique.charger(),
        },
    )


@permission(PERM)
def reappro_csv(request):
    reponse = HttpResponse(services.suggestions_csv(), content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = 'attachment; filename="reapprovisionnement-nevarys.csv"'
    reponse["Cache-Control"] = "private, no-store"
    return reponse


# --- Import produits (W025) -------------------------------------------------------------------------------------------


class FichierForm(forms.Form):
    fichier = forms.FileField(label=_("Fichier CSV (UTF-8)"))


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_catalogue")
def import_produits(request):
    form = FichierForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            analyse = services.analyser(form.cleaned_data["fichier"], request.user)
            return redirect("workshop:import_apercu", pk=analyse.pk)
        except services.LogistiqueRefusee as refus:
            form.add_error("fichier", str(refus))
    return render(
        request,
        "workshop/logistique/import.html",
        {
            "actif": "import_produits",
            "form": form,
            "colonnes": services.COLONNES,
            "historique": ImportProduits.objects.all()[:20],
        },
    )


@require_http_methods(["GET", "POST"])
@permission("accounts.gerer_catalogue")
def import_apercu(request, pk):
    imp = get_object_or_404(ImportProduits, pk=pk)
    if request.method == "POST":
        try:
            if request.POST.get("action") == "abandonner" and imp.statut == "analyse":
                imp.statut = "abandonne"
                imp.save(update_fields=["statut"])
                messages.success(request, _("Import abandonné : rien n'a été créé."))
                return redirect("workshop:import_produits")
            services.appliquer(imp, request.user)
            messages.success(request, _("Import appliqué : produits créés en brouillon, à compléter puis publier."))
        except services.LogistiqueRefusee as refus:
            messages.error(request, str(refus))
        return redirect("workshop:import_apercu", pk=pk)
    return render(request, "workshop/logistique/import_apercu.html", {"actif": "import_produits", "imp": imp})


# --- Paramètres (Direction) -------------------------------------------------------------------------------------------


class ParametresForm(SaisieMixin, forms.ModelForm):
    class Meta:
        model = ParametresLogistique
        fields = ["checklist_obligatoire", "seuil_ecart_validation", "jours_couverture"]


@require_http_methods(["GET", "POST"])
@permission("accounts.valider_inventaire")
def parametres(request):
    from operations.models import AuditEvent, journaliser

    objet = ParametresLogistique.charger()
    form = ParametresForm(request.POST or None, instance=objet)
    if request.method == "POST" and form.is_valid():
        avant = {k: getattr(ParametresLogistique.charger(), k) for k in form.fields}
        form.save()
        apres = {k: form.cleaned_data[k] for k in form.fields}
        journaliser(
            AuditEvent.Action.LOGISTIQUE,
            acteur=request.user,
            evenement="parametres",
            modifications={k: [avant[k], apres[k]] for k in form.fields if avant[k] != apres[k]},
        )
        messages.success(request, _("Paramètres enregistrés."))
        return redirect("workshop:parametres_logistique")
    return render(
        request,
        "workshop/logistique/parametres.html",
        {"actif": "parametres_logistique", "form": form, "retrait": objet.retrait_actif},
    )
