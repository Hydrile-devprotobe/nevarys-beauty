"""Outils de test des achats : catalogue minimal, commande et prestataire simulé."""

import json

from catalog.tests.fabriques import marche_cm, produit_complet, zone
from orders import services as commandes
from payments import services as paiements
from payments.fournisseurs import simule
from payments.models import PaiementSimule

TEL = "+237699000000"


def catalogue(stock=1, montant=14500, sku="SERUM-30"):
    marche = marche_cm()
    z = zone(marche, slug="douala-pilote", frais=1500)
    z.quartiers = ["Akwa", "Bonapriso"]
    z.save()
    produit = produit_complet(sku=sku, montant=montant, stock=stock)
    produit.statut = "publie"
    produit.save()
    return marche, z, produit.variantes.get()


def coordonnees(telephone=TEL, quartier="Akwa"):
    return commandes.Coordonnees("Client Test", telephone, "client@example.com", "douala-pilote", quartier, "")


def passer_commande(marche, sku="SERUM-30", quantite=1, telephone=TEL, operateur="mtn", initier=True, **kwargs):
    commande = commandes.creer_commande(
        marche,
        [commandes.LigneDemandee(sku, quantite)],
        coordonnees(telephone),
        operateur,
        "web",
        fournisseur="simule",
        **kwargs,
    )
    tentative = commande.tentatives.get()
    if initier:
        tentative = paiements.initier(tentative)
    return commande, tentative


def prestataire_repond(tentative, statut, montant=None, notifier=True, identifiant=None):
    """Le prestataire simulé change d'état puis (optionnellement) notifie."""
    paiement = PaiementSimule.objects.get(reference_marchande=tentative.reference_marchande)
    paiement.statut = statut
    if montant is not None:
        paiement.montant_rapporte = montant
    paiement.save()
    if not notifier:
        return None
    corps, signature = simule.notification(paiement, f"payment.{statut}", identifiant)
    return paiements.traiter_notification("simule", corps, {"X-Notch-Signature": signature})


def corps_api(
    sku="SERUM-30", quantite=1, montant=14500, frais=1500, operateur="orange", telephone="699000000", area="Akwa"
):
    return json.dumps(
        {
            "country": "CM",
            "currency": "XAF",
            "zoneId": "douala-pilote",
            "acceptedTerms": True,
            "operator": operateur,
            "expectedAmount": montant * quantite + frais,
            "customer": {
                "name": "Client App",
                "phone": telephone,
                "area": area,
                "landmark": "",
                "email": "app@example.com",
            },
            "lines": [{"sku": sku, "quantity": quantite, "expectedUnitAmount": montant}],
        }
    )
