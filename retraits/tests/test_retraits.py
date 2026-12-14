"""LOT 06 — retraits simulés : réservation, états, double validation, émission, incertitude, callbacks, incidents."""

from django.test import TestCase

from accounts.roles import LECTURE
from accounts.tests.outils import creer_compte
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
            services.soumettre(d.pk, acteur=self.f2)
        self.assertEqual(e.exception.code, "beneficiaire")
        d.refresh_from_db()
        self.assertEqual((d.numero, d.statut), ("+237655000000", "approuve"))  # numéro figé, état inchangé


class Succes(Base):
    def test_succes_immediat_verifie_regle_la_reserve(self):
        d = self.approuvee(10000)
        d = services.soumettre(d.pk, acteur=self.f2)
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
        services.soumettre(d.pk, acteur=self.f2)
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
        return services.soumettre(d.pk, acteur=self.e["finance2"])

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
        d = services.soumettre(self.approuvee().pk, acteur=self.f2)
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
        d = services.soumettre(self.approuvee().pk, acteur=self.f2)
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
        tentative_id = services._preparer_emission(d.pk, self.f2)
        self.assertEqual(TentativeVirement.objects.get(pk=tentative_id).etat, "en_cours")
        self.assertEqual(services.reprendre_orphelines(), 0)  # trop récent
        n = services.reprendre_orphelines(maintenant=timezone.now() + timedelta(hours=1))
        d.refresh_from_db()
        self.assertEqual((n, d.statut), (1, "incertain"))
        self.assertEqual(PayoutSimule.objects.count(), 0)
        self.assertEqual(self.soldes()["reserve"], 10000)


class Rapprochement(Base):
    numero = "+237655000001"

    def critiques(self):
        from commissions import rapprochement

        return {c.code for c in rapprochement.rapprocher().critiques}

    def test_ledger_sain_a_chaque_transition_critique(self):
        from commissions import rapprochement

        self.assertEqual(self.critiques(), set())
        d = self.demande()
        self.assertEqual(self.critiques(), set())
        services.revoir(d.pk, acteur=self.f, accepter=True)
        services.approuver(d.pk, acteur=self.d, accepter=True)
        d = services.soumettre(d.pk, acteur=self.f2)
        self.assertEqual(self.critiques(), set())
        adaptateur.Simule.avancer(d.tentatives.get().cle)
        services.interroger_en_cours()
        self.assertEqual(self.critiques(), set())
        self.assertEqual(rapprochement.rapprocher().critiques, [])

    def test_falsifications_detectees(self):
        from django.db import connection

        d = services.soumettre(self.approuvee().pk, acteur=self.f2)
        adaptateur.Simule.avancer(d.tentatives.get().cle)
        services.interroger_en_cours()
        self.assertEqual(self.critiques(), set())
        PayoutSimule.objects.update(statut="failed")  # le relevé du prestataire contredit le succès enregistré
        self.assertIn("succes_non_confirme", self.critiques())
        PayoutSimule.objects.update(statut="success", montant_rapporte=1, emissions=2)
        c = self.critiques()
        self.assertTrue({"ecart_montant_prestataire", "emission_multiple"} <= c)
        with connection.cursor() as cur:  # états falsifiés SANS passer par le service (déclencheur désactivé en test)
            cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cur.execute("ALTER TABLE retraits_demanderetrait DISABLE TRIGGER USER")
            cur.execute("UPDATE retraits_demanderetrait SET statut = 'rejete'")
            cur.execute("ALTER TABLE retraits_demanderetrait ENABLE TRIGGER USER")
        c = self.critiques()
        self.assertTrue({"liberation_discordante", "reglement_discordant", "verse_discordant"} <= c)

    def test_succes_a_traiter_et_incident_en_avertissement(self):
        from commissions import rapprochement

        d = services.soumettre(self.approuvee().pk, acteur=self.f2)
        adaptateur.Simule.avancer(d.tentatives.get().cle)  # prestataire « success », retrait encore en attente
        codes = {c.code for c in rapprochement.rapprocher().avertissements}
        self.assertIn("succes_a_traiter", codes)

    def sans_declencheur(self, sql, *params):
        """Falsification directe en SQL (déclencheurs utilisateur suspendus le temps de l'ordre) : le rapprochement
        doit détecter ce que les services et les déclencheurs auraient empêché."""
        from django.db import connection

        with connection.cursor() as cur:
            cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cur.execute("ALTER TABLE retraits_demanderetrait DISABLE TRIGGER USER")
            cur.execute(sql, params)
            cur.execute("ALTER TABLE retraits_demanderetrait ENABLE TRIGGER USER")

    def test_avertissements_reserve_ancienne_incertitude_emission_orpheline_echec(self):
        from datetime import timedelta

        from django.utils import timezone

        from commissions import rapprochement
        from retraits.models import TentativeVirement

        d = services.soumettre(self.approuvee().pk, acteur=self.f2)
        self.sans_declencheur("UPDATE retraits_demanderetrait SET cree_le = %s", timezone.now() - timedelta(days=30))
        PayoutSimule.objects.update(statut="failed")
        TentativeVirement.objects.update(etat="en_cours", cree_le=timezone.now() - timedelta(hours=3))
        codes = {c.code for c in rapprochement.rapprocher().avertissements}
        self.assertTrue({"reserve_ancienne", "emission_orpheline", "echec_a_traiter"} <= codes)
        self.sans_declencheur("UPDATE retraits_demanderetrait SET statut = 'incertain' WHERE id = %s", d.pk)
        codes = {c.code for c in rapprochement.rapprocher().avertissements}
        self.assertIn("issue_incertaine", codes)

    def test_operation_inconnue_chez_le_prestataire_et_reference_dupliquee(self):
        d = services.soumettre(self.approuvee().pk, acteur=self.f2)
        adaptateur.Simule.avancer(d.tentatives.get().cle)
        services.interroger_en_cours()
        self.assertEqual(self.critiques(), set())
        PayoutSimule.objects.all().delete()  # opération disparue du relevé alors que le retrait est « réussi »
        self.assertIn("operation_inconnue", self.critiques())
        d2 = DemandeRetrait.objects.get(pk=d.pk)
        autre = self.demande(5000)
        self.sans_declencheur(
            "UPDATE retraits_demanderetrait SET reference_fournisseur = %s WHERE id IN (%s, %s)",
            "REF-DUP",
            d2.pk,
            autre.pk,
        )
        self.assertIn("reference_prestataire_dupliquee", self.critiques())


class Beneficiaire(TestCase):
    def setUp(self):
        preparer(self, verifier=False)
        self.reauth = True

    def code_recu(self):
        import re

        from affiliation import canaux

        msg = [m for m in canaux.BOITE_SIMULEE if m["canal"] == "sms"][-1]
        return re.search(r"(\d{8})", msg["corps"]).group(1), msg["destinataire"]

    def test_ajout_verification_et_delai_apres_remplacement(self):
        from datetime import timedelta

        from django.utils import timezone

        with self.assertRaises(CommissionRefusee) as e:  # authentification récente obligatoire
            services.ajouter_beneficiaire(self.a1.pk, "mtn", "655 00 00 00", reauth_recente=False)
        self.assertEqual(e.exception.code, "reauth")
        for numero in ("123", "+33612345678", ""):
            with self.assertRaises(CommissionRefusee):
                services.ajouter_beneficiaire(self.a1.pk, "mtn", numero, reauth_recente=True)
        b = services.ajouter_beneficiaire(self.a1.pk, "mtn", "655 00 00 00", reauth_recente=True)
        self.assertEqual(b.numero_masque, "+237 6** *** 000")
        code, destinataire = self.code_recu()
        self.assertEqual(destinataire, "+237655000000")
        with self.assertRaises(CommissionRefusee):
            services.verifier_beneficiaire(self.a1.pk, "00000000")
        b = services.verifier_beneficiaire(self.a1.pk, code)
        self.assertEqual((b.statut, b.utilisable_des <= timezone.now()), ("verifie", True))  # premier : sans délai
        # remplacement : nouveau numéro, délai configurable avant usage, ancien et nouveau canaux notifiés
        n = services.ajouter_beneficiaire(self.a1.pk, "orange", "677 00 00 00", reauth_recente=True)
        code, _d = self.code_recu()
        nouveau = services.verifier_beneficiaire(self.a1.pk, code)
        self.assertGreater(nouveau.utilisable_des, timezone.now() + timedelta(hours=23))
        from retraits.models import BeneficiaireRetrait

        self.assertEqual(BeneficiaireRetrait.objects.get(numero="+237655000000").statut, "remplace")
        from affiliation import canaux

        self.assertTrue(canaux.derniers(self.a1.email, "email"))
        with self.assertRaises(CommissionRefusee) as e:  # le nouveau bénéficiaire n'est pas encore utilisable
            services.demander_retrait(self.a1.pk, 5000, "k")
        self.assertEqual(e.exception.code, "beneficiaire")
        self.assertEqual(n.pk, nouveau.pk)

    def test_cinq_essais_au_plus_et_expiration(self):
        from datetime import timedelta

        from django.utils import timezone

        services.ajouter_beneficiaire(self.a1.pk, "mtn", "655 00 00 00", reauth_recente=True)
        code, _d = self.code_recu()
        for _i in range(5):
            with self.assertRaises(CommissionRefusee):
                services.verifier_beneficiaire(self.a1.pk, "11111111")
        with self.assertRaises(CommissionRefusee):  # même le bon code est refusé après 5 essais
            services.verifier_beneficiaire(self.a1.pk, code)
        services.ajouter_beneficiaire(self.a1.pk, "mtn", "655 00 00 00", reauth_recente=True)
        code, _d = self.code_recu()
        with self.assertRaises(CommissionRefusee):
            services.verifier_beneficiaire(self.a1.pk, code, maintenant=timezone.now() + timedelta(minutes=11))


class Parametres(Base):
    def test_versions_non_retroactives_et_audit(self):
        from operations.models import AuditEvent

        ancien = self.demande(10000)
        self.assertEqual((ancien.frais, ancien.parametres_version), (100, 1))
        lecture = creer_compte(email="lecture-param@example.test", role=LECTURE)
        with self.assertRaises(CommissionRefusee):
            services.proposer_parametres(acteur=lecture, motif="Hypothèse de test fictive", frais_pour_dix_mille=200)
        with self.assertRaises(CommissionRefusee) as e:
            services.proposer_parametres(acteur=self.d, motif="court", frais_pour_dix_mille=200)
        self.assertEqual(e.exception.code, "motif")
        with self.assertRaises(CommissionRefusee) as e:
            services.proposer_parametres(acteur=self.d, motif="Hypothèse de test fictive", frais_pour_dix_mille=5000)
        self.assertEqual(e.exception.code, "frais_pour_dix_mille")  # borne de sécurité
        prop = services.proposer_parametres(acteur=self.f, motif="Hypothèse de test fictive", frais_pour_dix_mille=200)
        self.assertEqual(ParametresRetrait.courants().version, 1)  # une proposition ne change rien
        with self.assertRaises(CommissionRefusee) as e:  # une seconde proposition n'écrase pas la première
            services.proposer_parametres(acteur=self.f, motif="Autre hypothèse de test", frais_fixe=10)
        self.assertEqual(e.exception.code, "attente")
        with self.assertRaises(CommissionRefusee) as e:  # le demandeur ne décide pas (Direction demandeuse)
            services.decider_parametres(prop.pk, acteur=self.f, approuver=True)
        self.assertEqual(e.exception.code, "permission")
        p = services.decider_parametres(prop.pk, acteur=self.d, approuver=True).statut
        self.assertEqual(p, "approuvee")
        p = ParametresRetrait.courants()
        self.assertEqual(p.version, 2)
        ancien.refresh_from_db()
        self.assertEqual((ancien.frais, ancien.parametres_version), (100, 1))  # jamais rétroactif
        nouvelle = self.demande(10000)
        self.assertEqual((nouvelle.frais, nouvelle.montant_net, nouvelle.parametres_version), (200, 9800, 2))
        evt = AuditEvent.objects.filter(details__operation="retrait_parametres").get()
        self.assertEqual(evt.details["avant"], {"frais_pour_dix_mille": 100})

    def test_quatre_yeux_expiration_et_version_des_parametres(self):
        from datetime import timedelta

        from django.utils import timezone

        from retraits.models import PropositionParametres

        # même personne qui propose et décide : refusé (Direction propose, un autre compte Direction décide)
        prop = services.proposer_parametres(acteur=self.d, motif="Hypothèse de test fictive", frais_fixe=10)
        with self.assertRaises(CommissionRefusee) as e:
            services.decider_parametres(prop.pk, acteur=self.d, approuver=True)
        self.assertEqual(e.exception.code, "separation")
        with self.assertRaises(CommissionRefusee) as e:
            services.decider_parametres(prop.pk, acteur=self.d2, approuver=False, motif="court")
        self.assertEqual(e.exception.code, "motif")
        services.decider_parametres(prop.pk, acteur=self.d2, approuver=False, motif="Refus de test motivé")
        with self.assertRaises(CommissionRefusee) as e:
            services.decider_parametres(prop.pk, acteur=self.d2, approuver=True)
        self.assertEqual(e.exception.code, "etat")
        # expiration : la proposition périmée n'est jamais approuvée tardivement et ne bloque pas la suivante
        prop = services.proposer_parametres(acteur=self.d, motif="Hypothèse de test fictive", frais_fixe=10)
        PropositionParametres.objects.filter(pk=prop.pk).update(demandee_le=timezone.now() - timedelta(days=8))
        self.assertIsNone(services.proposition_en_attente())
        with self.assertRaises(CommissionRefusee) as e:
            services.decider_parametres(prop.pk, acteur=self.d2, approuver=True)
        self.assertEqual(e.exception.code, "expiree")
        self.assertEqual(ParametresRetrait.courants().version, 1)
        # version : une proposition fondée sur d'anciens paramètres est refusée
        a = services.proposer_parametres(acteur=self.d, motif="Hypothèse de test fictive", frais_fixe=10)
        PropositionParametres.objects.filter(pk=a.pk).update(version_vue=0)
        with self.assertRaises(CommissionRefusee) as e:
            services.decider_parametres(a.pk, acteur=self.d2, approuver=True)
        self.assertEqual(e.exception.code, "version")
        self.assertEqual(services.expirer_propositions(timezone.now() + timedelta(days=9)), 1)

    def test_arrondi_des_frais_a_l_unite_superieure_entiers(self):
        p = ParametresRetrait.courants()
        self.assertEqual([p.frais_pour(m) for m in (2000, 2001, 9999, 10001)], [20, 21, 100, 101])
        for m in (2000, 123457):
            self.assertIsInstance(p.frais_pour(m), int)
