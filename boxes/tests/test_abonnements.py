"""D05 — abonnements à renouvellement manuel : souscription, paiement, rappels, suspension, résiliation."""

from datetime import timedelta

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from boxes import services as bs
from boxes.models import Abonnement, Echeance, FormuleAbonnement, Periodicite, StatutAbonnement, ajouter_mois
from catalog.models import Nature, Variante
from catalog.tests.fabriques import marche_cm, produit_complet, zone
from customers.tests.test_comptes import inscrit
from operations.models import AuditEvent
from operations.outbox import traiter_file
from orders.models import Commande
from orders.tests.test_composition_d05 import creer_compose
from payments import services as paiements
from payments.models import TentativePaiement
from payments.tests.outils import prestataire_repond

ADRESSE = lambda z: {"nom": "Aïcha Ngono", "telephone": "+237699000000", "zone": z, "quartier": "Akwa", "repere": ""}  # noqa: E731


class BaseBox(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        self.zone = zone(self.marche, slug="douala-pilote")
        self.zone.quartiers = ["Akwa"]
        self.zone.save()
        self.a = produit_complet(slug="soin-a", sku="A-1", stock=20, montant=5000).variantes.get()
        self.b = produit_complet(slug="soin-b", sku="B-1", stock=20, montant=4000).variantes.get()
        self.c = produit_complet(slug="soin-c", sku="C-1", stock=20, montant=3000).variantes.get()
        from catalog.models import Produit

        Produit.objects.filter(slug__in=["soin-a", "soin-b", "soin-c"]).update(statut="publie")
        self.box = creer_compose(
            "box-mensuelle",
            "BX-1",
            [(self.a, 1, False), (self.b, 1, True), (self.c, 1, True)],
            montant=25000,
            nature=Nature.BOX,
            nb_choix=1,
        )
        self.mensuelle = FormuleAbonnement.objects.create(
            box=self.box.produit, libelle="Mensuelle", periodicite=Periodicite.MENSUELLE
        )
        self.trimestrielle = FormuleAbonnement.objects.create(
            box=self.box.produit, libelle="Trimestrielle", periodicite=Periodicite.TRIMESTRIELLE
        )
        self.nav, self.client_obj = inscrit()

    def souscrire(self, formule=None, selection=("B-1",), operateur="mtn"):
        return bs.souscrire(
            self.client_obj,
            formule or self.mensuelle,
            list(selection),
            {"message": "Cadeau"},
            ADRESSE(self.zone),
            operateur,
        )

    def payer(self, commande):
        t = commande.tentatives.get()
        paiements.initier(t)
        prestataire_repond(t, "complete")
        commande.refresh_from_db()

    def stock(self, v):
        v = Variante.objects.get(pk=v.pk)
        return v.stock_physique, v.stock_reserve


class SouscriptionTests(BaseBox):
    def test_souscription_cree_abonnement_echeance_et_commande_reservee(self):
        abonnement, echeance = self.souscrire()
        self.assertEqual((abonnement.statut, echeance.numero), (StatutAbonnement.EN_ATTENTE, 1))
        commande = echeance.commande
        self.assertEqual((commande.client, commande.total), (self.client_obj, 25000 + self.zone.frais))
        self.assertEqual({r.variante.sku: r.quantite for r in commande.reservations.all()}, {"A-1": 1, "B-1": 1})
        self.assertEqual(commande.lignes.get().selection, ["B-1"])
        self.assertEqual(commande.lignes.get().personnalisation, {"message": "Cadeau"})
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.ABONNEMENT).exists())

    def test_refus_selection_invalide_formule_inactive_et_doublon(self):
        for selection in ((), ("B-1", "C-1"), ("ZZZ",)):
            with self.assertRaises(bs.AbonnementRefuse):
                self.souscrire(selection=selection)
        self.mensuelle.actif = False
        self.mensuelle.save()
        with self.assertRaises(bs.AbonnementRefuse):
            self.souscrire()
        self.mensuelle.actif = True
        self.mensuelle.save()
        self.souscrire()
        with self.assertRaises(bs.AbonnementRefuse):
            self.souscrire(formule=self.trimestrielle)
        self.assertEqual(Abonnement.objects.count(), 1)

    def test_refus_operateur_invalide_et_compte_non_verifie(self):
        with self.assertRaises(bs.AbonnementRefuse):
            self.souscrire(operateur="paypal")
        from customers.models import Client

        non_verifie = Client.objects.create(email="nv@example.com")
        with self.assertRaises(bs.AbonnementRefuse):
            bs.souscrire(non_verifie, self.mensuelle, ["B-1"], {}, ADRESSE(self.zone), "mtn")
        self.assertEqual(Abonnement.objects.count(), 0)

    def test_stock_insuffisant_refuse_sans_abonnement_orphelin(self):
        Variante.objects.filter(pk=self.b.pk).update(stock_physique=0)
        with self.assertRaises(bs.AbonnementRefuse):
            self.souscrire()
        self.assertEqual((Abonnement.objects.count(), Commande.objects.count()), (0, 0))

    def test_box_non_publiee_ou_non_box_refusee(self):
        from catalog.models import Produit

        Produit.objects.filter(pk=self.box.produit_id).update(statut="brouillon")
        with self.assertRaises(bs.AbonnementRefuse):
            self.souscrire()


class PaiementEtSynchronisationTests(BaseBox):
    def test_premier_paiement_active_et_programme_la_suite(self):
        abonnement, echeance = self.souscrire()
        self.payer(echeance.commande)
        abonnement = bs.synchroniser(abonnement)
        self.assertEqual(abonnement.statut, StatutAbonnement.ACTIF)
        suivante = abonnement.echeances.get(numero=2)
        self.assertEqual(suivante.date_echeance, ajouter_mois(echeance.date_echeance, 1))
        self.assertEqual(abonnement.prochaine_echeance, suivante.date_echeance)
        self.assertEqual(suivante.statut, "a_venir")
        traiter_file()
        self.assertTrue(any("paiement confirmé" in m.subject for m in mail.outbox))
        self.assertEqual(self.stock(self.a), (19, 0))

    def test_synchronisation_idempotente(self):
        abonnement, echeance = self.souscrire()
        self.payer(echeance.commande)
        bs.synchroniser(abonnement)
        bs.synchroniser(abonnement)
        self.assertEqual(abonnement.echeances.count(), 2)
        self.assertEqual(Abonnement.objects.get().statut, StatutAbonnement.ACTIF)

    def test_trimestriel(self):
        abonnement, echeance = self.souscrire(formule=self.trimestrielle)
        self.payer(echeance.commande)
        abonnement = bs.synchroniser(abonnement)
        self.assertEqual(abonnement.echeances.get(numero=2).date_echeance, ajouter_mois(echeance.date_echeance, 3))

    def test_echec_du_premier_paiement_resilie_et_libere_le_stock(self):
        abonnement, echeance = self.souscrire()
        t = echeance.commande.tentatives.get()
        paiements.initier(t)
        prestataire_repond(t, "failed")
        bs.synchroniser(abonnement)
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.statut, StatutAbonnement.RESILIE)
        self.assertEqual(self.stock(self.a), (20, 0))

    def test_mois_courts(self):
        from datetime import date

        self.assertEqual(ajouter_mois(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(ajouter_mois(date(2028, 1, 31), 1), date(2028, 2, 29))
        self.assertEqual(ajouter_mois(date(2026, 11, 30), 3), date(2027, 2, 28))
        self.assertEqual(ajouter_mois(date(2026, 12, 15), 2), date(2027, 2, 15))


class RenouvellementManuelTests(BaseBox):
    def active(self, formule=None):
        abonnement, echeance = self.souscrire(formule)
        self.payer(echeance.commande)
        return bs.synchroniser(abonnement)

    def test_aucun_prelevement_automatique(self):
        abonnement = self.active()
        avant = (TentativePaiement.objects.count(), Commande.objects.count())
        echeance = abonnement.echeances.get(numero=2)
        bs.cycle(echeance.date_echeance + timedelta(days=1))
        bs.cycle(echeance.date_echeance + timedelta(days=30))
        self.assertEqual((TentativePaiement.objects.count(), Commande.objects.count()), avant)

    def test_rappel_envoye_une_seule_fois_et_au_bon_moment(self):
        abonnement = self.active()
        echeance = abonnement.echeances.get(numero=2)
        mail.outbox.clear()
        self.assertEqual(
            bs.cycle(echeance.date_echeance - timedelta(days=6))["rappels"], 0
        )  # trop tôt (rappel à 5 jours)
        self.assertEqual(bs.cycle(echeance.date_echeance - timedelta(days=5))["rappels"], 1)
        self.assertEqual(bs.cycle(echeance.date_echeance - timedelta(days=4))["rappels"], 0)  # idempotent
        traiter_file()
        rappel = next(m for m in mail.outbox if "échéance du" in m.subject)
        self.assertIn("MANUEL", rappel.body)
        self.assertIn("aucun prélèvement", rappel.body)

    def test_renouveler_trop_tot_refuse_puis_cree_la_commande_dans_la_fenetre(self):
        abonnement = self.active()
        with self.assertRaises(bs.AbonnementRefuse):
            bs.renouveler(abonnement)
        echeance = abonnement.echeances.get(numero=2)
        Echeance.objects.filter(pk=echeance.pk).update(date_echeance=timezone.localdate() + timedelta(days=3))
        commande = bs.renouveler(abonnement)
        self.assertEqual(commande.client, self.client_obj)
        self.assertEqual(bs.renouveler(abonnement).pk, commande.pk)  # pas de doublon tant qu'elle est en cours
        self.assertEqual(Commande.objects.count(), 2)
        self.payer(commande)
        abonnement = bs.synchroniser(abonnement)
        self.assertEqual(abonnement.echeances.count(), 3)

    def test_renouvellement_refuse_si_stock_epuise(self):
        abonnement = self.active()
        Echeance.objects.filter(abonnement=abonnement, numero=2).update(date_echeance=timezone.localdate())
        Variante.objects.filter(pk=self.a.pk).update(stock_physique=0)
        with self.assertRaises(bs.AbonnementRefuse):
            bs.renouveler(abonnement)

    def test_echeance_echouee_peut_etre_reglee_a_nouveau(self):
        abonnement = self.active()
        Echeance.objects.filter(abonnement=abonnement, numero=2).update(date_echeance=timezone.localdate())
        commande = bs.renouveler(abonnement)
        t = commande.tentatives.get()
        paiements.initier(t)
        prestataire_repond(t, "failed")
        commande.refresh_from_db()
        self.assertEqual(Echeance.objects.get(abonnement=abonnement, numero=2).statut, "impayee")
        nouvelle = bs.renouveler(abonnement)
        self.assertNotEqual(nouvelle.pk, commande.pk)

    def test_suspension_automatique_apres_le_delai_de_grace(self):
        abonnement = self.active()
        echeance = abonnement.echeances.get(numero=2)
        self.assertEqual(bs.cycle(echeance.date_echeance + timedelta(days=7))["suspensions"], 0)  # dans le délai
        self.assertEqual(bs.cycle(echeance.date_echeance + timedelta(days=8))["suspensions"], 1)
        abonnement.refresh_from_db()
        self.assertEqual((abonnement.statut, abonnement.motif_fin), (StatutAbonnement.SUSPENDU, "Échéance impayée"))
        traiter_file()
        self.assertTrue(any("suspendu" in m.subject for m in mail.outbox))

    def test_echeance_payee_a_temps_jamais_suspendue(self):
        abonnement = self.active()
        echeance = abonnement.echeances.get(numero=2)
        Echeance.objects.filter(pk=echeance.pk).update(date_echeance=timezone.localdate())
        self.payer(bs.renouveler(abonnement))
        bs.synchroniser(abonnement)
        self.assertEqual(bs.cycle(timezone.localdate() + timedelta(days=20))["suspensions"], 0)


class ActionsClientTests(BaseBox):
    def active(self):
        abonnement, echeance = self.souscrire()
        self.payer(echeance.commande)
        return bs.synchroniser(abonnement)

    def test_suspension_annule_la_commande_en_cours_et_libere_le_stock(self):
        abonnement = self.active()
        Echeance.objects.filter(abonnement=abonnement, numero=2).update(date_echeance=timezone.localdate())
        commande = bs.renouveler(abonnement)
        self.assertEqual(self.stock(self.a)[1], 1)
        bs.suspendre(abonnement)
        commande.refresh_from_db()
        self.assertIsNotNone(commande.annulee_le)
        self.assertEqual(self.stock(self.a)[1], 0)
        abonnement.refresh_from_db()
        self.assertEqual((abonnement.statut, abonnement.prochaine_echeance), (StatutAbonnement.SUSPENDU, None))
        self.assertTrue(all(e.statut == "annulee" for e in abonnement.echeances.filter(payee_le__isnull=True)))

    def test_reprise_cree_une_echeance_due_aujourdhui_a_regler(self):
        abonnement = self.active()
        bs.suspendre(abonnement)
        abonnement, echeance = bs.reprendre(abonnement)
        self.assertEqual((abonnement.statut, echeance.date_echeance), (StatutAbonnement.ACTIF, timezone.localdate()))
        commande = bs.renouveler(abonnement)
        self.payer(commande)
        self.assertEqual(bs.synchroniser(abonnement).statut, StatutAbonnement.ACTIF)

    def test_suspension_et_reprise_seulement_dans_le_bon_etat(self):
        abonnement, _e = self.souscrire()
        with self.assertRaises(bs.AbonnementRefuse):
            bs.suspendre(abonnement)  # pas encore actif
        abonnement = self.active_apres(abonnement)
        with self.assertRaises(bs.AbonnementRefuse):
            bs.reprendre(abonnement)  # actif : rien à reprendre

    def active_apres(self, abonnement):
        self.payer(abonnement.echeances.get(numero=1).commande)
        return bs.synchroniser(abonnement)

    def test_resiliation_definitive(self):
        abonnement = self.active()
        bs.resilier(abonnement)
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.statut, StatutAbonnement.RESILIE)
        with self.assertRaises(bs.AbonnementRefuse):
            bs.resilier(abonnement)
        with self.assertRaises(bs.AbonnementRefuse):
            bs.renouveler(abonnement)
        with self.assertRaises(bs.AbonnementRefuse):
            bs.reprendre(abonnement)
        traiter_file()
        self.assertTrue(any("résilié" in m.subject for m in mail.outbox))
        # un nouvel abonnement à la même Box redevient possible
        self.souscrire()

    def test_modification_s_applique_aux_echeances_a_venir_seulement(self):
        abonnement = self.active()
        deja = Commande.objects.get()
        bs.modifier(
            abonnement,
            selection=["C-1"],
            operateur="orange",
            formule=self.trimestrielle,
            adresse={"quartier": "Akwa", "repere": "Face pharmacie"},
        )
        abonnement.refresh_from_db()
        self.assertEqual(
            (abonnement.selection, abonnement.operateur, abonnement.formule, abonnement.repere),
            (["C-1"], "orange", self.trimestrielle, "Face pharmacie"),
        )
        deja.refresh_from_db()
        self.assertEqual(deja.lignes.get().selection, ["B-1"])  # commande déjà créée : inchangée

    def test_modification_invalide_refusee(self):
        abonnement = self.active()
        with self.assertRaises(bs.AbonnementRefuse):
            bs.modifier(abonnement, selection=["A-1"])
        with self.assertRaises(bs.AbonnementRefuse):
            bs.modifier(abonnement, operateur="paypal")
        autre_box = creer_compose("box-autre", "BX-2", [(self.a, 1, False)], nature=Nature.BOX)
        autre = FormuleAbonnement.objects.create(box=autre_box.produit, libelle="X", periodicite=Periodicite.MENSUELLE)
        with self.assertRaises(bs.AbonnementRefuse):
            bs.modifier(abonnement, formule=autre)

    def test_aucun_effet_sur_les_commandes_payees_a_la_resiliation(self):
        abonnement = self.active()
        commande = Commande.objects.get()
        bs.resilier(abonnement)
        commande.refresh_from_db()
        self.assertEqual((commande.statut_paiement, commande.annulee_le), ("paye", None))


@override_settings(NEVARYS_ABONNEMENT_GRACE_JOURS=0)
class GraceConfigurableTests(BaseBox):
    def test_delai_de_grace_configurable(self):
        abonnement, echeance = self.souscrire()
        self.payer(echeance.commande)
        abonnement = bs.synchroniser(abonnement)
        suivante = abonnement.echeances.get(numero=2)
        self.assertEqual(bs.cycle(suivante.date_echeance + timedelta(days=1))["suspensions"], 1)
