"""LOT 05, phase D : écrans WORKSHOP (Finance, Affiliés) et espace affilié ; après-vente simulé (R-57, R-58)."""

from datetime import timedelta

from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse as _reverse
from django.utils import timezone

from accounts.roles import LECTURE, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from affiliation.tests.outils import MDP
from commissions import apres_vente, services
from commissions.models import Commission, CorrectionAttribution, DossierRemboursementSimule, RegleCommission

from .outils import programme, socle, vente

URLCONF = "nevarys.urls_workshop"


def reverse(nom, args=None):
    return _reverse(nom, args=args, urlconf=URLCONF)


PAGES = ["commissions", "commissions_regles", "commissions_rapprochement", "commissions_corrections"]


class Ecrans(TestCase):
    def setUp(self):
        socle(self)
        self.commande, self.attribution = vente(self.marche, self.zone, self.a1)
        self.c = services.traiter_commande(self.commande.pk)
        self.lecture = creer_compte(email="lecture@nevarys.test", role=LECTURE)
        self.log = creer_compte(email="log@nevarys.test", role=LOGISTIQUE)

    def nav(self, compte):
        n = client_workshop()
        connecter(n, compte)
        return n

    def test_matrice_d_acces_aucun_acces_par_simple_url(self):
        attendu = {"direction": 200, "finance": 200, "ventes": 200, "lecture": 403, "log": 403}
        comptes = {
            **{k: self.e[k] for k in ("direction", "finance", "ventes")},
            "lecture": self.lecture,
            "log": self.log,
        }
        for nom, compte in comptes.items():
            n = self.nav(compte)
            for page in ["commissions", "commissions_regles", "commissions_rapprochement"]:
                code = n.get(reverse(f"workshop:{page}")).status_code
                self.assertEqual(code, 403 if nom == "ventes" else attendu[nom], (nom, page))
            self.assertEqual(
                n.get(reverse("workshop:commission", [self.c.pk])).status_code,
                403 if nom == "ventes" else attendu[nom],
                nom,
            )
        # revue UX : les Ventes peuvent DEMANDER une correction (page sans montant), jamais décider
        self.assertEqual(self.nav(self.e["ventes"]).get(reverse("workshop:commissions_corrections")).status_code, 200)

    def test_liste_detail_sans_donnee_client_et_bandeau_simulation(self):
        n = self.nav(self.e["finance"])
        page = n.get(reverse("workshop:commissions"))
        self.assertContains(page, "Simulation")
        self.assertContains(page, self.commande.reference)
        self.assertNotContains(page, self.commande.nom)
        self.assertNotContains(page, self.commande.telephone)
        detail = n.get(reverse("workshop:commission", [self.c.pk]))
        self.assertContains(detail, f"calcul:{self.c.cle}")
        self.assertNotContains(detail, self.commande.telephone)

    def test_traiter_reserve_aux_habilites_et_idempotent(self):
        self.assertEqual(self.nav(self.lecture).post(reverse("workshop:commissions")).status_code, 403)
        n = self.nav(self.e["finance"])
        autre, _a = vente(self.marche, self.zone, self.a2)
        n.post(reverse("workshop:commissions"))  # sans « Je confirme » : rien n'est traité
        self.assertEqual(Commission.objects.count(), 1)
        for _i in range(2):
            n.post(reverse("workshop:commissions"), {"confirme": "oui"})
        self.assertEqual(Commission.objects.count(), 2)

    def test_regles_proposition_finance_approbation_direction_et_programme(self):
        n = self.nav(self.e["finance"])
        effet = (timezone.localtime() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
        n.post(
            reverse("workshop:commissions_regles"),
            {
                "action": "proposer",
                "version": "H-ECRAN",
                "taux_pourcent": "4",
                "delai_validation_jours": "10",
                "effet_le": effet,
                "motif": "Hypothèse proposée depuis l'écran",
                "base_hors_taxes": "on",
            },
        )
        r = RegleCommission.objects.get(version="H-ECRAN")
        self.assertEqual(
            n.post(
                reverse("workshop:commissions_regles"), {"action": "approuver", "regle": r.pk, "confirme": "oui"}
            ).status_code,
            403,
        )
        self.assertEqual(  # les Ventes ne touchent pas aux interrupteurs financiers
            self.nav(self.e["ventes"])
            .post(
                reverse("workshop:commissions_regles"),
                {"action": "programme", "actif": "non", "motif": "Arrêt de la simulation", "confirme": "oui"},
            )
            .status_code,
            403,
        )
        d = self.nav(self.e["direction"])
        d.post(reverse("workshop:commissions_regles"), {"action": "approuver", "regle": r.pk})  # sans confirmation
        r.refresh_from_db()
        self.assertEqual(r.statut, "brouillon")
        d.post(reverse("workshop:commissions_regles"), {"action": "approuver", "regle": r.pk, "confirme": "oui"})
        r.refresh_from_db()
        self.assertEqual((r.statut, r.taux_pour_dix_mille), ("approuvee", 400))
        d.post(reverse("workshop:commissions_regles"), {"action": "programme", "actif": "non", "confirme": "oui"})
        from commissions.models import ParametresCommission

        self.assertTrue(ParametresCommission.courants().programme_actif)  # motif obligatoire
        d.post(
            reverse("workshop:commissions_regles"),
            {"action": "programme", "actif": "non", "motif": "Arrêt de la simulation", "confirme": "oui"},
        )

        self.assertFalse(ParametresCommission.courants().programme_actif)

    def test_corrections_par_l_ecran_quatre_yeux(self):
        v = self.nav(self.e["ventes"])  # les Ventes peuvent DEMANDER une correction (jamais décider)
        self.assertEqual(v.get(reverse("workshop:commissions_corrections")).status_code, 200)
        self.assertEqual(self.nav(self.lecture).get(reverse("workshop:commissions_corrections")).status_code, 403)
        f = self.nav(self.e["finance"])
        f.post(
            reverse("workshop:commissions_corrections"),
            {
                "action": "demander",
                "type": "transfert",
                "commande": self.commande.reference,
                "nouvel_affilie": self.a2.code_public,
                "motif": "Le client cite le lien de la seconde affiliée",
                "preuve": "APPEL-7",
            },
        )
        correction = CorrectionAttribution.objects.get()
        f.post(
            reverse("workshop:commissions_corrections"),
            {"action": "approuver", "correction": correction.pk, "confirme": "oui"},
        )
        correction.refresh_from_db()
        self.assertEqual(correction.statut, "demandee")  # le demandeur ne décide pas
        f2 = self.nav(self.e["finance2"])
        f2.post(reverse("workshop:commissions_corrections"), {"action": "approuver", "correction": correction.pk})
        correction.refresh_from_db()
        self.assertEqual(correction.statut, "demandee")  # sans « Je confirme », rien n'est décidé
        f2.post(
            reverse("workshop:commissions_corrections"),
            {"action": "approuver", "correction": correction.pk, "confirme": "oui"},
        )
        correction.refresh_from_db()
        self.assertEqual(correction.statut, "approuvee")
        self.assertEqual(Commission.objects.get(statut="en_attente").affilie, self.a2)

    def test_rapprochement_lecture_seule_puis_consigne(self):
        n = self.nav(self.e["finance"])
        r = n.post(reverse("workshop:commissions_rapprochement"), {"action": "lancer"})
        self.assertContains(r, "Aucun constat")
        self.assertEqual(
            self.nav(self.lecture)
            .post(reverse("workshop:commissions_rapprochement"), {"action": "lancer"})
            .status_code,
            403,
        )

    def test_requetes_bornees_quel_que_soit_le_volume(self):
        n = self.nav(self.e["finance"])
        n.get(reverse("workshop:commissions"))
        with CaptureQueriesContext(connection) as petit:
            n.get(reverse("workshop:commissions"))
        for _i in range(8):
            c, _a = vente(self.marche, self.zone, self.a2)
            services.traiter_commande(c.pk)
        with CaptureQueriesContext(connection) as grand:
            n.get(reverse("workshop:commissions"))
        self.assertEqual(len(petit), len(grand))

    def test_menu_toujours_sept_rubriques(self):
        from workshop.menu import MENU, menu_pour

        self.assertEqual(len(MENU), 7)
        with override_settings(ROOT_URLCONF=URLCONF):
            groupes = menu_pour(self.e["direction"], "commissions")[0]
            self.assertEqual(len(groupes), 7)


class EspaceAffilie(TestCase):
    def setUp(self):
        socle(self)
        self.nav = client_beauty()
        self.nav.post("/affilies/connexion/", {"email": self.a1.email, "mot_de_passe": MDP})

    def test_desactive_par_defaut_message_clair_et_aucun_bouton_actif(self):
        page = self.nav.get("/affilies/commissions/")
        self.assertContains(page, "ne sont pas activées")
        self.assertContains(page, "disabled")
        self.assertNotContains(page, "SIMULATION")

    @override_settings(NEVARYS_COMMISSIONS_AFFILIES_SIMULATION=True)
    def test_simulation_ses_soldes_seulement_bandeau_et_seuil_de_detail(self):
        for _i in range(2):
            c, _a = vente(self.marche, self.zone, self.a1)
            services.traiter_commande(c.pk)
        autre, _a = vente(self.marche, self.zone, self.a2, sous_total=99000)
        services.traiter_commande(autre.pk)
        page = self.nav.get("/affilies/commissions/")
        self.assertContains(page, "SIMULATION")
        self.assertIsNone(page.context["soldes"])  # sous le seuil : ni solde ni détail (sort d'une vente précise)
        self.assertFalse(page.context["detail"])
        self.assertNotContains(page, autre.reference)
        self.assertNotContains(page, "Client Fictif")
        for _i in range(3):
            c, _a = vente(self.marche, self.zone, self.a1)
            services.traiter_commande(c.pk)
        page = self.nav.get("/affilies/commissions/")
        self.assertTrue(page.context["detail"])
        self.assertEqual(page.context["soldes"]["attente"], 5000)  # ses 5 ventes, pas les 4 950 de l'autre affiliée
        self.assertNotContains(page, c.reference)  # mois, état et montant seulement

    @override_settings(NEVARYS_COMMISSIONS_AFFILIES_SIMULATION=True)
    def test_programme_coupe_rien_n_est_affiche(self):
        programme(False)
        self.assertContains(self.nav.get("/affilies/commissions/"), "ne sont pas activées")


class ApresVente(TestCase):
    def setUp(self):
        socle(self)

    def test_dossier_retour_paye_quatre_yeux_sans_effet_reel(self):
        commande, _a = vente(self.marche, self.zone, self.a1)
        commande.statut_logistique = "retournee"
        commande.save(update_fields=["statut_logistique"])
        with self.assertRaises(services.CommissionRefusee) as e:
            apres_vente.proposer_dossier(
                commande.pk,
                acteur=self.e["finance"],
                action="remboursement",
                montant=commande.total + 1,
                motif="Colis revenu, client à rembourser",
            )
        self.assertEqual(e.exception.code, "montant")
        dossier = apres_vente.proposer_dossier(
            commande.pk,
            acteur=self.e["finance"],
            action="remboursement",
            montant=commande.total,
            motif="Colis revenu, client à rembourser",
        )
        with self.assertRaises(services.CommissionRefusee) as e:
            apres_vente.decider_dossier(dossier.pk, acteur=self.e["finance"], approuver=True)
        self.assertEqual(e.exception.code, "separation")
        apres_vente.decider_dossier(dossier.pk, acteur=self.e["finance2"], approuver=True)
        dossier.refresh_from_db()
        self.assertEqual((dossier.statut, dossier.simulation), ("approuvee", True))
        self.assertFalse(commande.remboursements.exists())  # aucun remboursement réel
        self.assertEqual(DossierRemboursementSimule.objects.count(), 1)

    def test_commande_non_retournee_refusee(self):
        commande, _a = vente(self.marche, self.zone, self.a1)
        with self.assertRaises(services.CommissionRefusee) as e:
            apres_vente.proposer_dossier(
                commande.pk, acteur=self.e["finance"], action="avoir", montant=0, motif="Tentative sur commande livrée"
            )
        self.assertEqual(e.exception.code, "etat")
