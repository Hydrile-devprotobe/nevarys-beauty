"""LOT 06 : écrans WORKSHOP des retraits — droits serveur, confirmations, masquage, requêtes bornées."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse as _reverse

from accounts.roles import LECTURE
from accounts.tests.outils import client_workshop, connecter, creer_compte
from retraits import services
from retraits.models import DemandeRetrait

from .outils import preparer


def reverse(nom, args=None):
    return _reverse(nom, args=args, urlconf="nevarys.urls_workshop")


class Ecrans(TestCase):
    def setUp(self):
        preparer(self, numero="+237655000004")  # scénario 04 : incertain
        self.lecture = creer_compte(email="lecture@nevarys.test", role=LECTURE)
        self.d_ref, _c = services.demander_retrait(self.a1.pk, 10000, "ecran")

    def nav(self, compte):
        c = client_workshop()
        connecter(c, compte)
        return c

    def test_matrice_d_acces(self):
        url_liste = reverse("workshop:retraits")
        for nom, compte, attendu in (
            ("finance", self.e["finance"], 200),
            ("direction", self.e["direction"], 200),
            ("ventes", self.e["ventes"], 403),
            ("lecture", self.lecture, 403),
        ):
            n = self.nav(compte)
            for page in (
                url_liste,
                reverse("workshop:retrait", [self.d_ref.pk]),
                reverse("workshop:retraits_incidents"),
                reverse("workshop:retraits_parametres"),
            ):
                self.assertEqual(n.get(page).status_code, attendu, (nom, page))

    def test_aucune_donnee_client_numero_masque_seulement(self):
        n = self.nav(self.e["finance"])
        for page in (reverse("workshop:retraits"), reverse("workshop:retrait", [self.d_ref.pk])):
            contenu = n.get(page).content.decode()
            self.assertNotIn("+237655000004", contenu)
            self.assertNotIn(self.a1.email, contenu)
            self.assertIn(self.a1.code_public, contenu)
        self.assertContains(n.get(reverse("workshop:retrait", [self.d_ref.pk])), "+237 6** *** 004")
        self.assertContains(n.get(reverse("workshop:retraits")), "Simulation")

    def test_decisions_avec_droits_serveur_confirmation_et_personnes_distinctes(self):
        url = reverse("workshop:retrait", [self.d_ref.pk])
        f, f2, d = self.nav(self.e["finance"]), self.nav(self.e["finance2"]), self.nav(self.e["direction"])
        d.post(url, {"action": "revue_ok", "confirme": "oui"})  # la Direction ne fait pas la revue
        self.assertEqual(d.post(url, {"action": "revue_ok", "confirme": "oui"}).status_code, 403)
        f.post(url, {"action": "revue_ok"})  # sans « Je confirme »
        self.d_ref.refresh_from_db()
        self.assertEqual(self.d_ref.statut, "reserve")
        f.post(url, {"action": "revue_ok", "confirme": "oui"})
        self.assertEqual(f.post(url, {"action": "approbation_ok", "confirme": "oui"}).status_code, 403)
        d.post(url, {"action": "approbation_ok", "confirme": "oui"})
        self.d_ref.refresh_from_db()
        self.assertEqual(self.d_ref.statut, "approuve")
        self.assertEqual(d.post(url, {"action": "soumettre", "confirme": "oui"}).status_code, 403)
        f2.post(url, {"action": "soumettre", "confirme": "oui"})
        self.d_ref.refresh_from_db()
        self.assertEqual(self.d_ref.statut, "incertain")  # scénario 04 : fonds conservés
        page = f2.get(url).content.decode()
        self.assertIn("Issue incertaine", page)
        self.assertNotIn("Soumettre (simulation)", page)  # aucun bouton d'émission : pas d'incitation au rejeu

    def test_incidents_et_parametres_a_quatre_yeux(self):
        d = DemandeRetrait.objects.get(pk=self.d_ref.pk)
        services.revoir(d.pk, acteur=self.e["finance"], accepter=True)
        services.approuver(d.pk, acteur=self.e["direction"], accepter=True)
        services.soumettre(d.pk, acteur=self.e["finance2"])
        f, dn = self.nav(self.e["finance"]), self.nav(self.e["direction"])
        incident = d.incidents.get()
        page = reverse("workshop:retraits_incidents")
        f.post(
            page,
            {
                "action": "proposer",
                "incident": incident.pk,
                "issue": "non_execute",
                "preuve": "Relevé du jour, ligne absente",
                "confirme": "oui",
            },
        )
        incident.refresh_from_db()
        self.assertEqual(incident.issue_proposee, "non_execute")
        version = services.version_proposition(incident)
        f.post(
            page, {"action": "valider", "incident": incident.pk, "version": version, "confirme": "oui"}
        )  # même personne
        d.refresh_from_db()
        self.assertEqual(d.statut, "incertain")
        dn.post(page, {"action": "valider", "incident": incident.pk, "version": "ancienne", "confirme": "oui"})
        d.refresh_from_db()
        self.assertEqual(d.statut, "incertain")  # version périmée : la validation ne porte pas la proposition affichée
        dn.post(page, {"action": "valider", "incident": incident.pk, "version": version, "confirme": "oui"})
        d.refresh_from_db()
        self.assertEqual(d.statut, "echec")
        # activation des retraits : demande puis décision par une autre personne
        from retraits.models import ParametresRetrait

        ParametresRetrait.objects.update(actif=False)
        p = reverse("workshop:retraits_parametres")
        f.post(p, {"action": "activer", "motif": "Relance du pilote simulé", "confirme": "oui"})
        self.assertFalse(ParametresRetrait.courants().actif)
        from commissions.models import ActivationSensible

        a = ActivationSensible.objects.get(cible="retraits")
        dn.post(p, {"action": "decider", "activation": a.pk, "decision": "approuver", "confirme": "oui"})
        self.assertTrue(ParametresRetrait.courants().actif)
        r = dn.post(
            p,
            {
                "action": "modifier",
                "frais_pour_dix_mille": "abc",
                "motif": "Hypothèse de test fictive",
                "confirme": "oui",
            },
        )
        self.assertEqual(r.status_code, 400)
        f.post(  # Finance PROPOSE : rien ne change tant qu'une autre personne n'a pas approuvé
            p,
            {
                "action": "modifier",
                "frais_pour_dix_mille": "200",
                "motif": "Hypothèse de test fictive",
                "confirme": "oui",
            },
        )
        self.assertEqual(ParametresRetrait.courants().version, 1)
        from retraits.models import PropositionParametres

        proposition = PropositionParametres.objects.get(statut="demandee")
        dn.post(
            p,
            {"action": "decider_parametres", "proposition": proposition.pk, "decision": "approuver", "confirme": "oui"},
        )
        self.assertEqual(ParametresRetrait.courants().version, 2)
        dn.post(p, {"action": "desactiver", "motif": "Arrêt en attendant un contrôle", "confirme": "oui"})
        self.assertFalse(ParametresRetrait.courants().actif)

    def test_requetes_bornees_quel_que_soit_le_volume(self):
        n = self.nav(self.e["finance"])
        n.get(reverse("workshop:retraits"))
        with CaptureQueriesContext(connection) as petit:
            n.get(reverse("workshop:retraits"))
        for i in range(6):
            services.demander_retrait(self.a1.pk, 2000, f"vol-{i}")
        with CaptureQueriesContext(connection) as grand:
            n.get(reverse("workshop:retraits"))
        self.assertEqual(len(petit), len(grand))

    def test_menu_toujours_sept_rubriques(self):
        from django.test import override_settings

        from workshop.menu import MENU, menu_pour

        self.assertEqual(len(MENU), 7)
        with override_settings(ROOT_URLCONF="nevarys.urls_workshop"):
            groupes = menu_pour(self.e["direction"], "retraits")[0]
            self.assertEqual(len(groupes), 7)


class VuesRefus(TestCase):
    """Branches de refus et actions secondaires des vues WORKSHOP."""

    def setUp(self):
        preparer(self, numero="+237655000001")
        self.d_ref, _c = services.demander_retrait(self.a1.pk, 10000, "vues")

    def nav(self, compte):
        c = client_workshop()
        connecter(c, compte)
        return c

    def test_mise_a_jour_des_statuts_droits_confirmation_et_activation(self):
        url = reverse("workshop:retraits")
        self.assertEqual(self.nav(self.e["direction"]).post(url, {"confirme": "oui"}).status_code, 403)
        f = self.nav(self.e["finance"])
        f.post(url, {})  # sans confirmation
        r = f.post(url, {"confirme": "oui"}, follow=True)
        self.assertContains(r, "Mise à jour")
        from retraits.models import ParametresRetrait

        ParametresRetrait.objects.update(actif=False)
        self.assertContains(f.post(url, {"confirme": "oui"}, follow=True), "ne sont pas activés")
        self.assertContains(f.get(url + "?statut=reserve"), self.d_ref.reference)

    def test_detail_actions_secondaires_et_refus(self):
        url = reverse("workshop:retrait", [self.d_ref.pk])
        f, d = self.nav(self.e["finance"]), self.nav(self.e["direction"])
        self.assertContains(f.post(url, {"action": "inconnue", "confirme": "oui"}, follow=True), "Action inconnue")
        self.assertContains(f.post(url, {"action": "interroger", "confirme": "oui"}, follow=True), "relu")
        self.assertEqual(d.post(url, {"action": "interroger", "confirme": "oui"}).status_code, 403)
        self.assertContains(
            f.post(url, {"action": "revue_rejet", "motif": "court", "confirme": "oui"}, follow=True), "10 caractères"
        )
        d.post(url, {"action": "rejeter", "motif": "Rejet motivé suffisant", "confirme": "oui"})
        self.d_ref.refresh_from_db()
        self.assertEqual(self.d_ref.statut, "rejete")

    def test_rejet_d_un_retrait_approuve_depuis_l_ecran(self):
        d, _c = services.demander_retrait(self.a1.pk, 3000, "appr")
        services.revoir(d.pk, acteur=self.e["finance"], accepter=True)
        services.approuver(d.pk, acteur=self.e["direction"], accepter=True)
        page = self.nav(self.e["direction"]).get(reverse("workshop:retrait", [d.pk]))
        self.assertContains(page, "Rejeter une demande approuvée")
        self.assertNotContains(page, "Soumettre (simulation)")
        self.assertContains(
            self.nav(self.e["finance2"]).get(reverse("workshop:retrait", [d.pk])), "Soumettre (simulation)"
        )

    def test_incidents_et_parametres_actions_inconnues_et_introuvables(self):
        incidents, parametres = reverse("workshop:retraits_incidents"), reverse("workshop:retraits_parametres")
        f, dn = self.nav(self.e["finance"]), self.nav(self.e["direction"])
        self.assertContains(f.post(incidents, {"action": "x", "confirme": "oui"}, follow=True), "Action inconnue")
        self.assertContains(
            f.post(
                incidents, {"action": "valider", "incident": "999999", "confirme": "oui", "version": ""}, follow=True
            ),
            "introuvable",
        )
        self.assertEqual(dn.post(parametres, {"action": "x", "confirme": "oui"}).status_code, 400)
        r = dn.post(
            parametres,
            {"action": "decider", "activation": "999999", "decision": "approuver", "confirme": "oui"},
            follow=True,
        )
        self.assertContains(r, "introuvable")
        self.assertEqual(
            self.nav(self.e["ventes"])
            .post(parametres, {"action": "modifier", "motif": "Hypothèse de test fictive", "confirme": "oui"})
            .status_code,
            403,
        )
        self.assertContains(
            dn.post(
                parametres,
                {"action": "decider_parametres", "proposition": "999999", "decision": "approuver", "confirme": "oui"},
                follow=True,
            ),
            "introuvable",
        )
        self.assertEqual(f.get(parametres + "?x=1").status_code, 200)
