"""Données d'audit responsive — base locale JETABLE uniquement (jamais recette ni production).

    PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings \\
      uv run python manage.py shell -c "exec(open('scripts/responsive/donnees_audit.py').read())"

Écrit var/responsive/fixtures.json : références de commandes, jetons de suivi locaux, clés.
Prestataire SIMULÉ : aucun paiement réel. Comptes de test : mot de passe des tests (accounts/tests/outils.py).
"""

import io
import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command

from accounts import mfa
from accounts.roles import DIRECTION
from accounts.tests.outils import creer_compte
from campaigns.models import Campagne
from catalog.models import Collection, Marche, Produit
from orders import services as commandes
from orders.models import Commande, DemandeSAV
from payments import services as paiements
from payments.models import PaiementSimule
from payments.tests.outils import prestataire_repond

call_command("nevarys_seed_demo", stdout=io.StringIO())
call_command("nevarys_catalogue_initial", "--publier", "--remplacer-demo", stdout=io.StringIO())
marche = Marche.objects.get(code="CM")
get_user_model().objects.filter(email__in=["direction@nevarys.test", "enrole@nevarys.test"]).delete()
creer_compte(email="direction@nevarys.test", role=DIRECTION)
mfa.ouvrir_fenetre_enrolement(creer_compte(email="enrole@nevarys.test", role=DIRECTION, mfa=False))

coordonnees = commandes.Coordonnees(
    "Client Recette", "+237699000000", "client@example.com", "douala-pilote", "Akwa", ""
)
lignes = [commandes.LigneDemandee("LAT-HAYAATI-100", 1), commandes.LigneDemandee("KALY-01", 2)]
res = {}
for nom, statut in [("payee", "complete"), ("attente", None), ("echouee", "failed")]:
    commande = commandes.creer_commande(marche, lignes, coordonnees, "mtn", "web", fournisseur="simule", cgv=True)
    tentative = paiements.initier(commande.tentatives.get())
    if statut:
        prestataire_repond(tentative, statut)
    res[nom] = {
        "ref": commande.reference,
        "jeton": commandes.jeton_de(commande),
        "tentative": tentative.reference_marchande,
        "fournisseur": PaiementSimule.objects.get(
            reference_marchande=tentative.reference_marchande
        ).reference_fournisseur,
    }
payee = Commande.objects.get(reference=res["payee"]["ref"])
type_sav = DemandeSAV._meta.get_field("type").choices[0][0]
DemandeSAV.objects.get_or_create(
    numero="SAV-0001", defaults={"commande": payee, "type": type_sav, "message": "Flacon arrivé fissuré. " * 6}
)
produit = Produit.objects.get(slug="lattafa-hayaati")
res.update(
    sav="SAV-0001",
    produit_pk=produit.pk,
    produit_brouillon_pk=Produit.objects.get(slug="smart-collection").pk,
    collection_pk=Collection.objects.get(slug="parfums-d-orient").pk,
    media_cle=str(produit.images.first().media.cle),
    campagne_pk=Campagne.objects.values_list("pk", flat=True).first(),
    sku="RIGGS-01",
)
sortie = Path("var/responsive/fixtures.json")
sortie.parent.mkdir(parents=True, exist_ok=True)
sortie.write_text(json.dumps(res))
print(f"Données d'audit écrites dans {sortie}")
