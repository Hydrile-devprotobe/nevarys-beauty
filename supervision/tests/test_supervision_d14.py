"""D14 — supervision : mesures réelles, aucun état simulé, tâches, messages sortants, sauvegardes, incidents."""

from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_workshop, connecter, creer_compte
from operations.models import OutboxMessage, StatutMessage
from supervision import services
from supervision.models import Incident, PassageTache, SauvegardeDeclaree, StatutIncident


class Base(TestCase):
    def connecte(self, role, email):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav

    def message(self, statut=StatutMessage.ECHEC, dest="client@example.com", **kw):
        return OutboxMessage.objects.create(
            type="recu",
            cle_dedup=f"t:{OutboxMessage.objects.count()}",
            destinataire=dest,
            statut=statut,
            prochain_essai=timezone.now(),
            contexte={"code": "123456"},
            **kw,
        )


class ServicesTests(Base):
    def test_taches_inconnu_sans_passage_puis_ok_puis_alerte_si_ancien(self):
        self.assertEqual(services.taches()["etat"], "inconnu")  # jamais « ok » sans mesure
        PassageTache.objects.create(ok=True)
        self.assertEqual(services.taches()["etat"], "ok")
        PassageTache.objects.update(cree_le=timezone.now() - timedelta(minutes=30))
        self.assertEqual(services.taches()["etat"], "alerte")
        PassageTache.objects.create(ok=False, erreur="OperationalError")
        self.assertEqual(services.taches()["etat"], "alerte")

    def test_sauvegardes_alerte_sans_declaration_ou_trop_ancienne(self):
        self.assertEqual(services.sauvegardes()["etat"], "alerte")
        s = SauvegardeDeclaree.objects.create(effectuee_le=timezone.now() - timedelta(hours=2), lieu="Stockage externe")
        self.assertEqual(services.sauvegardes()["etat"], "ok")
        self.assertIn("non testée", services.sauvegardes()["detail"])
        SauvegardeDeclaree.objects.filter(pk=s.pk).update(effectuee_le=timezone.now() - timedelta(days=5))
        self.assertEqual(services.sauvegardes()["etat"], "alerte")

    def test_base_et_migrations_reelles(self):
        self.assertEqual(services.base_de_donnees()["etat"], "ok")
        self.assertEqual(services.migrations()["etat"], "ok")

    def test_messages_sortants_alerte_si_echec_definitif(self):
        self.assertEqual(services.messages_sortants()["etat"], "ok")
        self.message()
        self.assertEqual(services.messages_sortants()["etat"], "alerte")

    def test_etat_global_compte_les_alertes_et_aucune_integration_n_est_donnee_pour_active(self):
        etat = services.etat_global()
        self.assertGreaterEqual(etat["alertes"], 1)  # aucune sauvegarde déclarée
        self.assertTrue(all(i["etat"] in ("ok", "inconnu") for i in etat["integrations"]))
        self.assertNotIn("simulé", " ".join(c["detail"] for c in etat["controles"]).lower())

    def test_la_boucle_de_taches_enregistre_chaque_passage(self):
        # la boucle ferme les connexions périmées : inoffensif en production, mais on ne ferme pas celle du test
        with mock.patch("storefront.management.commands.nevarys_taches.close_old_connections"):
            call_command("nevarys_taches", "--une-fois", stdout=StringIO())
        passage = PassageTache.objects.get()
        self.assertTrue(passage.ok)
        self.assertGreaterEqual(passage.duree_ms, 0)
        self.assertEqual(services.taches()["etat"], "ok")

    def test_enregistrement_borne_a_2000_passages_et_jamais_bloquant(self):
        PassageTache.objects.bulk_create([PassageTache(ok=True) for _i in range(2005)])
        services.enregistrer_passage(True, 0.01, {"x": 1})
        self.assertLessEqual(PassageTache.objects.count(), 2001)
        services.enregistrer_passage(True, 0.01, {"x": object()})  # valeur non sérialisable : ignorée, sans exception


class WorkshopTests(Base):
    def test_direction_seule(self):
        chemins = [
            "/supervision/",
            "/supervision/taches/",
            "/supervision/messages/",
            "/supervision/sauvegardes/",
            "/supervision/incidents/",
        ]
        direction = self.connecte(DIRECTION, "d1@example.com")
        for c in chemins:
            self.assertEqual(direction.get(c).status_code, 200, c)
        for n, role in enumerate((CATALOGUE, LOGISTIQUE)):
            nav = self.connecte(role, f"r{n}@example.com")
            for c in chemins:
                self.assertEqual(nav.get(c).status_code, 403, c)

    def test_messages_masques_relance_et_abandon_traces(self):
        from operations.models import AuditEvent

        direction = self.connecte(DIRECTION, "d1@example.com")
        echec = self.message(derniere_erreur="SMTPException")
        attente = self.message(statut=StatutMessage.EN_ATTENTE, dest="autre@example.com")
        page = direction.get("/supervision/messages/").content.decode()
        self.assertNotIn("client@example.com", page)
        self.assertNotIn("123456", page)
        self.assertIn("c***@example.com", page)
        direction.post("/supervision/messages/", {"pk": echec.pk, "action": "reessayer"})
        echec.refresh_from_db()
        self.assertEqual((echec.statut, echec.tentatives), (StatutMessage.EN_ATTENTE, 0))
        direction.post("/supervision/messages/", {"pk": attente.pk, "action": "abandonner"})
        attente.refresh_from_db()
        self.assertEqual(attente.statut, StatutMessage.ECHEC)
        direction.post(
            "/supervision/messages/", {"pk": attente.pk, "action": "abandonner"}
        )  # déjà en échec : sans effet
        self.assertEqual(AuditEvent.objects.filter(action=AuditEvent.Action.SUPERVISION).count(), 2)
        self.assertEqual(
            self.connecte(CATALOGUE, "c@example.com")
            .post("/supervision/messages/", {"pk": echec.pk, "action": "reessayer"})
            .status_code,
            403,
        )

    def test_declaration_de_sauvegarde_valide_la_date(self):
        direction = self.connecte(DIRECTION, "d1@example.com")
        futur = (timezone.localtime() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
        self.assertContains(direction.post("/supervision/sauvegardes/", {"effectuee_le": futur, "lieu": "X"}), "futur")
        passe = (timezone.localtime() - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
        direction.post(
            "/supervision/sauvegardes/",
            {"effectuee_le": passe, "lieu": "Stockage externe", "taille_mo": "120", "integrite_verifiee": "on"},
        )
        s = SauvegardeDeclaree.objects.get()
        self.assertEqual((s.lieu, s.integrite_verifiee, s.restauration_testee), ("Stockage externe", True, False))
        self.assertContains(direction.get("/supervision/sauvegardes/"), "Stockage externe")

    def test_cycle_de_vie_d_un_incident(self):
        direction = self.connecte(DIRECTION, "d1@example.com")
        reponse = direction.post(
            "/supervision/incidents/",
            {
                "titre": "Paiements lents",
                "gravite": "majeure",
                "description": "Délais de confirmation élevés.",
                "impact": "Clients en attente",
            },
        )
        i = Incident.objects.get()
        self.assertRedirects(reponse, f"/supervision/incidents/{i.pk}/", fetch_redirect_response=False)
        url = f"/supervision/incidents/{i.pk}/"
        direction.post(url, {"action": "note", "texte": "Prestataire contacté"})
        direction.post(url, {"action": "surveiller", "texte": "Retour à la normale, surveillance"})
        direction.post(url, {"action": "resoudre", "texte": "Résolu", "cause": "Latence du prestataire"})
        i.refresh_from_db()
        self.assertEqual((i.statut, i.cause), (StatutIncident.RESOLU, "Latence du prestataire"))
        self.assertIsNotNone(i.resolu_le)
        self.assertEqual(i.mises_a_jour.count(), 3)
        direction.post(url, {"action": "rouvrir"})
        i.refresh_from_db()
        self.assertEqual((i.statut, i.resolu_le), (StatutIncident.OUVERT, None))
        self.assertContains(direction.post(url, {"action": "note", "texte": ""}), "", status_code=302)

    def test_aucun_incident_automatique(self):
        self.message()
        self.connecte(DIRECTION, "d1@example.com").get("/supervision/")
        self.assertFalse(Incident.objects.exists())
