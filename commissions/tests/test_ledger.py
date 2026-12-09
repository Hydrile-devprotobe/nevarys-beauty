"""LOT 05 : ledger en partie double, règles versionnées, calcul, éligibilité, idempotence, cycle de vie."""

from datetime import timedelta

from django.contrib.auth.models import Permission
from django.db import IntegrityError, connection, transaction
from django.db.models import Q, Sum
from django.test import TestCase
from django.utils import timezone

from accounts.roles import DIRECTION
from accounts.tests.outils import creer_compte
from affiliation import cycle
from affiliation.models import AnomalieAffiliation, StatutAffilie
from commissions import rapprochement, services
from commissions.models import (
    Commission,
    Ecriture,
    LigneEcriture,
    NatureCompte,
    RegleCommission,
    TypeEcriture,
)
from commissions.protections import verifier_equilibre_maintenant

from .outils import programme, regle, rembourser, socle, vente


def equilibre_global():
    t = LigneEcriture.objects.aggregate(
        d=Sum("montant", filter=Q(sens="debit")), c=Sum("montant", filter=Q(sens="credit"))
    )
    return (t["d"] or 0) == (t["c"] or 0)


class Protections(TestCase):
    def setUp(self):
        socle(self)
        self.commande, _a = vente(self.marche, self.zone, self.a1)
        self.commission = services.traiter_commande(self.commande.pk)
        self.ecriture = Ecriture.objects.get(type=TypeEcriture.CALCUL)

    def test_ecritures_et_lignes_append_only(self):
        for requete in (
            lambda: Ecriture.objects.filter(pk=self.ecriture.pk).update(motif="falsifié"),
            lambda: Ecriture.objects.filter(pk=self.ecriture.pk).delete(),
            lambda: LigneEcriture.objects.filter(ecriture=self.ecriture).update(montant=1),
            lambda: LigneEcriture.objects.filter(ecriture=self.ecriture).delete(),
        ):
            with self.assertRaises(IntegrityError), transaction.atomic():
                requete()

    def test_vidage_refuse_hors_session_de_test(self):
        with self.assertRaises(IntegrityError), transaction.atomic(), connection.cursor() as c:
            c.execute("SET CONSTRAINTS ALL IMMEDIATE")  # aucun contrôle différé en suspens
            c.execute("SET LOCAL nevarys.vidage_test_autorise = 'non'")
            c.execute("TRUNCATE commissions_ligneecriture CASCADE")

    def test_ecriture_desequilibree_refusee_par_la_base(self):
        compte = services.compte(NatureCompte.CHARGE)
        with self.assertRaises(IntegrityError), transaction.atomic():
            e = Ecriture.objects.create(cle_evenement="test:deseq", type="calcul", motif="x", empreinte="0")
            LigneEcriture.objects.create(ecriture=e, compte=compte, sens="debit", montant=10)
            LigneEcriture.objects.create(ecriture=e, compte=compte, sens="credit", montant=9)
            verifier_equilibre_maintenant(connection)

    def test_ecriture_sans_ligne_refusee(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Ecriture.objects.create(cle_evenement="test:vide", type="calcul", motif="x", empreinte="0")
            verifier_equilibre_maintenant(connection)

    def test_montant_nul_negatif_ou_autre_devise_refuses(self):
        compte = services.compte(NatureCompte.CHARGE)
        for montant, devise in ((0, "XAF"), (10, "EUR")):
            with self.assertRaises(IntegrityError), transaction.atomic():
                e = Ecriture.objects.create(
                    cle_evenement=f"test:{montant}{devise}", type="calcul", motif="x", empreinte="0"
                )
                LigneEcriture.objects.create(ecriture=e, compte=compte, sens="debit", montant=montant, devise=devise)

    def test_service_refuse_une_ecriture_desequilibree(self):
        c = services.compte(NatureCompte.CHARGE)
        with self.assertRaises(services.IncoherenceEvenement):
            services.poster("t:1", "calcul", [(c, "debit", 10), (c, "credit", 9)], motif="x")

    def test_meme_cle_contenu_different_jamais_ecrasee(self):
        c = services.compte(NatureCompte.CHARGE)
        a = services.compte(NatureCompte.ATTENTE, self.a1)
        e1, cree = services.poster("t:idem", "calcul", [(c, "debit", 10), (a, "credit", 10)], motif="x")
        e2, cree2 = services.poster("t:idem", "calcul", [(c, "debit", 10), (a, "credit", 10)], motif="autre motif")
        self.assertEqual((e1.pk, cree, cree2), (e2.pk, True, False))
        with self.assertRaises(services.IncoherenceEvenement):
            services.poster("t:idem", "calcul", [(c, "debit", 11), (a, "credit", 11)], motif="x")
        self.assertEqual(LigneEcriture.objects.filter(ecriture=e1).count(), 2)


class Regles(TestCase):
    def setUp(self):
        socle(self)

    def test_regle_approuvee_immuable_et_jamais_supprimee(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            RegleCommission.objects.filter(pk=self.regle.pk).update(taux_pour_dix_mille=900)
        with self.assertRaises(IntegrityError), transaction.atomic():
            RegleCommission.objects.filter(pk=self.regle.pk).delete()

    def test_quatre_yeux_non_retroactivite_et_bornes(self):
        demain = timezone.now() + timedelta(days=1)
        with self.assertRaises(services.CommissionRefusee) as e:
            services.proposer_regle(
                self.e["finance"],
                version="X",
                taux_pour_dix_mille=500,
                delai_validation_jours=14,
                effet_le=timezone.now() - timedelta(days=1),
                motif="Hypothèse pilote rétroactive refusée",
            )
        self.assertEqual(e.exception.code, "retroactif")
        for taux in (0, 3001, 12.5):
            with self.assertRaises(services.CommissionRefusee):
                services.proposer_regle(
                    self.e["finance"],
                    version=f"T{taux}",
                    taux_pour_dix_mille=taux,
                    delai_validation_jours=14,
                    effet_le=demain,
                    motif="Hypothèse de taux hors bornes",
                )
        r = services.proposer_regle(
            self.e["finance"],
            version="H-2",
            taux_pour_dix_mille=750,
            delai_validation_jours=7,
            effet_le=demain,
            motif="Hypothèse pilote 7,5 % sur sept jours",
        )
        with self.assertRaises(services.CommissionRefusee) as e:
            services.approuver_regle(r.pk, acteur=self.e["finance2"])  # la Finance ne peut pas approuver
        self.assertEqual(e.exception.code, "permission")
        with self.assertRaises(services.CommissionRefusee) as e:  # séparation par rôle : la Direction n'en propose pas
            services.proposer_regle(
                self.e["direction"],
                version="H-3D",
                taux_pour_dix_mille=300,
                delai_validation_jours=7,
                effet_le=demain,
                motif="Hypothèse proposée par la Direction",
            )
        self.assertEqual(e.exception.code, "permission")
        cumul = creer_compte(email="cumul@nevarys.test", role=DIRECTION)  # compte doté des deux droits (cas limite)
        cumul.user_permissions.add(Permission.objects.get(codename="proposer_regles_commission"))
        cumul = type(cumul).objects.get(pk=cumul.pk)  # vide le cache des permissions
        r2 = services.proposer_regle(
            cumul,
            version="H-3",
            taux_pour_dix_mille=300,
            delai_validation_jours=7,
            effet_le=demain,
            motif="Hypothèse proposée par la Direction",
        )
        with self.assertRaises(services.CommissionRefusee) as e:
            services.approuver_regle(r2.pk, acteur=cumul)
        self.assertEqual(e.exception.code, "separation")
        services.approuver_regle(r.pk, acteur=self.e["direction"])
        r.refresh_from_db()
        self.assertEqual((r.statut, r.approuvee_par_id), ("approuvee", self.e["direction"].pk))
        self.assertEqual(r.taux_affiche, "7,50 %")

    def test_regle_applicable_et_retrait_non_retroactif(self):
        maintenant = timezone.now()
        self.assertEqual(services.regle_applicable(maintenant), self.regle)
        self.assertIsNone(services.regle_applicable(maintenant - timedelta(days=60)))
        services.retirer_regle(self.regle.pk, acteur=self.e["direction"], motif="Fin de l'hypothèse pilote")
        self.assertIsNone(services.regle_applicable(timezone.now() + timedelta(seconds=1)))
        self.assertEqual(services.regle_applicable(maintenant - timedelta(days=1)), self.regle)


class Calcul(TestCase):
    def setUp(self):
        socle(self)

    def test_arrondi_plafond_et_jamais_de_float(self):
        r = regle(self.e["finance"], self.e["direction"], version="H-ARR", taux=333)
        self.assertEqual(services.calculer_montant(10001, r), 333)  # 333,0333 → 333
        r2 = regle(self.e["finance"], self.e["direction"], version="H-PP", taux=333, arrondi="plus_proche")
        self.assertEqual(services.calculer_montant(10015, r2), 333)  # 333,4995 → 333
        self.assertEqual(services.calculer_montant(10016, r2), 334)  # 333,5328 → 334
        r3 = regle(self.e["finance"], self.e["direction"], version="H-PL", taux=1000, plafond_par_vente=500)
        self.assertEqual(services.calculer_montant(100000, r3), 500)
        self.assertEqual(services.calculer_montant(0, r3), 0)
        self.assertIsInstance(services.calculer_montant(12345, self.regle), int)

    def test_base_nette_hypotheses_configurables(self):
        commande, _a = vente(
            self.marche, self.zone, self.a1, sous_total=20000, remise=2000, frais=1500, taxes=1000, carte=3000
        )
        # 20000 − 2000 − 3000 (carte) − 1000 (taxes), livraison exclue
        self.assertEqual(services.base_eligible(commande, self.regle), 14000)
        r = regle(
            self.e["finance"],
            self.e["direction"],
            version="H-BASE",
            inclure_livraison=True,
            base_hors_taxes=False,
            exclure_carte_cadeau=False,
        )
        self.assertEqual(services.base_eligible(commande, r), 19500)

    def test_commission_calculee_en_attente_avec_ecriture_equilibree(self):
        commande, attribution = vente(self.marche, self.zone, self.a1, sous_total=20000)
        c = services.traiter_commande(commande.pk)
        self.assertEqual(
            (c.statut, c.montant_initial, c.montant_net, c.base_initiale), ("en_attente", 1000, 1000, 20000)
        )
        self.assertEqual(c.affilie, self.a1)
        self.assertEqual(c.regle, self.regle)
        self.assertEqual(c.disponible_a_partir_du, c.eligible_le + timedelta(days=14))
        e = Ecriture.objects.get(commission=c)
        self.assertEqual(
            (e.type, e.commande, e.attribution, e.regle, e.simulation),
            ("calcul", commande, attribution, self.regle, True),
        )
        self.assertEqual(services.soldes_affilie(self.a1)[NatureCompte.ATTENTE], 1000)
        self.assertTrue(equilibre_global())

    def test_rejouer_le_traitement_ne_double_jamais(self):
        commande, _a = vente(self.marche, self.zone, self.a1)
        for _i in range(3):
            services.traiter_commande(commande.pk)
        self.assertEqual(Commission.objects.count(), 1)
        self.assertEqual(Ecriture.objects.count(), 1)
        self.assertEqual(services.traiter_tout()["traitees"], 1)
        self.assertEqual(Ecriture.objects.count(), 1)

    def test_aucune_commission_sans_programme_sans_regle_ou_vente_ineligible(self):
        programme(False)
        c, _a = vente(self.marche, self.zone, self.a1)
        self.assertIsNone(services.traiter_commande(c.pk))
        programme(True)
        cas = {
            "non_livree": vente(self.marche, self.zone, self.a1, livree=False)[0],
            "paiement_non_verifie": vente(self.marche, self.zone, self.a1, payee=False)[0],
            "attribution_non_figee": vente(self.marche, self.zone, self.a1, figee=False)[0],
        }
        annulee = vente(self.marche, self.zone, self.a1)[0]
        annulee.annulee_le = timezone.now()
        annulee.save(update_fields=["annulee_le"])
        cas["annulee_ou_numerique"] = annulee
        for motif, commande in cas.items():
            self.assertEqual(services.eligibilite(commande).motif, motif)
            self.assertIsNone(services.traiter_commande(commande.pk), motif)
        sans_regle = vente(self.marche, self.zone, self.a1, quand=timezone.now() - timedelta(days=60))[0]
        self.assertIsNone(services.traiter_commande(sans_regle.pk))  # avant l'effet de la règle : jamais rétroactif
        self.assertEqual(Commission.objects.count(), 0)  # programme coupé puis ventes inéligibles : aucune

    def test_encaissement_a_la_livraison_rapproche_seulement(self):
        from livraisons.models import Encaissement, StatutEncaissement

        commande, _a = vente(self.marche, self.zone, self.a1, payee=False)
        enc = Encaissement.objects.create(
            commande=commande, montant_du=commande.total, statut=StatutEncaissement.VERIFIE
        )
        self.assertEqual(services.eligibilite(commande).motif, "paiement_non_verifie")
        Encaissement.objects.filter(pk=enc.pk).update(statut=StatutEncaissement.ECART_CLOS, rapproche_le=timezone.now())
        commande.refresh_from_db()
        self.assertEqual(services.eligibilite(commande).motif, "paiement_non_verifie")  # écart clos ≠ paiement
        Encaissement.objects.filter(pk=enc.pk).update(statut=StatutEncaissement.RAPPROCHE)
        commande = type(commande).objects.get(pk=commande.pk)
        self.assertTrue(services.eligibilite(commande).eligible)


class CycleDeVie(TestCase):
    def setUp(self):
        socle(self)
        self.commande, self.attribution = vente(self.marche, self.zone, self.a1, sous_total=20000)
        self.c = services.traiter_commande(self.commande.pk)

    def plus_tard(self, jours=15):
        return timezone.now() + timedelta(days=jours)

    def test_validation_apres_delai_seulement(self):
        services.traiter_commande(self.commande.pk, maintenant=timezone.now() + timedelta(days=5))
        self.c.refresh_from_db()
        self.assertEqual(self.c.statut, "en_attente")
        services.traiter_commande(self.commande.pk, maintenant=self.plus_tard())
        self.c.refresh_from_db()
        self.assertEqual(self.c.statut, "disponible")
        soldes = services.soldes_affilie(self.a1)
        self.assertEqual((soldes[NatureCompte.ATTENTE], soldes[NatureCompte.DISPONIBLE]), (0, 1000))
        services.traiter_commande(self.commande.pk, maintenant=self.plus_tard(20))
        self.assertEqual(Ecriture.objects.filter(type="validation").count(), 1)

    def test_affilie_suspendu_validation_suspendue_sans_sanction_puis_reprise(self):
        cycle.decider(self.a1.pk, acteur=self.e["direction"], action="suspendre", motif="Signalement à examiner")
        services.traiter_commande(self.commande.pk, maintenant=self.plus_tard())
        self.c.refresh_from_db()
        self.assertEqual((self.c.statut, self.c.montant_net), ("en_attente", 1000))  # rien n'est retiré
        self.assertTrue(self.c.validation_bloquee)
        self.assertTrue(AnomalieAffiliation.objects.filter(type="validation_suspendue").exists())
        cycle.decider(self.a1.pk, acteur=self.e["direction"], action="reactiver", motif="Signalement levé après examen")
        services.traiter_commande(self.commande.pk, maintenant=self.plus_tard())
        self.c.refresh_from_db()
        self.assertEqual((self.c.statut, self.c.validation_bloquee), ("disponible", ""))

    def test_remboursement_partiel_avant_puis_apres_validation(self):
        rembourser(self.commande, 4000)
        services.traiter_commande(self.commande.pk)
        self.c.refresh_from_db()
        self.assertEqual(self.c.montant_net, 800)  # 16000 × 5 %
        services.traiter_commande(self.commande.pk, maintenant=self.plus_tard())
        self.c.refresh_from_db()
        self.assertEqual((self.c.statut, self.c.montant_net), ("disponible", 800))
        rembourser(self.commande, 6000)
        services.traiter_commande(self.commande.pk, maintenant=self.plus_tard())
        self.c.refresh_from_db()
        self.assertEqual((self.c.statut, self.c.montant_net), ("disponible", 500))
        self.assertEqual(services.soldes_affilie(self.a1)[NatureCompte.DISPONIBLE], 500)
        self.assertEqual(Ecriture.objects.filter(type="reduction").count(), 2)
        self.assertTrue(equilibre_global())

    def test_remboursement_echoue_reprise_puis_total_annulation(self):
        r = rembourser(self.commande, 10000)
        services.traiter_commande(self.commande.pk)
        self.c.refresh_from_db()
        self.assertEqual(self.c.montant_net, 500)
        type(r).objects.filter(pk=r.pk).update(statut="echoue")
        services.traiter_commande(self.commande.pk)
        self.c.refresh_from_db()
        self.assertEqual(self.c.montant_net, 1000)
        self.assertTrue(Ecriture.objects.filter(type="reprise").exists())
        rembourser(self.commande, 20000)
        services.traiter_commande(self.commande.pk)
        self.c.refresh_from_db()
        self.assertEqual((self.c.statut, self.c.montant_net), ("annulee", 0))
        annulation = Ecriture.objects.get(type="annulation")
        self.assertEqual(annulation.compensee.type, "calcul")  # écriture compensatoire référencée

    def test_deux_cycles_remboursement_echoue_puis_reussi_toujours_imputes(self):
        """Revue fraude n° 1 : la même transition (1 000 → 800) peut se reproduire ; elle est écrite chaque fois."""
        for _cycle in range(2):
            r = rembourser(self.commande, 4000)
            services.traiter_commande(self.commande.pk)
            self.c.refresh_from_db()
            self.assertEqual(self.c.montant_net, 800)
            type(r).objects.filter(pk=r.pk).update(statut="echoue")
            services.traiter_commande(self.commande.pk)
            self.c.refresh_from_db()
            self.assertEqual(self.c.montant_net, 1000)
        rembourser(self.commande, 4000)
        services.traiter_commande(self.commande.pk)
        self.c.refresh_from_db()
        self.assertEqual(self.c.montant_net, 800)
        self.assertEqual(Ecriture.objects.filter(type="reduction").count(), 3)
        self.assertFalse(rapprochement.rapprocher().constats)

    def test_annulation_de_la_commande_apres_validation_compensee(self):
        services.traiter_commande(self.commande.pk, maintenant=self.plus_tard())
        self.commande.annulee_le = timezone.now()
        self.commande.save(update_fields=["annulee_le"])
        services.traiter_commande(self.commande.pk, maintenant=self.plus_tard())
        self.c.refresh_from_db()
        self.assertEqual((self.c.statut, self.c.montant_net), ("annulee", 0))
        self.assertEqual(sum(services.soldes_affilie(self.a1).values()), 0)
        self.assertEqual(self.c.historique.count(), 3)  # calcul, validation, annulation
        self.assertFalse(rapprochement.rapprocher().critiques)

    def test_arret_sur_suspend_les_validations(self):
        p = programme()
        p.bloque_par_rapprochement = True
        p.save()
        services.traiter_commande(self.commande.pk, maintenant=self.plus_tard())
        self.c.refresh_from_db()
        self.assertEqual(self.c.statut, "en_attente")

    def test_signal_de_velocite_sans_sanction(self):
        p = programme()
        p.seuil_velocite_24h = 1
        p.save()
        vente(self.marche, self.zone, self.a1)
        c2, _a = vente(self.marche, self.zone, self.a1)
        services.traiter_commande(c2.pk)
        self.assertTrue(AnomalieAffiliation.objects.filter(type="velocite").exists())
        self.assertEqual(Commission.objects.filter(affilie=self.a1).count(), 2)  # aucun blocage automatique


class Corrections(TestCase):
    def setUp(self):
        socle(self)
        self.commande, self.attribution = vente(self.marche, self.zone, self.a1, sous_total=20000)
        self.c = services.traiter_commande(self.commande.pk)

    def demander(self, nouvel=None, par=None):
        return services.demander_correction(
            self.attribution.pk,
            getattr(nouvel, "pk", None),
            acteur=par or self.e["ventes"],
            motif="Le client cite le lien de la seconde affiliée, capture erronée",
            preuve="Appel CA-2026-001",
        )

    def test_quatre_yeux_puis_compensation_et_nouvelle_commission_sans_double_beneficiaire(self):
        services.traiter_commande(self.commande.pk, maintenant=timezone.now() + timedelta(days=15))  # déjà validée
        correction = self.demander(self.a2)
        with self.assertRaises(services.CommissionRefusee):
            services.decider_correction(correction.pk, acteur=self.e["ventes"], approuver=True)  # sans permission
        services.decider_correction(correction.pk, acteur=self.e["finance"], approuver=True)
        self.c.refresh_from_db()
        self.assertEqual((self.c.statut, self.c.montant_net), ("annulee", 0))
        nouvelle = Commission.objects.get(commande=self.commande, statut="en_attente")
        self.assertEqual((nouvelle.affilie, nouvelle.generation, nouvelle.montant_net), (self.a2, 2, 1000))
        self.attribution.refresh_from_db()
        self.assertEqual(self.attribution.affilie, self.a1)  # l'attribution d'origine n'est jamais réécrite
        self.assertEqual(Commission.objects.filter(commande=self.commande, montant_net__gt=0).count(), 1)
        self.assertFalse(rapprochement.rapprocher().critiques)

    def test_retrait_sans_nouvel_affilie_et_refus_motive(self):
        correction = self.demander(None)
        with self.assertRaises(services.CommissionRefusee) as e:
            services.decider_correction(correction.pk, acteur=self.e["finance"], approuver=False, motif="")
        self.assertEqual(e.exception.code, "motif")
        services.decider_correction(correction.pk, acteur=self.e["finance"], approuver=True)
        self.c.refresh_from_db()
        self.assertEqual(self.c.statut, "annulee")
        self.assertFalse(Commission.objects.exclude(statut="annulee").exists())

    def test_demandeur_ne_decide_pas_et_une_seule_demande_en_attente(self):
        correction = self.demander(self.a2, par=self.e["finance"])
        with self.assertRaises(services.CommissionRefusee) as e:
            services.decider_correction(correction.pk, acteur=self.e["finance"], approuver=True)
        self.assertEqual(e.exception.code, "separation")
        with self.assertRaises(services.CommissionRefusee) as e:
            self.demander(self.a2)
        self.assertEqual(e.exception.code, "attente")

    def test_affilie_suspendu_ne_recoit_pas_de_correction(self):
        cycle.decider(self.a2.pk, acteur=self.e["direction"], action="suspendre", motif="Signalement à examiner")
        with self.assertRaises(services.CommissionRefusee) as e:
            self.demander(self.a2)
        self.assertEqual(e.exception.code, "affilie")
        self.assertEqual(StatutAffilie.SUSPENDU, type(self.a2).objects.get(pk=self.a2.pk).statut)


class SqlFige(TestCase):
    """Revue architecture n° 11 : le SQL des migrations reste identique à celui documenté dans protections.py."""

    def test_sql_des_migrations_identique_a_protections(self):
        import importlib

        from commissions import protections

        m1 = importlib.import_module("commissions.migrations.0001_lot05_commissions")
        m2 = importlib.import_module("commissions.migrations.0002_lot05_revues")
        self.assertEqual(m1.SQL_INSTALLER, protections.SQL_INSTALLER)
        self.assertEqual(m2.SQL_REVUE_INSTALLER, protections.SQL_REVUE_INSTALLER)
