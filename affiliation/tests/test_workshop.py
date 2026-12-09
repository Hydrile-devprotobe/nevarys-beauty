"""LOT 04, phase D : rubrique WORKSHOP Affiliés (permissions positives et négatives, confidentialité, menu)."""

from django.test import TestCase, override_settings
from django.urls import reverse as _reverse

from accounts.roles import DIRECTION, FINANCE, LECTURE, LOGISTIQUE, VENTES
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from affiliation import comptes
from affiliation.models import AnomalieAffiliation, AttributionVente, ParametresAffiliation, StatutAffilie
from reservations.models import DemandeReservation
from reservations.tests.outils import activer, catalogue
from reservations.tests.test_revues import formulaire
from workshop.menu import MENU, menu_pour

from .outils import MDP, actif, candidat, lien_de, ouvrir


def reverse(nom, args=None):
    return _reverse(nom, args=args, urlconf="nevarys.urls_workshop")


PAGES = [
    "affilies",
    "affilies_liste",
    "affilies_liens",
    "affilies_attributions",
    "affilies_anomalies",
    "affilies_journal",
]


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=10)
        activer()
        self.direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        self.ventes = creer_compte(email="ventes@nevarys.test", role=VENTES)
        self.lecture = creer_compte(email="lecture@nevarys.test", role=LECTURE)
        self.finance = creer_compte(email="finance@nevarys.test", role=FINANCE)
        self.logistique = creer_compte(email="log@nevarys.test", role=LOGISTIQUE)
        ouvrir()
        self.affilie = actif(self.direction)
        self.lien = lien_de(self.affilie, produit_slug="serum-test")

    def nav(self, compte):
        n = client_workshop()
        connecter(n, compte)
        return n


class Acces(Base):
    def test_matrice_permissions_pages(self):
        attendu = {"direction": 200, "ventes": 200, "lecture": 403, "finance": 403, "logistique": 403}
        comptes_ = {
            "direction": self.direction,
            "ventes": self.ventes,
            "lecture": self.lecture,
            "finance": self.finance,
            "logistique": self.logistique,
        }
        for nom, code in attendu.items():
            n = self.nav(comptes_[nom])
            for page in PAGES:
                self.assertEqual(n.get(reverse(f"workshop:{page}")).status_code, code, (nom, page))

    def test_reglages_reserves_a_la_direction(self):
        self.assertEqual(self.nav(self.direction).get(reverse("workshop:affilies_reglages")).status_code, 200)
        self.assertEqual(self.nav(self.ventes).get(reverse("workshop:affilies_reglages")).status_code, 403)

    def test_anonyme_et_affilie_connecte_sur_beauty_refuses(self):
        self.assertEqual(client_workshop().get(reverse("workshop:affilies")).status_code, 302)
        n = client_beauty()
        n.post("/affilies/connexion/", {"email": self.affilie.email, "mot_de_passe": MDP})
        self.assertEqual(n.get("/affilies/liste/").status_code, 404)  # aucune route WORKSHOP sur l'hôte BEAUTY

    def test_ventes_ne_valide_ni_ne_suspend_ni_ne_regle(self):
        n = self.nav(self.ventes)
        c = candidat(email="nouveau@example.com", telephone="677 00 11 24", nom="Nina N.")
        comptes.soumettre(c.pk)
        self.assertEqual(n.post(reverse("workshop:affilies"), {"affilie": c.pk, "action": "valider"}).status_code, 403)
        self.assertEqual(
            n.post(
                reverse("workshop:affilie", args=[self.affilie.code_public]),
                {"action": "suspendre", "motif": "Tentative non habilitée ici"},
            ).status_code,
            403,
        )
        self.assertEqual(
            n.post(reverse("workshop:affilies_reglages"), {"fenetre_jours": 3, "liens_max": 3}).status_code, 403
        )
        c.refresh_from_db()
        self.affilie.refresh_from_db()
        self.assertEqual((c.statut, self.affilie.statut), (StatutAffilie.EN_ATTENTE, StatutAffilie.ACTIF))
        self.assertEqual(ParametresAffiliation.courants().fenetre_jours, 7)

    @override_settings(ROOT_URLCONF="nevarys.urls_workshop")
    def test_menu_toujours_sept_rubriques_et_entree_affilies(self):
        self.assertEqual(len(MENU), 7)
        affilies = next(g for g in MENU if g.cle == "affilies")
        self.assertEqual(len(affilies.entrees), 1)
        self.assertTrue(menu_pour(self.direction, "affilies"))
        rendu = self.nav(self.direction).get(reverse("workshop:affilies")).content.decode()
        self.assertIn("Candidatures", rendu)
        self.assertNotIn("Affiliés (à venir)", rendu)


class Decisions(Base):
    def test_validation_par_l_ecran_puis_suspension_et_journal(self):
        c = candidat(email="nouveau@example.com", telephone="677 00 11 24", nom="Nina N.")
        comptes.soumettre(c.pk)
        n = self.nav(self.direction)
        page = n.get(reverse("workshop:affilies"))
        self.assertContains(page, "Nina N.")
        self.assertContains(page, "nouveau@example.com")  # coordonnées visibles pour valider (Direction seulement)
        n.post(reverse("workshop:affilies"), {"affilie": c.pk, "action": "valider"})
        c.refresh_from_db()
        self.assertEqual(c.statut, StatutAffilie.ACTIF)
        n.post(
            reverse("workshop:affilie", args=[c.code_public]),
            {"action": "suspendre", "motif": "Signalement en cours d'examen", "confirme": "oui"},
        )
        c.refresh_from_db()
        self.assertEqual(c.statut, StatutAffilie.SUSPENDU)
        journal = n.get(reverse("workshop:affilies_journal")).content.decode()
        self.assertIn("suspendre", journal)
        for secret in ("nouveau@example.com", "677", MDP):
            self.assertNotIn(secret, journal)  # aucune donnée personnelle ni secret dans le journal

    def test_ventes_ne_voit_aucune_coordonnee_d_affilie(self):
        c = candidat(email="nouveau@example.com", telephone="677 00 11 24", nom="Nina N.")
        comptes.soumettre(c.pk)
        page = self.nav(self.ventes).get(reverse("workshop:affilies"))
        self.assertContains(page, "Nina N.")
        self.assertNotContains(page, "nouveau@example.com")
        self.assertNotContains(page, "+237677")
        det = self.nav(self.ventes).get(reverse("workshop:affilie", args=[c.code_public]))
        self.assertNotContains(det, "nouveau@example.com")

    def test_revocation_de_lien_par_le_personnel(self):
        n = self.nav(self.direction)
        n.post(reverse("workshop:affilies_liens"), {"lien": self.lien.pk})
        self.lien.refresh_from_db()
        self.assertFalse(self.lien.valide())
        self.assertEqual(
            self.nav(self.ventes).post(reverse("workshop:affilies_liens"), {"lien": self.lien.pk}).status_code, 403
        )  # Ventes ne révoque pas

    def test_reglages_valides_bornes_et_audites(self):
        n = self.nav(self.direction)
        n.post(reverse("workshop:affilies_reglages"), {"fenetre_jours": "400", "liens_max": "3"})
        self.assertEqual(ParametresAffiliation.courants().fenetre_jours, 7)
        n.post(
            reverse("workshop:affilies_reglages"), {"fenetre_jours": "14", "liens_max": "3", "capture_publique": "1"}
        )
        p = ParametresAffiliation.courants()
        self.assertEqual(
            (p.fenetre_jours, p.liens_max, p.capture_publique, p.candidatures_ouvertes), (14, 3, True, False)
        )


class Attributions(Base):
    def test_attribution_manuelle_par_l_ecran_et_aucun_client_affiche(self):
        nav = client_beauty()
        self.compteur = 1
        nav.post(
            "/reserver/SERUM-30/",
            formulaire(
                cle="cle-ecran-attribution-0000001", telephone="6 55 00 00 09", prenom="Prenom-Client", nom="Nom-Client"
            ),
        )
        d = DemandeReservation.objects.get()
        n = self.nav(self.ventes)
        n.post(
            reverse("workshop:affilies_attributions"),
            {
                "demande": d.reference,
                "affilie": self.affilie.code_public,
                "justification": "Le client cite l'affiliée lors de l'appel",
            },
        )
        a = AttributionVente.objects.get()
        self.assertEqual(a.demande_id, d.pk)
        page = n.get(reverse("workshop:affilies_attributions")).content.decode()
        self.assertIn(d.reference, page)
        for pii in ("Prenom-Client", "Nom-Client", "+237655000009", "655000009"):
            self.assertNotIn(pii, page)  # aucune donnée de client dans la rubrique Affiliés
        self.assertEqual(
            self.nav(self.lecture)
            .post(reverse("workshop:affilies_attributions"), {"demande": d.reference})
            .status_code,
            403,
        )

    def test_anomalies_revue_par_gerer_seulement(self):
        a = AnomalieAffiliation.objects.create(type="lien_inactif", affilie=self.affilie, code_lien=self.lien.code)
        self.assertEqual(
            self.nav(self.ventes).post(reverse("workshop:affilies_anomalies"), {"anomalie": a.pk}).status_code, 403
        )
        self.nav(self.direction).post(reverse("workshop:affilies_anomalies"), {"anomalie": a.pk})
        a.refresh_from_db()
        self.assertIsNotNone(a.traitee_le)

    @override_settings(ROOT_URLCONF="nevarys.urls_workshop")
    def test_compteurs_a_traiter_agregats_seulement(self):
        c = candidat(email="nouveau@example.com", telephone="677 00 11 24", nom="Nina N.")
        comptes.soumettre(c.pk)
        AnomalieAffiliation.objects.create(type="lien_inactif")
        from workshop.menu import a_traiter

        res = a_traiter(self.direction)
        self.assertEqual(res["affilies"]["nombre"], 1)
        self.assertEqual(res["affilies_anomalies"]["nombre"], 1)
        self.assertNotIn("affilies", a_traiter(self.lecture))


class Requetes(Base):
    """Phase F : les listes WORKSHOP exécutent un nombre de requêtes indépendant du volume (pas de N+1)."""

    def compter(self, nav, nom):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        nav.get(reverse(f"workshop:{nom}"))  # échauffement (sessions, caches de permissions)
        with CaptureQueriesContext(connection) as c:
            self.assertEqual(nav.get(reverse(f"workshop:{nom}")).status_code, 200)
        return len(c)

    def test_nombre_de_requetes_constant_quand_le_volume_augmente(self):
        nav = self.nav(self.direction)
        premiere = client_beauty()
        premiere.post("/reserver/SERUM-30/", formulaire(cle="cle-vol-0-000000000000001", telephone="6 55 40 09 00"))
        AttributionVente.objects.create(
            demande=DemandeReservation.objects.get(), affilie=self.affilie, mode="automatique", lien=self.lien
        )  # base non vide : on compare une liste non vide à une liste plus grande
        avant = {nom: self.compter(nav, nom) for nom in PAGES}
        for i in range(8):
            a = actif(self.direction, email=f"vol{i}@example.com", telephone=f"677 20 30 4{i}", nom=f"Vol {i}.")
            lien_de(a)
            lien_de(a, produit_slug="serum-test")
            n = client_beauty()
            n.post("/reserver/SERUM-30/", formulaire(cle=f"cle-vol-n1-{i:016d}", telephone=f"6 55 40 10 {i:02d}"))
        for d in DemandeReservation.objects.all()[:6]:
            AttributionVente.objects.get_or_create(
                demande=d, defaults={"affilie": self.affilie, "mode": "automatique", "lien": self.lien}
            )
        apres = {nom: self.compter(nav, nom) for nom in PAGES}
        for nom in PAGES:
            self.assertEqual(avant[nom], apres[nom], f"{nom} : {avant[nom]} → {apres[nom]} requêtes")
            self.assertLessEqual(apres[nom], 35, nom)  # menu, compteurs, session : constant
