"""Fabriques de test de l'affiliation : données fictives uniquement."""

import uuid

from affiliation import comptes, cycle, liens
from affiliation.models import Affilie, ParametresAffiliation, StatutAffilie
from reservations import securite  # noqa: F401  (clé HMAC de test chargée par les réglages)

MDP = "Prune-et-Or-2026-affilie!"
BEAUTY = "beauty.localhost"


def ouvrir(candidatures=True, capture=True, fenetre=7, liens_max=10):
    p = ParametresAffiliation.courants()
    p.candidatures_ouvertes, p.capture_publique, p.fenetre_jours, p.liens_max = (
        candidatures,
        capture,
        fenetre,
        liens_max,
    )
    p.save()
    return p


def candidat(email="awa.affiliee@example.com", telephone="699 11 22 33", nom="Awa A.", canal="whatsapp", reseau=None):
    reseau = reseau or f"r-{uuid.uuid4().hex[:12]}"  # un réseau distinct par candidat, sauf test de limite
    return comptes.candidater(
        email=email, mot_de_passe=MDP, nom_affiche=nom, telephone=telephone, canal=canal, charte=True, reseau=reseau
    )


def actif(directeur, email="awa.affiliee@example.com", telephone="699 11 22 33", nom="Awa A."):
    """Affilié actif (candidature soumise puis validée par un compte habilité)."""
    a = candidat(email=email, telephone=telephone, nom=nom)
    comptes.soumettre(a.pk)
    cycle.decider(a.pk, acteur=directeur, action="valider")
    a.refresh_from_db()
    return a


def lien_de(affilie, produit_slug="", canal="whatsapp"):
    return liens.creer_lien(affilie.pk, produit_slug=produit_slug, canal=canal)


def etat(affilie_pk):
    return Affilie.objects.get(pk=affilie_pk).statut == StatutAffilie.ACTIF
