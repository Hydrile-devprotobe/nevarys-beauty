"""Réglages (Direction) : profil du marché, zones livrables, textes légaux et configuration en lecture.

Les modifications passent par l'administration Django existante (permissions et historique conservés) ;
aucune clé ni aucun secret n'est lu ou affiché : seul le mode du prestataire est déduit."""

from django.conf import settings
from django.shortcuts import render
from django.views.decorators.http import require_GET

from catalog.models import ClasseFiscale, ZoneLivraison, marche_actif
from orders.models import Politique, TypePolitique

from .catalogue import permission
from .pilotage_equipe import protections


def _paiement():
    adaptateur = settings.NEVARYS_PAIEMENT_ADAPTATEUR
    if adaptateur == "simule":
        return {"fournisseur": "Prestataire simulé", "mode": "simulation", "libelle": "Simulation : aucun débit"}
    cle = getattr(settings, "NOTCHPAY_PUBLIC_KEY", "") or ""
    if not cle:
        return {"fournisseur": adaptateur, "mode": "absent", "libelle": "Clés non configurées"}
    test = cle.startswith(("pk_test", "pk.test", "pk_test."))
    return {
        "fournisseur": "Notch Pay" if adaptateur == "notchpay" else adaptateur,
        "mode": "test" if test else "production",
        "libelle": "Clés de test : aucun débit réel" if test else "Clés de production",
    }


def _taux(classe):
    return f"{classe.taux_pb / 100:.2f}".replace(".", ",").removesuffix(",00")


@require_GET
@permission("accounts.gerer_reglages")
def reglages(request):
    marche = marche_actif()
    politiques, zones, classes = {}, [], []
    if marche:
        # Dernière version de chaque texte (la plus récemment mise à jour l'emporte).
        politiques = {p.type: p for p in Politique.objects.filter(marche=marche).order_by("maj_le")}
        zones = ZoneLivraison.objects.filter(marche=marche)
        classes = [
            {"libelle": c.libelle, "taux": _taux(c), "ttc": c.prix_ttc}
            for c in ClasseFiscale.objects.filter(marche=marche)
        ]
    return render(
        request,
        "workshop/reglages.html",
        {
            "actif": "reglages",
            "marche": marche,
            "zones": zones,
            "classes": classes,
            "politiques": [(t, politiques.get(t.value)) for t in TypePolitique],
            "paiement": _paiement(),
            "niveau": protections() if request.user.has_perm("accounts.voir_supervision") else None,
            "mfa_obligatoire": settings.NEVARYS_MFA_OBLIGATOIRE,
            "peut_modifier": request.user.has_perm("catalog.change_zonelivraison"),
        },
    )
