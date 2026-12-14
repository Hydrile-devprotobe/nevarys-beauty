"""LOT 06 — chemins de refus et cas limites des services de retraits (couverture des chemins financiers critiques)."""

from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.roles import DIRECTION, FINANCE
from accounts.tests.outils import creer_compte
from commissions.services import CommissionRefusee
from retraits import adaptateur, services
from retraits.adaptateur import StatutDecaissement
from retraits.models import DemandeRetrait, IncidentRetrait, ParametresRetrait, PayoutSimule, TypeIncident

from .outils import preparer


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

    def reservee(self, montant=10000, cle="k"):
        return services.demander_retrait(self.a1.pk, montant, cle)[0]

    def approuvee(self, montant=10000, cle="k"):
        d = self.reservee(montant, cle)
        services.revoir(d.pk, acteur=self.f, accepter=True)
        services.approuver(d.pk, acteur=self.d, accepter=True)
        return DemandeRetrait.objects.get(pk=d.pk)

    def refus(self, code, fonction, *a, **k):
        with self.assertRaises(CommissionRefusee) as e:
            fonction(*a, **k)
        self.assertEqual(e.exception.code, code)

    def complice(self, role):
        """Compte du personnel portant l'e-mail de l'affilié (une seule fois), doté du rôle demandé en plus."""
        from django.contrib.auth.models import Group

        from accounts.models import User

        u = User.objects.filter(email=self.a1.email).first() or creer_compte(email=self.a1.email, role=role)
        u.groups.add(Group.objects.get(name=role))
        return User.objects.get(pk=u.pk)


class Demande(Base):
    def test_operateur_statut_verification_et_frais(self):
        from affiliation.models import Affilie

        self.refus("operateur", services.ajouter_beneficiaire, self.a1.pk, "wave", "655000000", reauth_recente=True)
        Affilie.objects.filter(pk=self.a1.pk).update(email_verifie_le=None)
        self.refus("verification", services.demander_retrait, self.a1.pk, 5000, "v")
        Affilie.objects.filter(pk=self.a1.pk).update(email_verifie_le=timezone.now(), statut="suspendu")
        self.refus("statut", services.ajouter_beneficiaire, self.a1.pk, "mtn", "655000000", reauth_recente=True)
        Affilie.objects.filter(pk=self.a1.pk).update(statut="actif")
        ParametresRetrait.objects.update(frais_fixe=3000, montant_minimum=2000)
        self.refus("frais", services.demander_retrait, self.a1.pk, 2500, "f")

    def test_transition_impossible_refusee_au_niveau_du_service(self):
        d = self.reservee()
        self.refus("transition", services._passer, d, "reussi")


class Decisions(Base):
    def test_revue_sur_un_retrait_deja_revu_et_rejet_a_l_approbation(self):
        d = self.reservee()
        services.revoir(d.pk, acteur=self.f, accepter=True)
        self.refus("etat", services.revoir, d.pk, acteur=self.f2, accepter=True)
        self.refus("motif", services.revoir, d.pk, acteur=self.f2, accepter=False, motif="court")
        self.refus("motif", services.approuver, d.pk, acteur=self.d, accepter=False, motif="court")
        services.approuver(d.pk, acteur=self.d, accepter=False, motif="Revue contredite par la Direction")
        d.refresh_from_db()
        self.assertEqual((d.statut, services.soldes(self.a1)["reserve"]), ("rejete", 0))

    def test_conflits_d_interets_a_chaque_etape(self):
        d = self.reservee()
        self.refus("separation", services.revoir, d.pk, acteur=self.complice(FINANCE), accepter=True)
        services.revoir(d.pk, acteur=self.f, accepter=True)
        self.refus("separation", services.approuver, d.pk, acteur=self.complice(DIRECTION), accepter=True)
        d2 = self.approuvee(cle="k2")
        self.refus("separation", services.soumettre, d2.pk, acteur=self.complice(FINANCE))
        self.refus(
            "separation", services.rejeter, d2.pk, acteur=self.complice(DIRECTION), motif="Rejet motivé suffisant"
        )

    def test_annulation_par_un_autre_affilie_et_soumission_dans_une_transaction(self):
        d = self.reservee()
        self.refus("permission", services.annuler_par_affilie, d.pk, self.a2.pk)
        d2 = self.approuvee(cle="k2")
        with override_settings(NEVARYS_TESTS_ATOMIQUES=False), self.assertRaises(RuntimeError):
            services.soumettre(
                d2.pk, acteur=self.f2
            )  # le garde interdit tout appel au prestataire dans une transaction


class Statuts(Base):
    numero = "+237655000001"

    def soumise(self):
        return services.soumettre(self.approuvee().pk, acteur=self.f2)

    def test_lecture_impossible_ne_change_rien_et_retrait_clos_non_interroge(self):
        d = self.soumise()
        with mock.patch.object(adaptateur.Simule, "consulter", side_effect=OSError("réseau")):
            self.assertEqual(services.rafraichir(d.pk), "en_attente")
        c = self.reservee(cle="autre")
        self.assertEqual(services.rafraichir(c.pk), "reserve")  # aucune tentative : rien à lire

    def test_operation_introuvable_puis_incident_non_duplique(self):
        d = self.soumise()
        PayoutSimule.objects.all().delete()
        services.rafraichir(d.pk)
        d.refresh_from_db()
        self.assertEqual(d.statut, "incertain")
        i1 = services.ouvrir_incident(d, TypeIncident.INCERTITUDE, "Opération introuvable chez le prestataire")
        i2 = services.ouvrir_incident(d, TypeIncident.INCERTITUDE, "Opération introuvable chez le prestataire")
        self.assertEqual(i1.pk, i2.pk)

    def test_statut_inattendu_et_retrouve_en_attente(self):
        d = self.soumise()
        cle = d.tentatives.get().cle
        services.appliquer_statut(d.pk, StatutDecaissement("bizarre", 9900, "XAF", "SIM", cle), tentative_cle=cle)
        self.assertTrue(IncidentRetrait.objects.filter(type="contradictoire").exists())
        services._passer(DemandeRetrait.objects.get(pk=d.pk), "incertain", motif="test")
        services.interroger_en_cours()  # le prestataire répond « en attente » : la demande reprend son cours
        self.assertEqual(DemandeRetrait.objects.get(pk=d.pk).statut, "en_attente")

    def test_callback_signe_mais_illisible(self):
        import time

        corps = b"pas du json"
        ts = int(time.time())
        entetes = {"X-Sim-Timestamp": str(ts), "X-Sim-Signature": adaptateur.Simule.signer(corps, ts)}
        self.assertEqual(services.traiter_callback(corps, entetes), "invalide")


class Incidents(Base):
    numero = "+237655000004"

    def incident(self):
        d = services.soumettre(self.approuvee().pk, acteur=self.f2)
        return d, IncidentRetrait.objects.get(demande=d)

    def test_resolution_refus_divers(self):
        d, i = self.incident()
        sans_retrait = IncidentRetrait.objects.create(demande=None, type="ecart", detail="orphelin")
        self.refus(
            "etat",
            services.proposer_resolution,
            sans_retrait.pk,
            acteur=self.f,
            issue="verse",
            preuve="Relevé prestataire",
        )
        self.refus("etat", services.valider_resolution, sans_retrait.pk, acteur=self.d)
        self.refus("etat", services.valider_resolution, i.pk, acteur=self.d)  # rien n'a été proposé
        self.refus(
            "separation",
            services.proposer_resolution,
            i.pk,
            acteur=self.complice(FINANCE),
            issue="verse",
            preuve="Relevé prestataire du jour",
        )
        services.proposer_resolution(i.pk, acteur=self.f, issue="verse", preuve="Relevé prestataire du jour")
        self.refus("separation", services.valider_resolution, i.pk, acteur=self.complice(DIRECTION))

    def test_demande_devenue_finale_apres_la_proposition(self):
        d, i = self.incident()
        services.proposer_resolution(i.pk, acteur=self.f, issue="verse", preuve="Relevé prestataire du jour")
        services.rejeter(d.pk, acteur=self.d, motif="Rejet motivé suffisant") if False else None
        from retraits.models import DemandeRetrait as D

        D.objects.filter(pk=d.pk).update(statut="annule")
        self.refus("etat", services.valider_resolution, i.pk, acteur=self.d)

    def test_resolution_d_une_emission_encore_soumise(self):
        # crash après l'écriture de l'outbox : la demande est « soumise », jamais émise
        for issue, attendu in (("verse", "reussi"), ("non_execute", "echec")):
            with self.subTest(issue=issue):
                d = self.approuvee(cle=f"s-{issue}")
                services._preparer_emission(d.pk, self.f2)
                incident = services.ouvrir_incident(
                    DemandeRetrait.objects.get(pk=d.pk), TypeIncident.INCERTITUDE, f"émission orpheline {issue}"
                )
                services.proposer_resolution(
                    incident.pk, acteur=self.f, issue=issue, preuve="Relevé prestataire du jour"
                )
                services.valider_resolution(incident.pk, acteur=self.d)
                self.assertEqual(DemandeRetrait.objects.get(pk=d.pk).statut, attendu)

    def test_parametres_champ_inconnu_et_incoherences(self):
        self.refus("champ", services.proposer_parametres, acteur=self.d, motif="Hypothèse de test fictive", inconnu=1)
        self.refus("champ", services.proposer_parametres, acteur=self.d, motif="Hypothèse de test fictive")
        self.refus(
            "incoherent",
            services.proposer_parametres,
            acteur=self.d,
            motif="Hypothèse de test fictive",
            frais_fixe=5000,
        )
        self.refus(
            "incoherent",
            services.proposer_parametres,
            acteur=self.d,
            motif="Hypothèse de test fictive",
            montant_minimum=250000,
        )


class EnvoisDeCodes(Base):
    def test_plafond_d_envois_de_codes_par_affilie_et_par_jour(self):
        from django.test import override_settings

        with override_settings(NEVARYS_ENVOIS_CODE_PAR_JOUR=2):
            for numero in ("655000010", "655000011"):
                services.ajouter_beneficiaire(self.a1.pk, "mtn", numero, reauth_recente=True)
            self.refus("plafond", services.ajouter_beneficiaire, self.a1.pk, "mtn", "655000012", reauth_recente=True)
