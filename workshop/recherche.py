"""WORKSHOP — recherche globale (T006) : commandes, demandes SAV, produits, clients, cartes cadeaux.

Chaque rubrique n'apparaît qu'avec le droit correspondant ; la recherche de clients passe par le CRM et est
journalisée comme tout accès CRM. Aucun résultat d'une rubrique non autorisée n'est calculé."""

from django.db.models import Q
from django.shortcuts import render
from django.views.decorators.http import require_GET

from .catalogue import permission

LIMITE = 8


@require_GET
@permission("accounts.acces_workshop")
def recherche(request):
    q = " ".join((request.GET.get("q") or "").split())[:60]
    u = request.user
    rubriques = []
    if len(q) >= 2:
        if u.has_perm("accounts.voir_commandes"):
            from orders.models import Commande, DemandeSAV

            rubriques.append(
                (
                    "Commandes",
                    "workshop:commande",
                    [
                        (c.reference, c.reference, f"{c.total} FCFA · {c.get_statut_paiement_display()}")
                        for c in Commande.objects.filter(reference__icontains=q).order_by("-cree_le")[:LIMITE]
                    ],
                )
            )
            rubriques.append(
                (
                    "Demandes SAV",
                    "workshop:sav",
                    [
                        (d.numero, d.numero, d.get_type_display())
                        for d in DemandeSAV.objects.filter(Q(numero__icontains=q) | Q(commande__reference__icontains=q))
                        .select_related("commande")
                        .order_by("-cree_le")[:LIMITE]
                    ],
                )
            )
        if u.has_perm("accounts.gerer_catalogue") or u.has_perm("accounts.voir_stock"):
            from catalog.models import Produit

            rubriques.append(
                (
                    "Produits",
                    "workshop:produit",
                    [
                        (p.pk, p.nom, p.get_statut_display())
                        for p in Produit.objects.filter(Q(nom__icontains=q) | Q(variantes__sku__icontains=q))
                        .distinct()
                        .order_by("nom")[:LIMITE]
                    ],
                )
            )
        if u.has_perm("accounts.voir_crm"):
            from customers.models import Contact

            rubriques.append(
                (
                    "Clients (CRM)",
                    "workshop:client",
                    [
                        (c.pk, c.email, "profil clos" if c.profil_clos else "")
                        for c in Contact.objects.filter(email__icontains=q).order_by("email")[:LIMITE]
                    ],
                )
            )
        if u.has_perm("accounts.gerer_cartes_cadeaux"):
            from giftcards.models import CarteCadeau

            rubriques.append(
                (
                    "Cartes cadeaux",
                    "workshop:carte_cadeau",
                    [
                        (c.reference, c.reference, f"solde {c.solde} FCFA")
                        for c in CarteCadeau.objects.filter(reference__icontains=q).order_by("-cree_le")[:LIMITE]
                    ],
                )
            )
    total = sum(len(r[2]) for r in rubriques)
    return render(
        request, "workshop/recherche.html", {"actif": "recherche", "q": q, "rubriques": rubriques, "total": total}
    )
