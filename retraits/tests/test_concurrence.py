"""LOT 06 : concurrence réelle sur PostgreSQL (connexions distinctes), conservation des fonds sans double débit."""

from django.test import TransactionTestCase

from commissions import rapprochement
from commissions import services as ledger
from commissions.tests.outils import rembourser
from reservations.tests.test_concurrence import simultanement
from retraits import adaptateur, services
from retraits.models import DemandeRetrait, PayoutSimule

from .outils import preparer


def sans_erreur_inattendue(test, sorties, attendues=("solde", "plafond", "etat", "creance", "separation")):
    for _r, e in sorties:
        if e is not None:
            test.assertIn(getattr(e, "code", type(e).__name__), attendues, repr(e))


class Concurrence(TransactionTestCase):
    reset_sequences = False

    def setUp(self):
        preparer(self, solde=30000)
        self.f, self.f2, self.d = self.e["finance"], self.e["finance2"], self.e["direction"]

    def approuvee(self, montant=10000, cle="c"):
        d, _c = services.demander_retrait(self.a1.pk, montant, cle)
        services.revoir(d.pk, acteur=self.f, accepter=True)
        services.approuver(d.pk, acteur=self.d, accepter=True)
        return DemandeRetrait.objects.get(pk=d.pk)

    def test_deux_retraits_simultanes_sur_le_meme_solde_pas_de_double_debit(self):
        # 30 000 disponibles ; trois demandes de 20 000 simultanées (clés distinctes) : une seule peut réserver.
        sorties = simultanement(*[lambda i=i: services.demander_retrait(self.a1.pk, 20000, f"k{i}") for i in range(3)])
        sans_erreur_inattendue(self, sorties)
        self.assertEqual(sum(1 for r, e in sorties if e is None), 1, sorties)
        s = services.soldes(self.a1)
        self.assertEqual((s["disponible"], s["reserve"]), (10000, 20000))
        self.assertEqual(rapprochement.rapprocher().critiques, [])

    def test_meme_cle_simultanee_une_seule_reservation(self):
        sorties = simultanement(*[lambda: services.demander_retrait(self.a1.pk, 10000, "meme") for _i in range(4)])
        sans_erreur_inattendue(self, sorties)
        self.assertEqual(DemandeRetrait.objects.count(), 1)
        self.assertEqual(services.soldes(self.a1)["reserve"], 10000)

    def test_approbations_et_rejet_simultanes_un_seul_resultat(self):
        d, _c = services.demander_retrait(self.a1.pk, 10000, "x")
        services.revoir(d.pk, acteur=self.f, accepter=True)
        sorties = simultanement(
            lambda: services.approuver(d.pk, acteur=self.d, accepter=True),
            lambda: services.approuver(
                d.pk, acteur=self.e["direction2"], accepter=False, motif="Rejet simultané motivé"
            ),
            lambda: services.annuler_par_affilie(d.pk, self.a1.pk),
        )
        sans_erreur_inattendue(self, sorties)
        d.refresh_from_db()
        self.assertIn(d.statut, ("approuve", "rejete", "annule"))
        s = services.soldes(self.a1)
        reserve_attendue = 10000 if d.statut == "approuve" else 0
        self.assertEqual((s["reserve"], s["disponible"]), (reserve_attendue, 30000 - reserve_attendue))
        self.assertEqual(rapprochement.rapprocher().critiques, [])

    def test_soumissions_simultanees_une_seule_emission(self):
        d = self.approuvee()
        sorties = simultanement(*[lambda: services.soumettre(d.pk, acteur=self.f2) for _i in range(4)])
        sans_erreur_inattendue(self, sorties)
        self.assertEqual(PayoutSimule.objects.count(), 1)
        self.assertEqual(PayoutSimule.objects.get().emissions, 1)
        self.assertEqual(d.tentatives.count(), 1)

    def test_retrait_contre_remboursement_la_creance_nait_sans_disponible_negatif(self):
        # une commission validée de 5 000 (vente 100 000), puis retrait de tout le disponible et remboursement total
        from catalog.tests.fabriques import marche_cm, zone
        from commissions.models import Commission
        from commissions.tests.outils import vente

        commande, _a = vente(marche_cm(), zone(marche_cm()), self.a1, sous_total=100000)
        from datetime import timedelta

        from django.utils import timezone

        tard = timezone.now() + timedelta(days=20)
        ledger.traiter_commande(commande.pk, maintenant=tard)
        total = services.soldes(self.a1)["disponible"]
        rembourser(commande, commande.total)
        sorties = simultanement(
            lambda: services.demander_retrait(self.a1.pk, total, "tout"),
            lambda: ledger.traiter_commande(commande.pk, maintenant=tard),
        )
        sans_erreur_inattendue(self, sorties)
        s = services.soldes(self.a1)
        for nature, valeur in s.items():
            self.assertGreaterEqual(valeur, 0, nature)
        self.assertEqual(rapprochement.rapprocher().critiques, [])
        self.assertTrue(Commission.objects.filter(commande=commande).exists())

    def test_callback_et_interrogation_simultanes_un_seul_reglement(self):
        from commissions.models import Ecriture
        from retraits.models import BeneficiaireRetrait

        from .outils import beneficiaire_verifie

        BeneficiaireRetrait.objects.filter(affilie=self.a1).update(statut="remplace")
        beneficiaire_verifie(self.a1, "+237655000001")  # scénario 01 : en attente puis succès
        d = self.approuvee(cle="cb")
        d = services.soumettre(d.pk, acteur=self.f2)
        self.assertEqual(d.statut, "en_attente")
        cle = d.tentatives.get().cle
        adaptateur.Simule.avancer(cle)
        corps, entetes = adaptateur.Simule.notification(cle, event_id="evt-1")
        sorties = simultanement(
            lambda: services.traiter_callback(corps, entetes),
            lambda: services.traiter_callback(corps, entetes),
            lambda: services.rafraichir(d.pk),
            lambda: services.interroger_en_cours(),
        )
        sans_erreur_inattendue(self, sorties)
        d.refresh_from_db()
        self.assertEqual(d.statut, "reussi")
        self.assertEqual(Ecriture.objects.filter(retrait_ref=d.reference, type="ret_regle").count(), 1)
        self.assertEqual(services.soldes(self.a1)["verse"], 9900)
        self.assertEqual(rapprochement.rapprocher().critiques, [])


class ConcurrenceRegularisation(TransactionTestCase):
    """R-70 : deux validations simultanées de la même régularisation ne créent qu'UNE écriture (pas de double débit)."""

    reset_sequences = False

    def test_validations_simultanees_une_seule_ecriture(self):
        from commissions.models import Ecriture
        from retraits.models import IncidentRetrait

        preparer(self, solde=30000, numero="+237655000002")
        f, f2, d = self.e["finance"], self.e["finance2"], self.e["direction"]
        demande, _c = services.demander_retrait(self.a1.pk, 10000, "r")
        services.revoir(demande.pk, acteur=f, accepter=True)
        services.approuver(demande.pk, acteur=d, accepter=True)
        demande = services.soumettre(demande.pk, acteur=f2)
        cle = demande.tentatives.get().cle
        adaptateur.Simule.avancer(cle)
        services.interroger_en_cours()
        adaptateur.Simule.avancer(cle, vers="success")
        services.appliquer_statut(demande.pk, adaptateur.adaptateur().consulter(cle=cle), tentative_cle=cle)
        incident = IncidentRetrait.objects.get(type="contradictoire")
        services.proposer_resolution(incident.pk, acteur=f, issue="regularise", preuve="Relevé prestataire du jour")
        sorties = simultanement(
            *[lambda a=a: services.valider_resolution(incident.pk, acteur=a) for a in (d, self.e["direction2"])]
        )
        sans_erreur_inattendue(self, sorties, attendues=("etat", "separation", "permission"))
        self.assertEqual(Ecriture.objects.filter(type="ret_regularise").count(), 1)
        self.assertEqual(rapprochement.rapprocher().critiques, [])
