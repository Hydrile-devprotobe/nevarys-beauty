"""D03 — avis clients : preuve d'achat, un avis par ligne, modération, réponse officielle, moyenne."""

from django.test import TestCase

from accounts.roles import CATALOGUE, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from catalog import publication
from catalog.tests.fabriques import produit_complet
from operations.models import AuditEvent
from orders import services as commandes
from orders.models import Commande
from payments.tests.outils import catalogue, passer_commande
from reviews import services
from reviews.models import Avis, StatutAvis


def livrer(commande, paye=True, logistique="livree"):
    Commande.objects.filter(pk=commande.pk).update(
        statut_paiement="paye" if paye else "en_attente", statut_logistique=logistique
    )
    commande.refresh_from_db()
    return commande


class BaseAvis(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=50)
        self.produit = self.variante.produit
        publication.publier(self.produit, None)
        self.commande, _t = passer_commande(self.marche, initier=False)
        self.ligne = self.commande.lignes.get()
        self.jeton = commandes.jeton_de(self.commande)
        self.url = f"/suivi/{self.jeton}/avis/{self.ligne.pk}/"

    def deposer(self, note=5, titre="Superbe", texte="Très belle tenue de parfum.", nav=None):
        return (nav or client_beauty()).post(self.url, {"note": note, "titre": titre, "texte": texte})

    def avis_publie(self, **champs):
        livrer(self.commande)
        self.deposer(**champs)
        avis = Avis.objects.get()
        services.publier(avis, None)
        return avis


class EligibiliteTests(BaseAvis):
    def test_refuse_avant_livraison_et_sans_paiement(self):
        for paye, logistique in ((False, "aucune"), (True, "a_preparer"), (True, "expediee"), (False, "livree")):
            livrer(self.commande, paye=paye, logistique=logistique)
            reponse = self.deposer()
            self.assertEqual(reponse.status_code, 302)
            self.assertEqual(Avis.objects.count(), 0, (paye, logistique))
            self.assertRedirects(client_beauty().get(self.url), f"/suivi/{self.jeton}/", fetch_redirect_response=False)

    def test_service_refuse_aussi_hors_vue(self):
        with self.assertRaises(services.AvisRefuse):
            services.deposer(self.ligne, 5)

    def test_commande_livree_et_payee_autorise_le_depot_sans_compte(self):
        livrer(self.commande)
        self.assertContains(client_beauty().get(self.url), "Donner mon avis")
        reponse = self.deposer()
        self.assertRedirects(reponse, f"/suivi/{self.jeton}/", fetch_redirect_response=False)
        avis = Avis.objects.get()
        self.assertEqual((avis.statut, avis.note, avis.produit), (StatutAvis.EN_ATTENTE, 5, self.produit))
        self.assertIsNone(avis.client)

    def test_un_seul_avis_par_ligne(self):
        livrer(self.commande)
        self.deposer()
        reponse = client_beauty().get(self.url)
        self.assertRedirects(reponse, f"/suivi/{self.jeton}/", fetch_redirect_response=False)
        self.deposer(note=1, titre="Autre")
        self.assertEqual(Avis.objects.count(), 1)
        with self.assertRaises(services.AvisRefuse):
            services.deposer(self.ligne, 4)

    def test_chaque_ligne_a_son_avis(self):
        autre = produit_complet(slug="autre", sku="AUTRE-1", stock=10)
        publication.publier(autre, None)
        commande = commandes.creer_commande(
            self.marche,
            [commandes.LigneDemandee("SERUM-30", 1), commandes.LigneDemandee("AUTRE-1", 1)],
            commandes.Coordonnees("Aïcha Ngono", "+237699000000", "a@example.com", "douala-pilote", "Akwa", ""),
            "mtn",
            "web",
            fournisseur="simule",
        )
        livrer(commande)
        for ligne in commande.lignes.all():
            services.deposer(ligne, 4)
        self.assertEqual(Avis.objects.filter(ligne__commande=commande).count(), 2)

    def test_jeton_invalide_ou_ligne_d_une_autre_commande_introuvable(self):
        livrer(self.commande)
        autre, _t = passer_commande(self.marche, telephone="+237699000001", initier=False)
        self.assertEqual(client_beauty().get(f"/suivi/jeton-bidon/avis/{self.ligne.pk}/").status_code, 404)
        ligne_autre = autre.lignes.get()
        self.assertEqual(client_beauty().get(f"/suivi/{self.jeton}/avis/{ligne_autre.pk}/").status_code, 404)

    def test_note_obligatoire_entre_1_et_5(self):
        livrer(self.commande)
        for valeur in ("", "0", "6", "abc"):
            reponse = client_beauty().post(self.url, {"note": valeur, "texte": "x"})
            self.assertEqual(reponse.status_code, 200, valeur)
        self.assertEqual(Avis.objects.count(), 0)

    def test_suivi_montre_l_etat_de_l_avis(self):
        livrer(self.commande)
        nav = client_beauty()
        nav.post(self.url, {"note": 4, "texte": ""})
        self.assertContains(nav.get(f"/suivi/{self.jeton}/"), "en attente de relecture")
        avis = Avis.objects.get()
        services.refuser(avis, None, "Contenu hors sujet")
        page = nav.get(f"/suivi/{self.jeton}/")
        self.assertContains(page, "non publié")
        self.assertContains(page, "Contenu hors sujet")

    def test_avis_d_un_client_connecte_lui_est_rattache(self):
        from customers.tests.test_comptes import inscrit

        nav, client = inscrit()
        nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        nav.post(
            "/commande/",
            {
                "zone": "douala-pilote",
                "quartier": "Akwa",
                "repere": "",
                "nom": "Aïcha Ngono",
                "telephone": "6 99 00 00 00",
                "email": "aicha@example.com",
                "operateur": "mtn",
                "cgv": "on",
                "total_attendu": "16000",
            },
        )
        commande = Commande.objects.get(client=client)
        livrer(commande)
        ligne = commande.lignes.get()
        nav.post(f"/suivi/{commandes.jeton_de(commande)}/avis/{ligne.pk}/", {"note": 5})
        self.assertEqual(Avis.objects.get().client, client)


class PublicationTests(BaseAvis):
    def page(self):
        return client_beauty().get(f"/produit/{self.produit.slug}/").content.decode()

    def test_avis_en_attente_refuse_ou_retire_jamais_visible(self):
        livrer(self.commande)
        self.deposer(texte="Texte secret en attente")
        self.assertNotIn("Texte secret en attente", self.page())
        avis = Avis.objects.get()
        services.refuser(avis, None, "Non conforme")
        self.assertNotIn("Texte secret en attente", self.page())
        services.publier(avis, None)
        self.assertIn("Texte secret en attente", self.page())
        services.refuser(avis, None, "Retiré par erreur", retrait=True)
        self.assertNotIn("Texte secret en attente", self.page())

    def test_auteur_affiche_prenom_et_initiale_seulement(self):
        self.avis_publie()
        page = self.page()
        self.assertIn("Client T.", page)
        self.assertNotIn("Client Test", page)
        self.assertNotIn("client@example.com", page)
        self.assertNotIn("699000000", page)
        self.assertIn("Achat vérifié", page)

    def test_contenu_echappe(self):
        self.avis_publie(titre="<b>gras</b>", texte="<script>alert(1)</script>")
        page = self.page()
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)

    def test_moyenne_masquee_sous_trois_avis_publies(self):
        self.avis_publie(note=5)
        page = self.page()
        self.assertNotIn("resume-avis", page)
        self.assertIn("La moyenne s’affiche à partir de 3 avis publiés", page)
        self.assertEqual(services.resume(self.produit), (None, 1))

    def test_moyenne_affichee_a_partir_de_trois_avis_publies(self):
        for note in (5, 4, 3):
            commande, _t = passer_commande(self.marche, telephone="+237699000002", initier=False)
            livrer(commande)
            ligne = commande.lignes.get()
            avis = services.deposer(ligne, note)
            services.publier(avis, None)
        moyenne, nombre = services.resume(self.produit)
        self.assertEqual((moyenne, nombre), (4.0, 3))
        self.assertRegex(
            self.page(),
            r'(?s)class="resume-avis".*?4[.,]0',
        )

    def test_avis_non_publies_exclus_de_la_moyenne(self):
        for note, publie in ((5, True), (5, True), (5, True), (1, False)):
            commande, _t = passer_commande(self.marche, telephone="+237699000003", initier=False)
            livrer(commande)
            avis = services.deposer(commande.lignes.get(), note)
            if publie:
                services.publier(avis, None)
        self.assertEqual(services.resume(self.produit), (5.0, 3))

    def test_etoiles_accessibles(self):
        self.avis_publie(note=4)
        self.assertIn('aria-label="4 sur 5"', self.page())

    def test_reponse_officielle_affichee(self):
        avis = self.avis_publie()
        services.repondre(avis, None, "Merci pour votre confiance.")
        page = self.page()
        self.assertIn("Réponse de NÉVARYS", page)
        self.assertIn("Merci pour votre confiance.", page)

    def test_reponse_impossible_sur_un_avis_non_publie(self):
        livrer(self.commande)
        self.deposer()
        with self.assertRaises(services.AvisRefuse):
            services.repondre(Avis.objects.get(), None, "Bonjour")

    def test_refus_exige_un_motif(self):
        livrer(self.commande)
        self.deposer()
        with self.assertRaises(services.AvisRefuse):
            services.refuser(Avis.objects.get(), None, "   ")


class ModerationWorkshopTests(BaseAvis):
    def connecte(self, role, email="c@nevarys.test"):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav

    def setUp(self):
        super().setUp()
        livrer(self.commande)
        self.deposer(texte="À modérer")
        self.avis = Avis.objects.get()

    def test_file_et_detail_pour_catalogue(self):
        nav = self.connecte(CATALOGUE)
        self.assertContains(nav.get("/avis/"), "À modérer".replace("À modérer", self.produit.nom))
        self.assertContains(nav.get(f"/avis/{self.avis.pk}/"), "À modérer")

    def test_publier_puis_repondre_puis_retirer_avec_audit(self):
        nav = self.connecte(CATALOGUE)
        nav.post(f"/avis/{self.avis.pk}/", {"action": "publier"})
        self.avis.refresh_from_db()
        self.assertEqual(self.avis.statut, StatutAvis.PUBLIE)
        nav.post(f"/avis/{self.avis.pk}/", {"action": "repondre", "reponse": "Merci !"})
        self.avis.refresh_from_db()
        self.assertEqual(self.avis.reponse, "Merci !")
        nav.post(f"/avis/{self.avis.pk}/", {"action": "retirer", "motif": "Erreur"})
        self.avis.refresh_from_db()
        self.assertEqual(self.avis.statut, StatutAvis.RETIRE)
        self.assertEqual(AuditEvent.objects.filter(action=AuditEvent.Action.AVIS_MODERE).count(), 2)
        self.assertEqual(AuditEvent.objects.filter(action=AuditEvent.Action.AVIS_REPONDU).count(), 1)

    def test_refus_sans_motif_ne_change_rien(self):
        nav = self.connecte(CATALOGUE)
        nav.post(f"/avis/{self.avis.pk}/", {"action": "refuser", "motif": ""})
        self.avis.refresh_from_db()
        self.assertEqual(self.avis.statut, StatutAvis.EN_ATTENTE)

    def test_transition_impossible_refusee(self):
        nav = self.connecte(CATALOGUE)
        nav.post(f"/avis/{self.avis.pk}/", {"action": "retirer", "motif": "x"})  # non publié : retrait impossible
        self.avis.refresh_from_db()
        self.assertEqual(self.avis.statut, StatutAvis.EN_ATTENTE)

    def test_logistique_et_anonyme_refuses(self):
        nav = self.connecte(LOGISTIQUE, "l@nevarys.test")
        self.assertEqual(nav.get("/avis/").status_code, 403)
        self.assertEqual(nav.post(f"/avis/{self.avis.pk}/", {"action": "publier"}).status_code, 403)
        self.avis.refresh_from_db()
        self.assertEqual(self.avis.statut, StatutAvis.EN_ATTENTE)
        self.assertEqual(client_workshop().get("/avis/").status_code, 302)

    def test_filtre_par_etat_et_pagination_bornee(self):
        nav = self.connecte(CATALOGUE)
        self.assertNotContains(nav.get("/avis/?statut=publie"), self.produit.nom + "</a>")
        self.assertEqual(nav.get("/avis/?statut=nimporte&page=abc").status_code, 200)

    def test_avis_inconnu_404(self):
        self.assertEqual(self.connecte(CATALOGUE).get("/avis/99999/").status_code, 404)


class ContrainteBaseTests(BaseAvis):
    def test_note_hors_bornes_refusee_par_la_base(self):
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError), transaction.atomic():
            Avis.objects.create(ligne=self.ligne, produit=self.produit, auteur="X", note=9)
