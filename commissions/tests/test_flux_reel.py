"""LOT 05 : intégration avec les VRAIS services (réservation → conversion → expédition → livraison →
encaissement à la livraison simulé → vérification → rapprochement) : la commission n'apparaît qu'au rapprochement."""

from django.test import override_settings

from affiliation.models import AttributionVente
from affiliation.tests.outils import actif, ouvrir
from commissions import services
from commissions.models import Commission
from livraisons import services as ls
from livraisons.tests.test_livraisons import Base

from .outils import programme, regle


@override_settings(NEVARYS_COD_SIMULATION=True)
class FluxReel(Base):
    def test_commission_seulement_apres_rapprochement_de_l_encaissement(self):
        ouvrir()
        from accounts.roles import DIRECTION
        from accounts.tests.outils import creer_compte

        direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        affilie = actif(direction)
        programme()
        regle(self.fin1, direction)
        AttributionVente.objects.create(
            commande=self.commande, affilie=affilie, mode="automatique", fige_le=self.commande.cree_le
        )
        self.expedier()
        self.livrer()
        services.traiter_commande(self.commande.pk)
        self.assertFalse(Commission.objects.exists())  # livrée mais encaissement non déclaré
        total = self.commande.total
        ls.declarer(self.commande.pk, acteur=self.log, montant=total, mode="especes", cle="d1")
        services.traiter_commande(self.commande.pk)
        self.assertFalse(Commission.objects.exists())  # déclaré, non vérifié
        ls.verifier(self.commande.pk, acteur=self.fin1, montant_recu=total)
        services.traiter_commande(self.commande.pk)
        self.assertFalse(Commission.objects.exists())  # vérifié, pas encore rapproché
        ls.rapprocher(self.commande.pk, acteur=self.fin2, reference="RAP-1")
        services.traiter_commande(self.commande.pk)
        c = Commission.objects.get()
        self.assertEqual((c.affilie, c.statut), (affilie, "en_attente"))
