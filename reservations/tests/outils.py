"""Outils de test des demandes de réservation : catalogue minimal et données fictives."""

from catalog.models import Produit
from catalog.tests.fabriques import marche_cm, produit_complet, zone
from reservations import services as rs
from reservations.models import ParametresReservation

TEL = "699000111"


def catalogue(stock=5, montant=14500, sku="SERUM-30", slug="serum-test"):
    marche = marche_cm()
    z = zone(marche, slug="douala-pilote")
    z.quartiers = ["Akwa", "Bonapriso"]
    z.save()
    produit = produit_complet(slug=slug, sku=sku, montant=montant, stock=stock)
    Produit.objects.filter(pk=produit.pk).update(statut="publie")
    return marche, z, produit.variantes.get()


def activer(**valeurs):
    ParametresReservation.courant()
    return rs.modifier_parametres({"mode_actif": True, **valeurs}, acteur=None)[0]


def donnees(sku="SERUM-30", quantite=1, telephone=TEL, **extra):
    champs = {"prenom": "Awa", "nom": "Fictive", "ville": "Douala", "quartier": "Akwa"}
    champs.update(extra)
    return rs.DonneesDemande(sku=sku, quantite=quantite, telephone=telephone, **champs)


def creer(sku="SERUM-30", quantite=1, telephone=TEL, cle=None, reseau="203.0.113.7", secret_appareil="", **extra):
    return rs.creer_demande(
        donnees(sku, quantite, telephone, **extra),
        canal="en_ligne",
        cle_idempotence=cle,
        reseau=reseau,
        secret_appareil=secret_appareil,
    )
