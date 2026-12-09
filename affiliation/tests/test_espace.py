"""LOT 04, phase D : espace affilié (accès par statut, IDOR, confidentialité, aucune commission, échappement)."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from accounts.roles import DIRECTION
from accounts.tests.outils import client_beauty, creer_compte
from affiliation import cycle, liens
from affiliation.models import AttributionVente, LienAffilie, ModeAttribution
from reservations.models import DemandeReservation
from reservations.tests.outils import activer, catalogue
from reservations.tests.test_revues import formulaire

from .outils import MDP, actif, candidat, lien_de, ouvrir

ESPACE = ["/affilies/espace/", "/affilies/liens/", "/affilies/statistiques/", "/affilies/securite/", "/affilies/aide/"]


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=10)
        activer()
        self.direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        ouvrir()

    def connecte(self, affilie):
        nav = client_beauty()
        nav.post("/affilies/connexion/", {"email": affilie.email, "mot_de_passe": MDP})
        return nav


class Acces(Base):
    def test_anonyme_redirige_partout_et_pages_publiques_ouvertes(self):
        nav = client_beauty()
        for url in ESPACE:
            self.assertEqual(nav.get(url).status_code, 302, url)
        for url in ("/affilies/", "/affilies/candidater/", "/affilies/connexion/"):
            self.assertEqual(nav.get(url).status_code, 200, url)

    def test_candidat_non_actif_voit_son_statut_mais_ni_liens_ni_statistiques(self):
        a = candidat()
        nav = self.connecte(a)
        self.assertEqual(nav.get("/affilies/espace/").status_code, 200)
        self.assertEqual(nav.get("/affilies/liens/").status_code, 302)
        self.assertEqual(nav.get("/affilies/statistiques/").status_code, 302)
        nav.post("/affilies/espace/", {"action": "soumettre"})
        a.refresh_from_db()
        self.assertEqual(a.statut, "en_attente")
        self.assertContains(nav.get("/affilies/espace/"), "examine")

    def test_candidature_par_le_formulaire_reponse_uniforme(self):
        nav = client_beauty()
        donnees = {
            "nom_affiche": "Awa A.",
            "email": "awa@example.com",
            "telephone": "699 11 22 33",
            "canal": "whatsapp",
            "mot_de_passe": MDP,
            "charte": "on",
        }
        r1 = nav.post("/affilies/candidater/", donnees)
        r2 = client_beauty().post(
            "/affilies/candidater/", {**donnees, "telephone": "677 00 11 22"}
        )  # adresse déjà connue
        self.assertEqual(
            (r1.status_code, r2.status_code, r1["Location"], r2["Location"]),
            (302, 302, "/affilies/connexion/", "/affilies/connexion/"),
        )

    def test_candidatures_fermees_message_et_aucun_compte(self):
        ouvrir(candidatures=False)
        nav = client_beauty()
        r = nav.post(
            "/affilies/candidater/",
            {
                "nom_affiche": "Awa A.",
                "email": "awa@example.com",
                "telephone": "699 11 22 33",
                "canal": "whatsapp",
                "mot_de_passe": MDP,
                "charte": "on",
            },
        )
        self.assertEqual(r.status_code, 400)
        self.assertContains(r, "ne sont pas ouvertes", status_code=400)

    def test_suspendu_voit_son_statut_sans_nouveaux_liens(self):
        a = actif(self.direction)
        nav = self.connecte(a)
        cycle.decider(a.pk, acteur=self.direction, action="suspendre", motif="Signalement en cours d'examen")
        nav = self.connecte(a)  # reconnexion possible : statut visible, historique conservé
        self.assertEqual(nav.get("/affilies/espace/").status_code, 200)
        self.assertContains(nav.get("/affilies/espace/"), "suspendu")
        self.assertEqual(nav.get("/affilies/liens/").status_code, 302)


class Liens(Base):
    def test_creation_copie_partage_manuels_et_mention_de_partenariat(self):
        a = actif(self.direction)
        nav = self.connecte(a)
        r = nav.post("/affilies/liens/", {"produit": "serum-test", "canal": "whatsapp"})
        self.assertEqual(r.status_code, 302)
        page = nav.get("/affilies/liens/")
        lien = LienAffilie.objects.get()
        self.assertContains(page, f"?aff={lien.code}")
        self.assertContains(page, "Lien de partenariat")
        self.assertContains(page, "https://wa.me/?text=")
        self.assertContains(page, "Lien de partenariat")
        self.assertContains(page, "js/affilie.js")
        corps = page.content.decode()
        for interdit in (a.email, a.telephone, "699", a.nom_affiche):
            self.assertNotIn(
                interdit, corps.split("<main")[1] if "<main" in corps else corps
            )  # aucune donnée personnelle dans le lien

    def test_limite_de_liens_actifs_et_produit_inconnu(self):
        ouvrir(liens_max=2)
        a = actif(self.direction)
        nav = self.connecte(a)
        for _i in range(3):
            nav.post("/affilies/liens/", {"produit": "", "canal": "autre"})
        self.assertEqual(LienAffilie.objects.filter(affilie=a).count(), 2)
        with self.assertRaises(liens.LienRefuse):
            liens.creer_lien(a.pk, produit_slug="n-existe-pas")

    def test_idor_revocation_du_lien_d_un_autre_affilie_introuvable_et_sans_effet(self):
        a = actif(self.direction)
        b = actif(self.direction, email="bea@example.com", telephone="677 00 11 22", nom="Bea B.")
        lb = lien_de(b)
        nav = self.connecte(a)
        self.assertEqual(nav.post(f"/affilies/liens/{lb.pk}/revoquer/").status_code, 404)
        self.assertEqual(
            nav.post("/affilies/liens/999999/revoquer/").status_code, 404
        )  # même réponse qu'un lien inexistant
        lb.refresh_from_db()
        self.assertTrue(lb.valide())
        la = lien_de(a)
        self.assertEqual(nav.post(f"/affilies/liens/{la.pk}/revoquer/").status_code, 302)
        la.refresh_from_db()
        self.assertFalse(la.valide())
        self.assertEqual(nav.post(f"/affilies/liens/{la.pk}/revoquer/").status_code, 302)  # idempotent

    def test_liste_ne_montre_que_ses_propres_liens(self):
        a = actif(self.direction)
        b = actif(self.direction, email="bea@example.com", telephone="677 00 11 22", nom="Bea B.")
        lien_de(b)
        nav = self.connecte(a)
        self.assertNotContains(nav.get("/affilies/liens/"), LienAffilie.objects.get(affilie=b).code)

    def test_nom_affiche_echappe_xss(self):
        a = actif(self.direction, email="xss@example.com", telephone="677 00 11 25", nom="<script>x()</script>")
        nav = self.connecte(a)
        for url in ESPACE:
            self.assertNotIn(b"<script>x()", nav.get(url).content)


class Statistiques(Base):
    def test_agregats_de_ses_ventes_sans_donnee_client_ni_montant_ni_solde(self):
        a = actif(self.direction)
        autre = actif(self.direction, email="bea@example.com", telephone="677 00 11 22", nom="Bea B.")
        nav_client = client_beauty()
        nav_client.post(
            "/reserver/SERUM-30/",
            formulaire(
                cle="cle-stats-0000000000000001", telephone="6 55 00 00 11", prenom="PrenomSecret", nom="NomSecret"
            ),
        )
        d = DemandeReservation.objects.get()
        AttributionVente.objects.create(demande=d, affilie=a, mode=ModeAttribution.AUTOMATIQUE)
        nav = self.connecte(a)
        page = nav.get("/affilies/statistiques/")
        corps = page.content.decode()
        self.assertEqual(page.context["stats"]["demandes"], 1)
        self.assertEqual(page.context["stats"]["actives"], 1)
        for secret in ("PrenomSecret", "NomSecret", "655000011", d.reference, "14 500", "14500", "Solde", "solde :"):
            self.assertNotIn(secret, corps)
        self.assertContains(page, "Aucune commission")
        # l'autre affilié ne voit rien de cette vente
        self.assertEqual(self.connecte(autre).get("/affilies/statistiques/").context["stats"]["demandes"], 0)

    def test_requetes_bornees_quel_que_soit_le_volume(self):
        a = actif(self.direction)
        nav = self.connecte(a)
        nav.get("/affilies/statistiques/")
        with CaptureQueriesContext(connection) as petit:
            nav.get("/affilies/statistiques/")
        for i in range(12):
            nav2 = client_beauty()
            nav2.post("/reserver/SERUM-30/", formulaire(cle=f"cle-stats-n1-{i:016d}", telephone=f"6 55 00 10 {i:02d}"))
        for d in DemandeReservation.objects.all():
            AttributionVente.objects.create(demande=d, affilie=a, mode=ModeAttribution.AUTOMATIQUE)
        with CaptureQueriesContext(connection) as grand:
            nav.get("/affilies/statistiques/")
        self.assertEqual(len(petit), len(grand))  # pas de N+1
        for _i in range(8):
            lien_de(a)
        nav.get("/affilies/liens/")
        with CaptureQueriesContext(connection) as liste:
            nav.get("/affilies/liens/")
        self.assertLessEqual(len(liste), 14)


class Securite(Base):
    def test_aucune_commission_aucun_retrait_aucune_route(self):
        a = actif(self.direction)
        nav = self.connecte(a)
        for url in ("/affilies/retrait/", "/affilies/solde/", "/affilies/numero/"):
            self.assertEqual(nav.get(url).status_code, 404, url)
        # LOT 05 : la page des commissions existe mais, par défaut, n'affiche que « non activées », sans montant.
        page = nav.get("/affilies/commissions/")
        self.assertContains(page, "ne sont pas activées")
        self.assertNotContains(page, 'dd class="num"')  # aucun montant affiché

    def test_entetes_de_securite_et_cache_des_pages_d_espace(self):
        a = actif(self.direction)
        nav = self.connecte(a)
        r = nav.get("/affilies/espace/")
        self.assertIn("no-store", r["Cache-Control"])
        self.assertEqual(r["Referrer-Policy"], "same-origin")
        self.assertIn("script-src 'self'", r["Content-Security-Policy"])
        self.assertNotIn(b" onclick=", r.content)
