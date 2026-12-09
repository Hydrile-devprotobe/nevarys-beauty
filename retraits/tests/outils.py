"""Outils de test des retraits : affilié avec solde disponible dérivé du ledger, bénéficiaire fictif vérifié."""

from datetime import timedelta

from django.utils import timezone

from affiliation import canaux
from commissions import services as ledger
from commissions.models import NatureCompte, Sens, TypeEcriture
from commissions.tests.outils import programme, socle
from retraits import services
from retraits.models import BeneficiaireRetrait, ParametresRetrait


def preparer(test, *, solde=50000, numero="+237655000000", actif=True, verifier=True):
    """Socle LOT 05 + retraits activés (ORM : l'activation à quatre yeux est testée à part) + disponible fictif
    + bénéficiaire vérifié et utilisable. Les deux derniers chiffres du numéro choisissent le scénario du simulateur."""
    socle(test)
    programme(True)
    canaux.BOITE_SIMULEE.clear()
    p = ParametresRetrait.courants()
    p.actif = actif
    p.save()
    from affiliation.models import Affilie

    Affilie.objects.filter(pk=test.a1.pk).update(email_verifie_le=timezone.now())
    test.a1.refresh_from_db()
    if solde:
        crediter(test.a1, solde)
    if verifier:
        test.benef = beneficiaire_verifie(test.a1, numero)
    return p


def crediter(affilie, montant, cle=None):
    """Crédite du disponible : écriture VALIDATION fictive depuis la charge (équilibrée)."""
    charge = ledger.compte(NatureCompte.CHARGE)
    dispo = ledger.compte(NatureCompte.DISPONIBLE, affilie)
    cle = cle or f"test:credit:{affilie.pk}:{timezone.now().timestamp()}"
    return ledger.poster(
        cle,
        TypeEcriture.VALIDATION,
        [(charge, Sens.DEBIT, montant), (dispo, Sens.CREDIT, montant)],
        motif="Crédit de test (fictif)",
    )[0]


def beneficiaire_verifie(affilie, numero="+237655000000", operateur="mtn", depuis=None):
    b = BeneficiaireRetrait.objects.create(
        affilie=affilie,
        operateur=operateur,
        numero=numero,
        numero_masque=services.masquer_numero(numero),
        statut="verifie",
        verifie_le=timezone.now(),
        utilisable_des=depuis or timezone.now() - timedelta(days=2),
    )
    return b
