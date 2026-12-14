"""LOT 06 — corrections de la revue indépendante : séparation, incidents bloquants, rejet d'un approuvé, bornes,
proposition non écrasable, rapprochement renforcé, comptes immuables."""

from django.db import IntegrityError, transaction
from django.test import TestCase

from commissions import rapprochement
from commissions import services as ledger
from commissions.models import Compte, Ecriture, Sens, TypeEcriture
from commissions.services import CommissionRefusee
from payments.fournisseurs.base import ErreurDefinitive  # noqa: F401
from retraits import adaptateur, services
from retraits.adaptateur import StatutDecaissement
from retraits.models import DemandeRetrait, IncidentRetrait, PayoutSimule

from .outils import beneficiaire_verifie, preparer


class Base(TestCase):
    numero = "+237655000000"

    def setUp(self):
        preparer(self, numero=self.numero)
        self.f, self.f2, self.d, self.d2 = (
            self.e["finance"],
            self.e["finance2"],
            self.e["direction"],
            self.e["direction2"],
        )

    def approuvee(self, montant=10000, cle="r"):
        d, _c = services.demander_retrait(self.a1.pk, montant, cle)
        services.revoir(d.pk, acteur=self.f, accepter=True)
        services.approuver(d.pk, acteur=self.d, accepter=True)
        return DemandeRetrait.objects.get(pk=d.pk)

    def critiques(self):
        return {c.code for c in rapprochement.rapprocher().critiques}


class Separation(Base):
    def test_le_relecteur_ne_soumet_pas_et_la_base_le_refuse_aussi(self):
        d = self.approuvee()
        with self.assertRaises(CommissionRefusee) as e:
            services.soumettre(d.pk, acteur=self.f)
        self.assertEqual(e.exception.code, "separation")
        with self.assertRaises(IntegrityError), transaction.atomic():
            DemandeRetrait.objects.filter(pk=d.pk).update(soumis_par=self.f)  # contrainte retrait_revue_neq_soumission

    def test_compte_du_personnel_portant_l_email_de_l_affilie_ne_decide_pas_pour_lui(self):
        from accounts.roles import FINANCE
        from accounts.tests.outils import creer_compte

        d, _c = services.demander_retrait(self.a1.pk, 5000, "conf")
        complice = creer_compte(email=self.a1.email, role=FINANCE)
        with self.assertRaises(CommissionRefusee) as e:
            services.revoir(d.pk, acteur=complice, accepter=True)
        self.assertEqual(e.exception.code, "separation")


class RejetEtBeneficiaire(Base):
    def test_demande_approuvee_dont_le_beneficiaire_a_change_peut_etre_rejetee_fonds_liberes(self):
        d = self.approuvee()
        from retraits.models import BeneficiaireRetrait

        BeneficiaireRetrait.objects.update(statut="remplace")
        beneficiaire_verifie(self.a1, "+237677000000", "orange")
        with self.assertRaises(CommissionRefusee) as e:
            services.soumettre(d.pk, acteur=self.f2)
        self.assertEqual(e.exception.code, "beneficiaire")
        with self.assertRaises(CommissionRefusee):
            services.rejeter(d.pk, acteur=self.f, motif="Bénéficiaire changé")  # la Finance ne rejette pas un approuvé
        with self.assertRaises(CommissionRefusee):
            services.rejeter(d.pk, acteur=self.d, motif="court")
        services.rejeter(d.pk, acteur=self.d, motif="Bénéficiaire changé après approbation")
        d.refresh_from_db()
        s = services.soldes(self.a1)
        self.assertEqual((d.statut, s["reserve"], s["disponible"]), ("rejete", 0, 50000))
        self.assertEqual(self.critiques(), set())
        with self.assertRaises(CommissionRefusee):  # déjà clos
            services.rejeter(d.pk, acteur=self.d, motif="Rejet répété sans objet")


class IncidentsBloquants(Base):
    numero = "+237655000002"  # scénario 02 : échec définitif

    def test_succes_tardif_sur_retrait_libere_bloque_les_nouveaux_retraits_jusqu_au_classement_a_quatre_yeux(self):
        d = services.soumettre(self.approuvee().pk, acteur=self.f2)
        cle = d.tentatives.get().cle
        adaptateur.Simule.avancer(cle)  # failed
        services.interroger_en_cours()
        d.refresh_from_db()
        self.assertEqual(d.statut, "echec")
        adaptateur.Simule.avancer(
            cle, vers="success"
        )  # le prestataire change d'avis : les fonds libérés + argent versé
        services.interroger_en_cours()  # rien à interroger (retrait clos) : on applique la lecture explicitement
        services.appliquer_statut(d.pk, adaptateur.adaptateur().consulter(cle=cle), tentative_cle=cle)
        incident = IncidentRetrait.objects.get(type="contradictoire")
        self.assertIn("succes_sur_retrait_libere", self.critiques())  # critique, pas un simple avertissement
        with self.assertRaises(CommissionRefusee) as e:  # double sortie impossible tant que l'incident est ouvert
            services.demander_retrait(self.a1.pk, 2000, "nouveau")
        self.assertEqual(e.exception.code, "incident")
        with self.assertRaises(CommissionRefusee):  # « verse » ne convient pas à un retrait clos
            services.proposer_resolution(incident.pk, acteur=self.f, issue="verse", preuve="Relevé prestataire du jour")
        services.proposer_resolution(
            incident.pk, acteur=self.f, issue="classe", preuve="Régularisation manuelle ouverte, ticket 42"
        )
        with self.assertRaises(CommissionRefusee) as e:  # une proposition ouverte n'est pas écrasable
            services.proposer_resolution(
                incident.pk, acteur=self.d, issue="classe", preuve="Seconde proposition concurrente"
            )
        self.assertEqual(e.exception.code, "deja")
        with self.assertRaises(CommissionRefusee) as e:  # la validation porte la proposition réellement lue
            services.valider_resolution(incident.pk, acteur=self.d, version="classe:0")
        self.assertEqual(e.exception.code, "version")
        incident.refresh_from_db()
        services.valider_resolution(incident.pk, acteur=self.d, version=services.version_proposition(incident))
        d.refresh_from_db()
        self.assertEqual(d.statut, "echec")  # aucun mouvement de fonds : régularisation hors de cet écran
        services.demander_retrait(self.a1.pk, 2000, "apres")  # débloqué


class RegularisationSuccesTardif(Base):
    """R-70 : succès tardif sur un échec définitif, régularisé à quatre yeux sur preuve relue, idempotent, rapproché."""

    numero = "+237655000002"

    def echec_puis_succes_tardif(self):
        d = services.soumettre(self.approuvee().pk, acteur=self.f2)
        cle = d.tentatives.get().cle
        adaptateur.Simule.avancer(cle)  # failed
        services.interroger_en_cours()
        d.refresh_from_db()
        self.assertEqual(d.statut, "echec")
        adaptateur.Simule.avancer(cle, vers="success")
        services.appliquer_statut(d.pk, adaptateur.adaptateur().consulter(cle=cle), tentative_cle=cle)
        return d, IncidentRetrait.objects.get(type="contradictoire"), cle

    def regulariser(self, incident):
        services.proposer_resolution(
            incident.pk, acteur=self.f, issue="regularise", preuve="Relevé prestataire du jour"
        )
        incident.refresh_from_db()
        return services.valider_resolution(incident.pk, acteur=self.d, version=services.version_proposition(incident))

    def test_fonds_encore_disponibles_versé_et_frais_constates_sans_double_debit(self):
        d, incident, _cle = self.echec_puis_succes_tardif()
        avant = services.soldes(self.a1)
        self.assertEqual(avant["disponible"], 50000)
        self.assertIn("succes_sur_retrait_libere", self.critiques())
        self.regulariser(incident)
        apres = services.soldes(self.a1)
        self.assertEqual((apres["disponible"], apres["verse"]), (40000, 9900))  # brut 10000 = net 9900 + frais 100
        d.refresh_from_db()
        self.assertEqual(d.statut, "echec")  # l'état d'origine et la preuve restent intacts
        self.assertEqual(self.critiques(), set())
        # idempotence : une seconde régularisation n'est ni possible ni générée
        with self.assertRaises(CommissionRefusee):
            self.regulariser(incident)
        self.assertEqual(Ecriture.objects.filter(type="ret_regularise").count(), 1)
        services.demander_retrait(self.a1.pk, 2000, "apres")  # le blocage de l'incident est levé

    def test_fonds_deja_depenses_creance_jamais_de_disponible_negatif(self):
        d, incident, _cle = self.echec_puis_succes_tardif()
        compte = ledger.compte  # dépense du disponible (réduction) : il ne reste que 4000 XAF
        dispo = Compte.objects.get(nature="disponible", affilie=self.a1)
        ledger.poster(
            "test:depense",
            TypeEcriture.REDUCTION,
            [(dispo, Sens.DEBIT, 46000), (compte("charge"), Sens.CREDIT, 46000)],
            motif="Dépense fictive du disponible",
        )
        self.assertEqual(services.soldes(self.a1)["disponible"], 4000)
        self.regulariser(incident)
        s = services.soldes(self.a1)
        self.assertEqual((s["disponible"], s["verse"]), (0, 9900))
        creance = Compte.objects.get(nature="creance", affilie=self.a1)
        self.assertEqual(ledger.solde_compte(creance), 6000)  # 10000 − 4000 : seule la différence est constatée
        self.assertNotIn("regularisation_discordante", self.critiques())
        with self.assertRaises(CommissionRefusee) as e:  # une créance bloque tout nouveau retrait
            services.demander_retrait(self.a1.pk, 2000, "apres")
        self.assertEqual(e.exception.code, "creance")

    def test_sans_preuve_concordante_ou_sans_succes_lu_aucune_regularisation(self):
        d, incident, cle = self.echec_puis_succes_tardif()
        PayoutSimule.objects.update(montant_rapporte=1)  # montant lu discordant
        with self.assertRaises(CommissionRefusee) as e:
            services.proposer_resolution(
                incident.pk, acteur=self.f, issue="regularise", preuve="Relevé prestataire du jour"
            )
        self.assertEqual(e.exception.code, "preuve")
        PayoutSimule.objects.update(montant_rapporte=d.montant_net, statut="failed")  # le prestataire se dédit
        with self.assertRaises(CommissionRefusee) as e:
            services.proposer_resolution(
                incident.pk, acteur=self.f, issue="regularise", preuve="Relevé prestataire du jour"
            )
        self.assertEqual(e.exception.code, "preuve")
        self.assertEqual(Ecriture.objects.filter(type="ret_regularise").count(), 0)

    def test_regularisation_reservee_a_un_echec_et_quatre_yeux(self):
        d, incident, _cle = self.echec_puis_succes_tardif()
        services.proposer_resolution(
            incident.pk, acteur=self.f, issue="regularise", preuve="Relevé prestataire du jour"
        )
        with self.assertRaises(CommissionRefusee) as e:  # le proposant ne valide pas
            services.valider_resolution(incident.pk, acteur=self.f)
        self.assertIn(e.exception.code, ("separation", "permission"))
        self.assertEqual(Ecriture.objects.filter(type="ret_regularise").count(), 0)

    def test_falsification_de_la_regularisation_detectee(self):
        d, incident, _cle = self.echec_puis_succes_tardif()
        self.regulariser(incident)
        self.assertEqual(self.critiques(), set())
        IncidentRetrait.objects.filter(pk=incident.pk).update(issue_proposee="classe")  # décision réécrite après coup
        c = self.critiques()
        self.assertTrue({"regularisation_discordante", "succes_sur_retrait_libere"} & c)

    def test_succes_deja_regularise_ne_rouvre_pas_d_incident_et_ne_se_regularise_pas_deux_fois(self):
        d, incident, cle = self.echec_puis_succes_tardif()
        self.regulariser(incident)
        n = IncidentRetrait.objects.count()
        services.appliquer_statut(d.pk, adaptateur.adaptateur().consulter(cle=cle), tentative_cle=cle)  # rejeu
        self.assertEqual(IncidentRetrait.objects.count(), n)  # aucun nouvel incident
        services.demander_retrait(self.a1.pk, 2000, "libre")  # l'affilié n'est pas re-bloqué
        with self.assertRaises(CommissionRefusee) as e:
            services._regulariser(d, {}, acteur=self.d, motif="rejeu")
        self.assertEqual(e.exception.code, "deja")

    def test_regularisation_inversee_par_le_prestataire_detectee(self):
        d, incident, cle = self.echec_puis_succes_tardif()
        self.regulariser(incident)
        PayoutSimule.objects.update(statut="failed")  # le prestataire inverse ensuite l'opération
        self.assertIn("regularisation_non_confirmee", self.critiques())

    def test_une_proposition_se_retire_ou_se_refuse_avec_motif(self):
        d, incident, _cle = self.echec_puis_succes_tardif()
        services.proposer_resolution(
            incident.pk, acteur=self.f, issue="regularise", preuve="Relevé prestataire du jour"
        )
        with self.assertRaises(CommissionRefusee) as e:
            services.refuser_resolution(incident.pk, acteur=self.d, motif="court")
        self.assertEqual(e.exception.code, "motif")
        services.refuser_resolution(incident.pk, acteur=self.d, motif="Preuve insuffisante, à refaire")
        incident.refresh_from_db()
        self.assertEqual((incident.issue_proposee, incident.proposee_par_id), ("", None))
        with self.assertRaises(CommissionRefusee):  # plus rien à refuser
            services.refuser_resolution(incident.pk, acteur=self.d, motif="Rien à retirer ici")
        services.proposer_resolution(
            incident.pk, acteur=self.f, issue="classe", preuve="Régularisation manuelle hors outil"
        )


class Parametres(Base):
    def test_bornes_de_securite_et_maxima(self):
        for champ, valeur in (
            ("delai_beneficiaire_heures", 0),
            ("delai_incertitude_minutes", 1),
            ("delai_beneficiaire_heures", 40000),
            ("montant_maximum", 10**10),
            ("frais_pour_dix_mille", 3001),
        ):
            with self.assertRaises(CommissionRefusee, msg=(champ, valeur)):
                services.proposer_parametres(acteur=self.d, motif="Hypothèse de test fictive", **{champ: valeur})


class Concordance(Base):
    numero = "+237655000001"

    def test_reference_vide_ou_differente_n_est_jamais_concordante(self):
        d = services.soumettre(self.approuvee().pk, acteur=self.f2)
        cle = d.tentatives.get().cle
        services.appliquer_statut(
            d.pk, StatutDecaissement(adaptateur.REUSSI, 9900, "XAF", "SIM-X", ""), tentative_cle=cle
        )
        d.refresh_from_db()
        self.assertEqual(d.statut, "en_attente")
        self.assertTrue(IncidentRetrait.objects.filter(type="ecart").exists())

    def test_montant_discordant_sur_retrait_deja_reussi_ouvre_un_incident(self):
        d = services.soumettre(self.approuvee().pk, acteur=self.f2)
        cle = d.tentatives.get().cle
        adaptateur.Simule.avancer(cle)
        services.interroger_en_cours()
        d.refresh_from_db()
        self.assertEqual(d.statut, "reussi")
        services.appliquer_statut(
            d.pk, StatutDecaissement(adaptateur.REUSSI, 1, "XAF", "SIM-X", cle), tentative_cle=cle
        )
        self.assertTrue(IncidentRetrait.objects.filter(type="ecart").exists())

    def test_tentative_acceptee_n_est_pas_ecrasee_par_une_reprise_tardive(self):
        from datetime import timedelta

        from django.utils import timezone

        d = services.soumettre(self.approuvee().pk, acteur=self.f2)
        t = d.tentatives.get()
        self.assertEqual(t.etat, "acceptee")
        services._enregistrer_incertitude(t.pk, "reprise croisée")
        t.refresh_from_db()
        self.assertEqual(t.etat, "acceptee")
        self.assertEqual(services.reprendre_orphelines(maintenant=timezone.now() + timedelta(days=1)), 0)


class RapprochementRenforce(Base):
    def test_libération_creditant_le_compte_d_un_autre_affilie_est_detectee(self):
        d, _c = services.demander_retrait(self.a1.pk, 5000, "x")
        services.annuler_par_affilie(d.pk, self.a1.pk)
        self.assertEqual(self.critiques(), set())
        # écriture falsifiée portant la référence de ce retrait mais créditant le disponible d'un AUTRE affilié
        ledger.poster(
            "test:faux-credit",
            TypeEcriture.RETRAIT_LIBERE,
            [
                (ledger.compte("charge"), Sens.DEBIT, 100),
                (ledger.compte("disponible", self.a2), Sens.CREDIT, 100),
            ],
            motif="falsification de test",
            retrait_ref=d.reference,
        )
        self.assertTrue({"ecriture_retrait_incoherente", "liberation_discordante"} & self.critiques())

    def test_type_de_retrait_sans_reference_ou_reference_sans_type_de_retrait_est_orphelin(self):
        ledger.poster(
            "test:sans-ref",
            TypeEcriture.RETRAIT_RESERVE,
            [(ledger.compte("charge"), Sens.DEBIT, 10), (ledger.compte("attente", self.a1), Sens.CREDIT, 10)],
            motif="sans référence",
        )
        ledger.poster(
            "test:calcul-avec-ref",
            TypeEcriture.CALCUL,
            [(ledger.compte("charge"), Sens.DEBIT, 10), (ledger.compte("attente", self.a1), Sens.CREDIT, 10)],
            motif="calcul déguisé",
            retrait_ref="RT-FAUX",
        )
        orphelines = [c for c in rapprochement.rapprocher().critiques if c.code == "ecriture_orpheline"]
        self.assertEqual(len(orphelines), 2)


class CompteImmuable(TestCase):
    def test_un_compte_ne_change_jamais_de_nature_ni_d_affilie(self):
        c = ledger.compte("charge")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Compte.objects.filter(pk=c.pk).update(nature="frais")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Compte.objects.filter(pk=c.pk).delete()

    def test_aucune_ecriture_ne_touche_a_un_compte_de_payout_simule_inexistant(self):
        self.assertEqual(PayoutSimule.objects.count(), 0)


class RapprochementSansEcriture(TestCase):
    def test_le_rapprochement_ne_cree_aucune_ligne_de_parametres(self):
        from retraits.models import ParametresRetrait

        self.assertFalse(ParametresRetrait.objects.exists())
        rapprochement.rapprocher()
        self.assertFalse(ParametresRetrait.objects.exists())
