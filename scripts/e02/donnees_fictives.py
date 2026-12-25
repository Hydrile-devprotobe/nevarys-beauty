"""E02-M : jeu de données FICTIVES pour les répétitions de restauration (manage.py shell < ce fichier).

Commandes payées et impayées, commissions validées, retrait simulé, compte client. Refuse la production."""

from datetime import timedelta
from types import SimpleNamespace

from django.conf import settings
from django.utils import timezone

if settings.NEVARYS_ENV == "production":
    raise SystemExit("jeu fictif : jamais en production")

from catalog.models import Variante  # noqa: E402
from commissions import services as ledger  # noqa: E402
from commissions.tests.outils import vente  # noqa: E402
from customers import services as clients  # noqa: E402
from customers.models import Client  # noqa: E402
from payments.models import StatutTentative, TentativePaiement  # noqa: E402
from payments.tests.outils import passer_commande, prestataire_repond  # noqa: E402
from retraits import services as retraits  # noqa: E402
from retraits.tests.outils import preparer  # noqa: E402

COMMANDES = 40
contexte = SimpleNamespace()
preparer(contexte, solde=0)
Variante.objects.update(stock_physique=1000)
for i in range(COMMANDES):
    # Numéro terminé par 1 : scénario nominal du simulateur.
    _commande, tentative = passer_commande(contexte.marche, telephone=f"+23769{i:06d}1")
    if i % 4 != 3:
        prestataire_repond(tentative, "complete")
for _ in range(20):
    commande = vente(contexte.marche, contexte.zone, contexte.a1)[0]
    # La fabrique de commissions ne crée pas de paiement : on l'ajoute pour que le jeu soit cohérent.
    TentativePaiement.objects.create(
        commande=commande,
        reference_marchande=f"EXO-{commande.reference}",
        fournisseur="simule",
        operateur="mtn",
        montant=commande.total,
        statut=StatutTentative.REUSSIE,
        active=False,
    )
    ledger.traiter_commande(commande.pk)
    ledger.traiter_commande(commande.pk, maintenant=timezone.now() + timedelta(days=30))
demande, _cree = retraits.demander_retrait(contexte.a1.pk, 5000, "exercice-1")
retraits.revoir(demande.pk, acteur=contexte.e["finance"], accepter=True)
retraits.approuver(demande.pk, acteur=contexte.e["direction"], accepter=True)
retraits.soumettre(demande.pk, acteur=contexte.e["finance2"])
clients.inscrire("cliente.exercice@nevarys.test", "Exercice-Fictif-2026!", prenom="Awa", nom="Fictive")
Client.objects.filter(email="cliente.exercice@nevarys.test").update(email_verifie_le=timezone.now())
print("données fictives créées :", COMMANDES, "commandes, 20 ventes commissionnées, 1 retrait simulé, 1 compte client")
