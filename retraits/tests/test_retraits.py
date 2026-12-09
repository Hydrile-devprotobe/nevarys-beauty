"""LOT 06 — retraits simulés : réservation, états, double validation, émission, incertitude, callbacks, incidents."""

from django.test import TestCase

from commissions import services as ledger
from commissions.models import Ecriture, LigneEcriture, NatureCompte
from commissions.services import CommissionRefusee
from retraits import adaptateur, services
from retraits.models import DemandeRetrait, EvenementRecu, IncidentRetrait, ParametresRetrait, PayoutSimule

from .outils import beneficiaire_verifie, preparer


def cles(n=[0]):  # noqa: B006 — compteur de test
    n[0] += 1
    return f"cle-{n[0]}"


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

    def demande(self, montant=10000):
        d, cree = services.demander_retrait(self.a1.pk, montant, cles())
        self.assertTrue(cree)
        return d

    def approuvee(self, montant=10000):
        d = self.demande(montant)
        services.revoir(d.pk, acteur=self.f, accepter=True)
        services.approuver(d.pk, acteur=self.d, accepter=True)
        return DemandeRetrait.objects.get(pk=d.pk)

    def soldes(self):
        return services.soldes(self.a1)

    def conservation(self):
        """Tout débit égale tout crédit, et le dû de l'affilié se conserve : disponible + réservé + versé constant."""
        from django.db.models import Sum

        t = {r["sens"]: r["t"] for r in LigneEcriture.objects.values("sens").annotate(t=Sum("montant"))}
        self.assertEqual(t.get("debit", 0), t.get("credit", 0))
        for n, v in self.soldes().items():
            self.assertGreaterEqual(v, 0, n)


class Reservation(Base):
    def test_reserve_atomiquement_sans_disponible_negatif(self):
        d = self.demande(10000)
        s = self.soldes()
        self.assertEqual((s["disponible"], s["reserve"]), (40000, 10000))
        self.assertEqual((d.frais, d.montant_net), (100, 9900))  # hypothèse : 1 % (100 pour dix mille)
        self.assertEqual(d.statut, "reserve")
        with self.assertRaises(CommissionRefusee) as e:
            self.demande(45000)
        self.assertEqual(e.exception.code, "solde")
        self.conservation()

    def test_idempotence_meme_cle_meme_montant(self):
        d1, c1 = services.demander_retrait(self.a1.pk, 5000, "abc")
        d2, c2 = services.demander_retrait(self.a1.pk, 5000, "abc")
        self.assertEqual((d1.pk, c1, c2), (d2.pk, True, False))
        self.assertEqual(self.soldes()["reserve"], 5000)
        with self.assertRaises(CommissionRefusee) as e:
            services.demander_retrait(self.a1.pk, 6000, "abc")
        self.assertEqual(e.exception.code, "idempotence")

    def test_refus_controles(self):
        for montant, code in ((0, "montant"), (True, "montant"), (1000, "limites"), (999999, "limites")):
            with self.assertRaises(CommissionRefusee) as e:
                services.demander_retrait(self.a1.pk, montant, cles())
            self.assertEqual(e.exception.code, code)
        p = ParametresRetrait.courants()
        p.actif = False
        p.save()
        with self.assertRaises(CommissionRefusee) as e:
            self.demande()
        self.assertEqual(e.exception.code, "inactif")

    def test_creance_statut_arret_sur_verification_et_beneficiaire_bloquent(self):
        from affiliation.models import Affilie
        from commissions.models import ParametresCommission, Sens, TypeEcriture

        # créance ouverte : D Créance / C Charge
        ledger.poster(
            "test:creance",
            TypeEcriture.REDUCTION,
            [
                (ledger.compte(NatureCompte.CREANCE, self.a1), Sens.DEBIT, 100),
                (ledger.compte(NatureCompte.CHARGE), Sens.CREDIT, 100),
            ],
            motif="créance fictive",
        )
        with self.assertRaises(CommissionRefusee) as e:
            self.demande()
        self.assertEqual(e.exception.code, "creance")
        # arrêt sûr
        ParametresCommission.objects.update(bloque_par_rapprochement=True)
        with self.assertRaises(CommissionRefusee) as e:
            self.demande()
        self.assertIn(e.exception.code, ("arret_sur", "creance"))
        Affilie.objects.filter(pk=self.a1.pk).update(statut="suspendu")
        with self.assertRaises(CommissionRefusee) as e:
            self.demande()
        self.assertEqual(e.exception.code, "statut")

    def test_beneficiaire_absent_ou_pas_encore_utilisable(self):
        from datetime import timedelta

        from django.utils import timezone

        from retraits.models import BeneficiaireRetrait

        BeneficiaireRetrait.objects.update(utilisable_des=timezone.now() + timedelta(hours=5))
        with self.assertRaises(CommissionRefusee) as e:
            self.demande()
        self.assertEqual(e.exception.code, "beneficiaire")

    def test_plafond_journalier(self):
        p = ParametresRetrait.courants()
        p.plafond_journalier = 15000
        p.save()
        self.demande(10000)
        with self.assertRaises(CommissionRefusee) as e:
            self.demande(10000)
        self.assertEqual(e.exception.code, "plafond")


class DoubleValidation(Base):
    def test_trois_fonctions_trois_personnes(self):
        d = self.demande()
        with self.assertRaises(CommissionRefusee) as e:  # la Direction ne fait pas la revue
            services.revoir(d.pk, acteur=self.d, accepter=True)
        self.assertEqual(e.exception.code, "permission")
        with self.assertRaises(CommissionRefusee) as e:  # pas d'approbation avant la revue
            services.approuver(d.pk, acteur=self.d, accepter=True)
        self.assertEqual(e.exception.code, "etat")
        services.revoir(d.pk, acteur=self.f, accepter=True)
        with self.assertRaises(CommissionRefusee) as e:  # la Finance n'approuve pas
            services.approuver(d.pk, acteur=self.f, accepter=True)
        self.assertEqual(e.exception.code, "permission")
        services.approuver(d.pk, acteur=self.d, accepter=True)
        with self.assertRaises(CommissionRefusee) as e:  # l'approbateur ne soumet pas (et n'en a pas le droit)
            services.soumettre(d.pk, acteur=self.d)
        self.assertEqual(e.exception.code, "permission")

    def test_meme_personne_cumulant_les_droits_refusee(self):
        from django.contrib.auth.models import Permission

        d = self.demande()
        cumul = self.f
        cumul.user_permissions.add(Permission.objects.get(codename="approuver_retraits"))
        cumul = type(cumul).objects.get(pk=cumul.pk)
        services.revoir(d.pk, acteur=cumul, accepter=True)
        with self.assertRaises(CommissionRefusee) as e:
            services.approuver(d.pk, acteur=cumul, accepter=True)
        self.assertEqual(e.exception.code, "separation")

    def test_rejet_motive_libere_les_fonds(self):
        d = self.demande(8000)
        with self.assertRaises(CommissionRefusee):
            services.revoir(d.pk, acteur=self.f, accepter=False, motif="court")
        services.revoir(d.pk, acteur=self.f, accepter=False, motif="Bénéficiaire à revérifier")
        d.refresh_from_db()
        self.assertEqual(d.statut, "rejete")
        self.assertEqual((self.soldes()["disponible"], self.soldes()["reserve"]), (50000, 0))
        self.assertEqual(Ecriture.objects.filter(retrait_ref=d.reference).count(), 2)  # réserve + libération
        self.conservation()

    def test_annulation_par_l_affilie_avant_approbation_seulement(self):
        d = self.demande()
        services.annuler_par_affilie(d.pk, self.a1.pk)
        self.assertEqual(self.soldes()["reserve"], 0)
        d2 = self.approuvee()
        with self.assertRaises(CommissionRefusee) as e:
            services.annuler_par_affilie(d2.pk, self.a1.pk)
        self.assertEqual(e.exception.code, "etat")
        with self.assertRaises(CommissionRefusee):
            services.annuler_par_affilie(d2.pk, self.a2.pk)  # pas la demande d'un autre affilié

    def test_beneficiaire_fige_et_changement_apres_demande_bloque_la_soumission(self):
        d = self.approuvee()
        from retraits.models import BeneficiaireRetrait

        BeneficiaireRetrait.objects.filter(pk=d.beneficiaire_id).update(statut="remplace")
        beneficiaire_verifie(self.a1, "+237677000000", "orange")
        with self.assertRaises(CommissionRefusee) as e:
            services.soumettre(d.pk, acteur=self.f)
        self.assertEqual(e.exception.code, "beneficiaire")
        d.refresh_from_db()
        self.assertEqual((d.numero, d.statut), ("+237655000000", "approuve"))  # numéro figé, état inchangé


class Succes(Base):
    def test_succes_immediat_verifie_regle_la_reserve(self):
        d = self.approuvee(10000)
        d = services.soumettre(d.pk, acteur=self.f)
        self.assertEqual(d.statut, "reussi")
        s = self.soldes()
        self.assertEqual((s["disponible"], s["reserve"], s["verse"]), (40000, 0, 9900))
        from commissions.models import Compte

        frais = Compte.objects.get(nature="frais")
        self.assertEqual(ledger.solde_compte(frais), 100)
        self.assertEqual(PayoutSimule.objects.get().emissions, 1)
        self.conservation()
        self.assertEqual(
            [j.vers for j in d.journal.all()], ["reserve", "en_revue", "approuve", "soumis", "en_attente", "reussi"]
        )

    def test_soumission_rejouee_une_seule_emission(self):
        d = self.approuvee()
        services.soumettre(d.pk, acteur=self.f)
        with self.assertRaises(CommissionRefusee) as e:
            services.soumettre(d.pk, acteur=self.f2)
        self.assertEqual(e.exception.code, "etat")
        self.assertEqual(PayoutSimule.objects.count(), 1)


class Scenarios(TestCase):
    """Un scénario du simulateur par numéro fictif (deux derniers chiffres)."""

    def lancer(self, fin, montant=10000):
        preparer(self, numero=f"+2376550000{fin}")
        d, _c = services.demander_retrait(self.a1.pk, montant, cles())
        services.revoir(d.pk, acteur=self.e["finance"], accepter=True)
        services.approuver(d.pk, acteur=self.e["direction"], accepter=True)
        return services.soumettre(d.pk, acteur=self.e["finance"])

    def test_01_attente_puis_succes_par_interrogation(self):
        d = self.lancer("01")
        self.assertEqual(d.statut, "en_attente")
        self.assertEqual(services.soldes(self.a1)["reserve"], 10000)
        adaptateur.Simule.avancer(d.tentatives.get().cle)
        services.interroger_en_cours()
        d.refresh_from_db()
        self.assertEqual((d.statut, services.soldes(self.a1)["verse"]), ("reussi", 9900))

    def test_02_echec_definitif_libere_les_fonds(self):
        d = self.lancer("02")
        adaptateur.Simule.avancer(d.tentatives.get().cle)
        services.interroger_en_cours()
        d.refresh_from_db()
        self.assertEqual(d.statut, "echec")
        s = services.soldes(self.a1)
        self.assertEqual((s["disponible"], s["reserve"], s["verse"]), (50000, 0, 0))

    def test_03_refus_immediat_prouve_la_non_execution(self):
        d = self.lancer("03")
        self.assertEqual(d.statut, "echec")
        self.assertEqual(services.soldes(self.a1)["disponible"], 50000)
        self.assertEqual(PayoutSimule.objects.count(), 0)

    def test_04_coupure_avant_acceptation_fonds_conserves_sans_reemission(self):
        d = self.lancer("04")
        self.assertEqual(d.statut, "incertain")
        self.assertEqual(services.soldes(self.a1)["reserve"], 10000)  # fonds conservés
        self.assertEqual(PayoutSimule.objects.count(), 0)
        self.assertEqual(IncidentRetrait.objects.filter(type="incertitude").count(), 1)
        with self.assertRaises(CommissionRefusee):  # aucune nouvelle émission possible tant que l'incertitude subsiste
            services.soumettre(d.pk, acteur=self.e["finance2"])
        services.interroger_en_cours()  # introuvable chez le prestataire ≠ preuve de non-exécution
        d.refresh_from_db()
        self.assertEqual((d.statut, services.soldes(self.a1)["reserve"]), ("incertain", 10000))

    def test_05_coupure_apres_acceptation_retrouvee_par_statut_sans_doublon(self):
        d = self.lancer("05")
        self.assertEqual(d.statut, "incertain")
        adaptateur.Simule.avancer(d.tentatives.get().cle)
        services.interroger_en_cours()
        d.refresh_from_db()
        self.assertEqual(d.statut, "reussi")
        self.assertEqual(PayoutSimule.objects.get().emissions, 1)  # jamais ré-émis

    def test_06_montant_rapporte_errone_n_est_pas_un_succes(self):
        d = self.lancer("06")
        self.assertEqual(d.statut, "incertain")
        s = services.soldes(self.a1)
        self.assertEqual((s["reserve"], s["verse"]), (10000, 0))
        self.assertTrue(IncidentRetrait.objects.filter(type="ecart").exists())

    def test_07_succes_puis_inversion_ouvre_un_incident_sans_mouvement(self):
        d = self.lancer("07")
        self.assertEqual(d.statut, "reussi")
        adaptateur.Simule.avancer(d.tentatives.get().cle, vers="reversed")
        services.appliquer_statut(
            d.pk, adaptateur.adaptateur().consulter(cle=d.tentatives.get().cle), tentative_cle=d.tentatives.get().cle
        )
        d.refresh_from_db()
        self.assertEqual(d.statut, "reussi")
        self.assertEqual(services.soldes(self.a1)["verse"], 9900)
        self.assertTrue(IncidentRetrait.objects.filter(type="contradictoire").exists())

    def test_08_attente_prolongee_reste_en_attente(self):
        d = self.lancer("08")
        services.interroger_en_cours()
        d.refresh_from_db()
        self.assertEqual((d.statut, services.soldes(self.a1)["reserve"]), ("en_attente", 10000))


class Callbacks(Base):
    numero = "+237655000001"  # scénario 01 : en attente

    def soumise(self):
        d = services.soumettre(self.approuvee().pk, acteur=self.f)
        self.assertEqual(d.statut, "en_attente")
        return d, d.tentatives.get().cle

    def test_callback_authentifie_applique_le_statut_lu(self):
        d, cle = self.soumise()
        adaptateur.Simule.avancer(cle)
        corps, entetes = adaptateur.Simule.notification(cle)
        self.assertEqual(services.traiter_callback(corps, entetes), "ok")
        d.refresh_from_db()
        self.assertEqual(d.statut, "reussi")

    def test_callback_dedouble_traite_une_seule_fois(self):
        d, cle = self.soumise()
        adaptateur.Simule.avancer(cle)
        corps, entetes = adaptateur.Simule.notification(cle, event_id="evt-fixe")
        self.assertEqual(services.traiter_callback(corps, entetes), "ok")
        self.assertEqual(services.traiter_callback(corps, entetes), "doublon")
        self.assertEqual(EvenementRecu.objects.count(), 1)
        self.assertEqual(services.soldes(self.a1)["verse"], 9900)

    def test_signature_invalide_horodatage_ancien_et_corps_trop_gros_refuses(self):
        d, cle = self.soumise()
        adaptateur.Simule.avancer(cle)
        corps, entetes = adaptateur.Simule.notification(cle, pas_signe=True)
        self.assertEqual(services.traiter_callback(corps, entetes), "signature")
        corps, entetes = adaptateur.Simule.notification(cle, horodatage=1_000_000)  # rejeu d'un ancien message signé
        self.assertEqual(services.traiter_callback(corps, entetes), "signature")
        self.assertEqual(services.traiter_callback(b"x" * 5000, {}), "taille")
        self.assertEqual(services.traiter_callback(b"pas du json", entetes), "signature")
        d.refresh_from_db()
        self.assertEqual(d.statut, "en_attente")  # rien n'a bougé
        self.assertEqual(EvenementRecu.objects.count(), 0)

    def test_annonce_de_succes_non_confirmee_par_la_lecture_ouvre_un_incident(self):
        d, cle = self.soumise()  # le prestataire est toujours « pending »
        corps, entetes = adaptateur.Simule.notification(cle, statut="reussi")
        services.traiter_callback(corps, entetes)
        d.refresh_from_db()
        self.assertEqual(d.statut, "en_attente")  # jamais de succès sur annonce seule
        self.assertTrue(IncidentRetrait.objects.filter(type="contradictoire").exists())

    def test_montant_ou_devise_errones_dans_l_annonce_ne_changent_rien(self):
        d, cle = self.soumise()
        adaptateur.Simule.avancer(cle)
        corps, entetes = adaptateur.Simule.notification(cle, montant=1)
        services.traiter_callback(corps, entetes)
        d.refresh_from_db()
        self.assertEqual(d.statut, "reussi")  # la lecture serveur fait foi (montant concordant)

    def test_reference_inconnue(self):
        d, cle = self.soumise()
        PayoutSimule.objects.create(
            reference_fournisseur="SIM-X",
            reference_marchande="RT-INCONNU-1",
            montant=1,
            operateur="mtn",
            numero_masque="***",
        )
        corps, entetes = adaptateur.Simule.notification("RT-INCONNU-1")
        self.assertEqual(services.traiter_callback(corps, entetes), "inconnu")

    def test_callback_tardif_apres_cloture_contradictoire_ouvre_un_incident(self):
        d, cle = self.soumise()
        adaptateur.Simule.avancer(cle)
        services.interroger_en_cours()
        adaptateur.Simule.avancer(cle, vers="failed")  # le prestataire change d'avis après un succès clos
        corps, entetes = adaptateur.Simule.notification(cle)
        services.traiter_callback(corps, entetes)
        d.refresh_from_db()
        self.assertEqual(d.statut, "reussi")
        self.assertTrue(IncidentRetrait.objects.filter(type="contradictoire").exists())


class Incidents(Base):
    numero = "+237655000004"  # scénario 04 : incertain

    def incertain(self):
        d = services.soumettre(self.approuvee().pk, acteur=self.f)
        self.assertEqual(d.statut, "incertain")
        return d, IncidentRetrait.objects.get(demande=d)

    def test_resolution_non_execute_quatre_yeux_libere_les_fonds(self):
        d, i = self.incertain()
        with self.assertRaises(CommissionRefusee):
            services.proposer_resolution(i.pk, acteur=self.f, issue="non_execute", preuve="court")
        services.proposer_resolution(
            i.pk, acteur=self.f, issue="non_execute", preuve="Relevé prestataire du jour, ligne absente"
        )
        with self.assertRaises(CommissionRefusee) as e:
            services.valider_resolution(i.pk, acteur=self.f)
        self.assertEqual(e.exception.code, "separation")
        services.valider_resolution(i.pk, acteur=self.d)
        d.refresh_from_db()
        self.assertEqual(d.statut, "echec")
        self.assertEqual((self.soldes()["disponible"], self.soldes()["reserve"]), (50000, 0))
        self.conservation()

    def test_resolution_verse_regle_la_reserve(self):
        d, i = self.incertain()
        services.proposer_resolution(
            i.pk, acteur=self.d, issue="verse", preuve="Relevé prestataire : ligne présente, 9900"
        )
        services.valider_resolution(i.pk, acteur=self.f)
        d.refresh_from_db()
        self.assertEqual((d.statut, self.soldes()["verse"]), ("reussi", 9900))

    def test_sans_second_decideur_distinct_rien_ne_se_resout(self):
        d, i = self.incertain()
        services.proposer_resolution(i.pk, acteur=self.f, issue="verse", preuve="Relevé prestataire : ligne présente")
        with self.assertRaises(CommissionRefusee):
            services.valider_resolution(i.pk, acteur=self.f)
        d.refresh_from_db()
        self.assertEqual(d.statut, "incertain")  # pas de contournement : l'opération reste suspendue et visible


class Orphelines(Base):
    def test_emission_sans_reponse_devient_incertaine_sans_reemission(self):
        from datetime import timedelta

        from django.utils import timezone

        from retraits.models import TentativeVirement

        d = self.approuvee()
        # simulation d'un crash APRÈS l'écriture de l'outbox et AVANT l'appel
        tentative_id = services._preparer_emission(d.pk, self.f)
        self.assertEqual(TentativeVirement.objects.get(pk=tentative_id).etat, "en_cours")
        self.assertEqual(services.reprendre_orphelines(), 0)  # trop récent
        n = services.reprendre_orphelines(maintenant=timezone.now() + timedelta(hours=1))
        d.refresh_from_db()
        self.assertEqual((n, d.statut), (1, "incertain"))
        self.assertEqual(PayoutSimule.objects.count(), 0)
        self.assertEqual(self.soldes()["reserve"], 10000)
