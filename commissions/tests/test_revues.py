"""LOT 05 — tests des corrections issues des revues indépendantes (sécurité, architecture, comptabilité, fraude, UX).

Données FICTIVES ; les taux et délais sont des hypothèses de test, pas des décisions commerciales."""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse as _reverse
from django.utils import timezone

from accounts.tests.outils import client_workshop, connecter
from affiliation import cycle, recuperation
from affiliation.models import DefiAffilie
from commissions import services
from commissions.models import Commission, Ecriture

from .outils import regle, rembourser, socle, vente


def url_detail(pk):
    return _reverse("workshop:commission", args=[pk], urlconf="nevarys.urls_workshop")


class ExemplesDuDossierB(TestCase):
    """Les exemples chiffrés du dossier d'arbitrage (section 3) sont reproduits à l'identique."""

    def setUp(self):
        socle(self)

    def test_e2_remise_taxes_et_carte_cadeau(self):
        commande, _a = vente(self.marche, self.zone, self.a1, sous_total=20000, remise=2000, carte=3000, taxes=1000)
        c = services.traiter_commande(commande.pk)
        self.assertEqual((c.base_initiale, c.montant_initial, c.montant_net), (14000, 700, 700))

    def test_e7_remboursement_total_puis_echoue_nouvelle_generation(self):
        commande, _a = vente(self.marche, self.zone, self.a1)
        premiere = services.traiter_commande(commande.pk)
        remboursement = rembourser(commande, 20000)
        services.traiter_commande(commande.pk)
        premiere.refresh_from_db()
        self.assertEqual((premiere.statut, premiere.montant_net), ("annulee", 0))
        type(remboursement).objects.filter(pk=remboursement.pk).update(statut="echoue")
        seconde = services.traiter_commande(commande.pk)
        self.assertNotEqual(seconde.pk, premiere.pk)
        self.assertEqual((seconde.statut, seconde.montant_net), ("en_attente", 1000))
        self.assertEqual(Commission.objects.filter(commande=commande).exclude(statut="annulee").count(), 1)
        self.assertEqual(services.soldes_affilie(self.a1)["attente"], 1000)  # ledger et projection concordent


class GelQuatreYeux(TestCase):
    def setUp(self):
        socle(self)
        self.commande, _a = vente(self.marche, self.zone, self.a1)
        self.c = services.traiter_commande(self.commande.pk)

    def test_gel_bloque_la_validation_et_se_leve_par_une_autre_personne(self):
        with self.assertRaises(services.CommissionRefusee) as e:
            services.geler_commission(self.c.pk, acteur=self.e["finance"], motif="court")
        self.assertEqual(e.exception.code, "motif")
        services.geler_commission(self.c.pk, acteur=self.e["finance"], motif="Vérification d'une vente atypique")
        with self.assertRaises(services.CommissionRefusee) as e:
            services.geler_commission(self.c.pk, acteur=self.e["finance2"], motif="Deuxième gel sans objet ici")
        self.assertEqual(e.exception.code, "etat")
        plus_tard = timezone.now() + timedelta(days=30)
        services.traiter_commande(self.commande.pk, maintenant=plus_tard)
        self.c.refresh_from_db()
        self.assertEqual(self.c.statut, "en_attente")  # gelée : aucune validation
        with self.assertRaises(services.CommissionRefusee) as e:
            services.degeler_commission(self.c.pk, acteur=self.e["finance"], motif="Levée par l'auteur du gel")
        self.assertEqual(e.exception.code, "separation")
        with self.assertRaises(services.CommissionRefusee) as e:
            services.degeler_commission(self.c.pk, acteur=self.e["ventes"], motif="Levée par un rôle non habilité")
        self.assertEqual(e.exception.code, "permission")
        services.degeler_commission(self.c.pk, acteur=self.e["finance2"], motif="Vérification faite, vente conforme")
        with self.assertRaises(services.CommissionRefusee) as e:
            services.degeler_commission(self.c.pk, acteur=self.e["finance2"], motif="Deuxième levée sans objet")
        self.assertEqual(e.exception.code, "etat")
        services.traiter_commande(self.commande.pk, maintenant=plus_tard)
        self.c.refresh_from_db()
        self.assertEqual(self.c.statut, "disponible")

    def test_gel_et_degel_depuis_l_ecran_detail_avec_confirmation(self):
        url = url_detail(self.c.pk)
        f = client_workshop()
        connecter(f, self.e["finance"])
        motif = "Vérification de cette vente atypique"
        f.post(url, {"action": "geler", "motif": motif})  # sans « Je confirme »
        self.c.refresh_from_db()
        self.assertIsNone(self.c.gelee_le)
        f.post(url, {"action": "geler", "motif": motif, "confirme": "oui"})
        self.c.refresh_from_db()
        self.assertIsNotNone(self.c.gelee_le)
        page = f.get(url)
        self.assertContains(page, motif)
        f2 = client_workshop()
        connecter(f2, self.e["finance2"])
        f2.post(url, {"action": "degeler", "motif": "Vérification faite, vente conforme", "confirme": "oui"})
        self.c.refresh_from_db()
        self.assertIsNone(self.c.gelee_le)


class RegleALaDateDeFigement(TestCase):
    def setUp(self):
        socle(self)

    def test_une_regle_posterieure_a_la_vente_ne_s_applique_pas(self):
        # vente figée il y a 10 jours sous la règle de test (5 %) ; une règle à 10 % prend effet il y a 2 jours
        commande, attribution = vente(self.marche, self.zone, self.a1, quand=timezone.now() - timedelta(days=10))
        type(attribution).objects.filter(pk=attribution.pk).update(fige_le=timezone.now() - timedelta(days=10))
        regle(
            self.e["finance"],
            self.e["direction"],
            version="H-POST",
            taux=1000,
            effet=timezone.now() - timedelta(days=2),
        )
        c = services.traiter_commande(commande.pk)
        self.assertEqual((c.regle_id, c.montant_initial), (self.regle.pk, 1000))


class DefisInvalidesALaSuspension(TestCase):
    def setUp(self):
        socle(self)

    def test_suspension_invalide_liens_et_codes_en_attente(self):
        recuperation.envoyer_code_telephone(self.a1)
        self.assertTrue(DefiAffilie.objects.filter(affilie=self.a1, invalide_le__isnull=True).exists())
        cycle.decider(self.a1.pk, acteur=self.e["direction"], action="suspendre", motif="Vérification en cours")
        self.assertFalse(
            DefiAffilie.objects.filter(affilie=self.a1, utilise_le__isnull=True, invalide_le__isnull=True).exists()
        )


class ReferenceTechniqueAuDetail(TestCase):
    def setUp(self):
        socle(self)
        self.commande, _a = vente(self.marche, self.zone, self.a1)
        self.c = services.traiter_commande(self.commande.pk)

    def test_reduction_porte_la_reference_de_sa_source(self):
        rembourser(self.commande, 4000)
        services.traiter_commande(self.commande.pk)
        reduction = Ecriture.objects.get(commission=self.c, type="reduction")
        self.assertTrue(reduction.reference_source)
        self.assertEqual(Ecriture.objects.get(commission=self.c, type="calcul").reference_source, "")
        f = client_workshop()
        connecter(f, self.e["finance"])
        page = f.get(url_detail(self.c.pk))
        self.assertContains(page, "Référence technique")
        self.assertContains(page, reduction.reference_source)
