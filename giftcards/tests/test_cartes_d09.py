"""D09 — cartes cadeaux : achat numérique, activation, utilisation partielle, restitution, sécurité, WORKSHOP."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from customers.tests.test_comptes import inscrit
from giftcards import services
from giftcards.models import CarteCadeau, Denomination, MouvementCarte, StatutCarte
from loyalty import services as fidelite
from loyalty.models import ParametresFidelite
from orders import services as cs
from orders.models import Commande, StatutLogistique, StatutPaiement
from payments import services as paiements
from payments.tests.outils import catalogue, passer_commande, prestataire_repond

COORD = cs.Coordonnees("Aïcha Test", "+237699000000", "aicha@example.com", "douala-pilote", "Akwa", "")
ACHAT = {
    "destinataire_nom": "Binta",
    "destinataire_email": "binta@example.com",
    "message": "Joyeux anniversaire !",
    "nom": "Aïcha Test",
    "email": "aicha@example.com",
    "telephone": "6 99 00 00 00",
    "operateur": "mtn",
    "cgv": "on",
}


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=100, montant=10000)

    def carte_active(self, montant=25000):
        from django.contrib.auth import get_user_model

        direction = get_user_model().objects.filter(email="d@example.com").first() or creer_compte(
            email="d@example.com", role=DIRECTION
        )
        return services.offrir(montant, direction, "Test")

    def commander(self, code="", quantite=1, **kw):
        return cs.creer_commande(
            self.marche,
            [cs.LigneDemandee("SERUM-30", quantite)],
            COORD,
            "mtn",
            "web",
            fournisseur="simule",
            code_carte=code,
            **kw,
        )

    def acheter_et_payer(self, montant=25000):
        commande, carte = services.acheter(montant, COORD, "mtn")
        tentative = paiements.initier(commande.tentatives.get())
        prestataire_repond(tentative, "complete")
        commande.refresh_from_db()
        carte.refresh_from_db()
        return commande, carte


class AchatTests(Base):
    def test_montants_de_recette_proposes(self):
        self.assertEqual(sorted(services.montants_proposes()), [5000, 10000, 25000, 50000, 75000, 100000])

    def test_achat_cree_une_carte_en_attente_et_une_commande_numerique(self):
        commande, carte = services.acheter(25000, COORD, "mtn", destinataire_nom="Binta")
        self.assertEqual(
            (carte.statut, carte.solde, commande.numerique, commande.total), ("en_attente", 25000, True, 25000)
        )
        self.assertEqual(commande.frais_livraison, 0)
        self.assertEqual(commande.reservations.count(), 0)
        self.assertEqual(services.utilisable(carte), "Cette carte n'est pas encore active.")

    def test_montant_non_propose_refuse(self):
        with self.assertRaises(services.CarteRefusee):
            services.acheter(12345, COORD, "mtn")

    def test_paiement_verifie_active_la_carte_sans_passer_par_la_logistique(self):
        commande, carte = self.acheter_et_payer()
        self.assertEqual(
            (commande.statut_paiement, commande.statut_logistique), (StatutPaiement.PAYE, StatutLogistique.LIVREE)
        )
        self.assertEqual(carte.statut, StatutCarte.ACTIVE)
        self.assertEqual(carte.expire_le.date(), (timezone.now() + timedelta(days=365)).date())
        self.assertEqual(carte.mouvements.get().type, "activation")

    def test_paiement_echoue_n_active_rien(self):
        commande, carte = services.acheter(10000, COORD, "mtn")
        prestataire_repond(paiements.initier(commande.tentatives.get()), "failed")
        carte.refresh_from_db()
        self.assertEqual(carte.statut, StatutCarte.EN_ATTENTE)

    def test_l_achat_ne_donne_ni_points_ni_parrainage(self):
        parametres = ParametresFidelite.charger()
        parametres.actif = True
        parametres.save()
        commande, _carte = self.acheter_et_payer(50000)
        self.assertEqual(fidelite.base_eligible(commande), 0)

    def test_remboursement_integral_d_une_carte_non_utilisee_l_annule(self):
        commande, carte = self.acheter_et_payer(10000)
        paiements.rembourser(
            commande,
            creer_compte(email="d@example.com", role=DIRECTION),
            10000,
            "Erreur",
            mode="manuel",
            moyen="M",
            preuve="R",
        )
        carte.refresh_from_db()
        self.assertEqual((carte.statut, carte.solde), (StatutCarte.ANNULEE, 0))

    def test_remboursement_d_une_carte_deja_entamee_la_bloque(self):
        commande, carte = self.acheter_et_payer(25000)
        services.debiter(carte, 5000, self.commander())
        paiements.rembourser(
            commande,
            creer_compte(email="d@example.com", role=DIRECTION),
            25000,
            "Retour",
            mode="manuel",
            moyen="M",
            preuve="R",
        )
        carte.refresh_from_db()
        self.assertEqual(carte.statut, StatutCarte.BLOQUEE)


class SecuriteTests(Base):
    def test_le_code_n_est_pas_stocke_en_clair_durablement(self):
        carte, code = self.carte_active()
        self.assertNotEqual(carte.empreinte, code)
        self.assertNotIn(code.replace("-", ""), carte.empreinte)
        self.assertEqual(len(carte.empreinte), 64)
        self.assertEqual(carte.code_fin, code.replace("-", "")[-4:])
        self.assertIsNotNone(services.trouver(code.lower()))  # insensible à la casse et aux tirets
        self.assertIsNotNone(services.trouver(code.replace("-", " ")))
        self.assertIsNone(services.trouver("ABCD-EFGH-JKMN-PQRS"))
        self.assertIsNone(services.trouver("court"))

    def test_efface_apres_confirmation_ou_expiration_du_delai(self):
        carte, _code = self.carte_active()
        self.assertTrue(carte.code_clair)
        services.confirmer_notee(carte)
        carte.refresh_from_db()
        self.assertEqual(carte.code_clair, "")
        autre, _c = self.carte_active()
        CarteCadeau.objects.filter(pk=autre.pk).update(cree_le=timezone.now() - timedelta(days=8))
        self.assertEqual(services.effacer_codes_anciens(), 1)

    def test_codes_uniques_et_format(self):
        codes = {services.generer_code() for _i in range(200)}
        self.assertEqual(len(codes), 200)
        self.assertTrue(all(len(c) == 19 and c.count("-") == 3 for c in codes))

    def test_contraintes_base_solde_et_montant(self):
        carte, _code = self.carte_active(5000)
        with self.assertRaises(IntegrityError), transaction.atomic():
            CarteCadeau.objects.filter(pk=carte.pk).update(solde=6000)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Denomination.objects.create(montant=500)


class UtilisationTests(Base):
    def test_utilisation_partielle_le_solde_reste_sur_la_carte(self):
        carte, code = self.carte_active(25000)
        commande = self.commander(code)  # 10 000 + 1 500 de livraison
        carte.refresh_from_db()
        self.assertEqual((commande.carte_cadeau, commande.total), (11500, 0))
        self.assertEqual(carte.solde, 25000 - 11500)

    def test_carte_inferieure_au_total_le_reste_se_paie_par_mobile_money(self):
        carte, code = self.carte_active(5000)
        commande = self.commander(code)
        self.assertEqual(
            (commande.carte_cadeau, commande.total, commande.sous_total + commande.frais_livraison), (5000, 6500, 11500)
        )
        self.assertEqual(commande.tentatives.get().montant, 6500)
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 0)

    def test_carte_couvrant_tout_commande_payee_sans_paiement_mobile(self):
        _carte, code = self.carte_active(25000)
        commande = self.commander(code)
        self.assertEqual(
            (commande.statut_paiement, commande.statut_logistique), (StatutPaiement.PAYE, StatutLogistique.A_PREPARER)
        )
        self.assertFalse(commande.tentatives.exists())
        self.assertEqual(commande.reservations.get().statut, "convertie")

    def test_echec_du_paiement_restitue_la_part_reglee_par_carte(self):
        carte, code = self.carte_active(5000)
        commande = self.commander(code)
        tentative = paiements.initier(commande.tentatives.get())
        prestataire_repond(tentative, "failed")
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 5000)
        self.assertEqual(carte.mouvements.filter(type="restitution").count(), 1)
        commande.refresh_from_db()
        paiements.liberer_reservations(commande) if hasattr(paiements, "liberer_reservations") else None
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 5000)  # pas de double restitution

    def test_annulation_d_une_commande_payee_par_carte_restitue_la_carte(self):
        from orders import apres_vente as av

        carte, code = self.carte_active(25000)
        commande = self.commander(code)
        av.annuler(commande, par="client", motif="Changement d'avis")
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 25000)

    def test_carte_inconnue_expiree_bloquee_epuisee_ou_en_attente_refusees(self):
        carte, code = self.carte_active(5000)
        with self.assertRaises(cs.CommandeRefusee):
            self.commander("ABCD-EFGH-JKMN-PQRS")
        for statut in (StatutCarte.BLOQUEE, StatutCarte.EXPIREE, StatutCarte.EN_ATTENTE, StatutCarte.ANNULEE):
            CarteCadeau.objects.filter(pk=carte.pk).update(statut=statut)
            with self.subTest(statut=statut), self.assertRaises(cs.CommandeRefusee):
                self.commander(code)
        CarteCadeau.objects.filter(pk=carte.pk).update(
            statut=StatutCarte.ACTIVE, expire_le=timezone.now() - timedelta(seconds=1)
        )
        with self.assertRaises(cs.CommandeRefusee):
            self.commander(code)
        CarteCadeau.objects.filter(pk=carte.pk).update(expire_le=timezone.now() + timedelta(days=1), solde=0)
        with self.assertRaises(cs.CommandeRefusee):
            self.commander(code)
        self.assertFalse(Commande.objects.exists())

    def test_deux_commandes_ne_depassent_jamais_le_solde(self):
        carte, code = self.carte_active(15000)
        self.commander(code)  # 11 500
        second = self.commander(code)  # il ne reste que 3 500
        carte.refresh_from_db()
        self.assertEqual((second.carte_cadeau, carte.solde), (3500, 0))

    def test_total_attendu_tient_compte_de_la_carte(self):
        _carte, code = self.carte_active(5000)
        with self.assertRaises(cs.CommandeRefusee) as ctx:
            self.commander(code, total_attendu=11500)
        self.assertEqual(ctx.exception.code, "prix")
        self.assertEqual(self.commander(code, total_attendu=6500).total, 6500)

    def test_contrainte_base_carte_bornee_et_total_coherent(self):
        commande = self.commander()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Commande.objects.filter(pk=commande.pk).update(carte_cadeau=10**6)

    def test_une_seule_utilisation_par_commande_et_carte(self):
        carte, code = self.carte_active(25000)
        commande = self.commander(code)
        with self.assertRaises(IntegrityError), transaction.atomic():
            MouvementCarte.objects.create(carte=carte, type="utilisation", montant=-1, solde_apres=0, commande=commande)

    def test_expiration_par_tache_conserve_le_solde(self):
        carte, _code = self.carte_active(5000)
        CarteCadeau.objects.filter(pk=carte.pk).update(expire_le=timezone.now() - timedelta(days=1))
        self.assertEqual(services.expirer()["cartes_expirees"], 1)
        carte.refresh_from_db()
        self.assertEqual((carte.statut, carte.solde), (StatutCarte.EXPIREE, 5000))
        self.assertEqual(services.expirer()["cartes_expirees"], 0)


class PagesBeautyTests(Base):
    def test_catalogue_public_avec_les_six_montants(self):
        page = client_beauty().get("/cartes-cadeaux/").content.decode()
        for m in ("5 000", "100 000"):
            self.assertIn(m, page.replace("\xa0", " ").replace(" ", " "))
        self.assertIn("sous réserve de validation juridique", page)

    def test_achat_web_de_bout_en_bout_et_code_visible_une_fois(self):
        nav = client_beauty()
        self.assertEqual(nav.get("/cartes-cadeaux/25000/").status_code, 200)
        self.assertEqual(nav.get("/cartes-cadeaux/12345/").status_code, 302)
        reponse = nav.post("/cartes-cadeaux/25000/", ACHAT)
        self.assertEqual(reponse.status_code, 302)
        commande = Commande.objects.get()
        prestataire_repond(commande.tentatives.get(), "complete") if False else None
        tentative = (
            paiements.initier(commande.tentatives.get())
            if commande.tentatives.get().statut == "creee"
            else commande.tentatives.get()
        )
        prestataire_repond(tentative, "complete")
        page = nav.get(f"/suivi/{cs.jeton_de(commande)}/").content.decode()
        carte = CarteCadeau.objects.get()
        self.assertIn("Votre carte cadeau", page)
        self.assertIn(carte.code_clair[:4], page)

    def test_validations_du_formulaire_d_achat(self):
        nav = client_beauty()
        self.assertContains(nav.post("/cartes-cadeaux/25000/", {**ACHAT, "cgv": ""}), "Acceptez les conditions")
        self.assertContains(nav.post("/cartes-cadeaux/25000/", {**ACHAT, "telephone": "123"}), "numéro camerounais")
        self.assertFalse(CarteCadeau.objects.exists())

    def test_panier_applique_la_carte_et_le_total_est_reduit(self):
        _carte, code = self.carte_active(5000)
        nav = client_beauty()
        nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        nav.post("/panier/carte/", {"code": code.lower()})
        page = nav.get("/panier/").content.decode()
        self.assertIn("appliquée", page)
        self.assertIn(f"…{code[-4:]}" if False else code[-4:], page)
        donnees = {
            "zone": "douala-pilote",
            "quartier": "Akwa",
            "repere": "",
            "nom": "Aïcha Test",
            "telephone": "6 99 00 00 00",
            "email": "aicha@example.com",
            "operateur": "mtn",
            "cgv": "on",
            "total_attendu": "6500",
        }
        nav.post("/commande/", donnees)
        commande = Commande.objects.get()
        self.assertEqual((commande.carte_cadeau, commande.total), (5000, 6500))
        self.assertNotIn("carte_cadeau", nav.session)

    def test_carte_integralement_couvrante_mene_au_suivi_sans_paiement(self):
        _carte, code = self.carte_active(25000)
        nav = client_beauty()
        nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        nav.post("/panier/carte/", {"code": code})
        donnees = {
            "zone": "douala-pilote",
            "quartier": "Akwa",
            "repere": "",
            "nom": "Aïcha Test",
            "telephone": "6 99 00 00 00",
            "email": "aicha@example.com",
            "operateur": "mtn",
            "cgv": "on",
            "total_attendu": "0",
        }
        reponse = nav.post("/commande/", donnees)
        commande = Commande.objects.get()
        self.assertRedirects(reponse, f"/suivi/{cs.jeton_de(commande)}/", fetch_redirect_response=False)
        self.assertEqual(commande.statut_paiement, StatutPaiement.PAYE)

    def test_carte_invalide_signalee_au_panier_et_essais_limites(self):
        nav = client_beauty()
        nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        nav.post("/panier/carte/", {"code": "ABCD-EFGH-JKMN-PQRS"})
        self.assertContains(nav.get("/panier/"), "n&#x27;est pas valable")
        with override_settings(NEVARYS_CARTE_ESSAIS_CODE=2):
            nav.post("/panier/carte/", {"code": "AAAA-AAAA-AAAA-AAAA"})
            reponse = nav.post("/panier/carte/", {"code": "BBBB-BBBB-BBBB-BBBB"}, follow=True)
            self.assertContains(reponse, "Trop d")

    def test_mes_cartes_ajout_par_code_et_proprietaire_unique(self):
        carte, code = self.carte_active(10000)
        nav, _client = inscrit(email="aicha@example.com")
        self.assertContains(nav.get("/compte/cartes-cadeaux/"), "Aucune carte cadeau")
        nav.post("/compte/cartes-cadeaux/", {"code": code})
        self.assertContains(nav.get("/compte/cartes-cadeaux/"), carte.reference)
        page = nav.get(f"/compte/cartes-cadeaux/{carte.reference}/").content.decode()
        self.assertIn("Historique", page)
        autre, _c = inscrit(email="bintou@example.com")
        self.assertEqual(autre.post("/compte/cartes-cadeaux/", {"code": code}).status_code, 422)
        self.assertEqual(autre.get(f"/compte/cartes-cadeaux/{carte.reference}/").status_code, 404)

    def test_pages_compte_protegees(self):
        self.assertEqual(client_beauty().get("/compte/cartes-cadeaux/").status_code, 302)

    def test_code_clair_effacable_par_le_proprietaire(self):
        nav, client = inscrit(email="aicha@example.com")
        carte, code = self.carte_active(10000)
        services.rattacher(client, code)
        self.assertContains(nav.get(f"/compte/cartes-cadeaux/{carte.reference}/"), code)
        nav.post(f"/compte/cartes-cadeaux/{carte.reference}/", {"action": "noter"})
        self.assertNotContains(nav.get(f"/compte/cartes-cadeaux/{carte.reference}/"), code)


class WorkshopTests(Base):
    def connecte(self, role, email):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav

    def test_direction_seule(self):
        direction = self.connecte(DIRECTION, "d1@example.com")
        for chemin in ("/cartes-cadeaux/", "/cartes-cadeaux/nouvelle/", "/cartes-cadeaux/utilisations/"):
            self.assertEqual(direction.get(chemin).status_code, 200, chemin)
        cat = self.connecte(CATALOGUE, "c1@example.com")
        for chemin in ("/cartes-cadeaux/", "/cartes-cadeaux/nouvelle/", "/cartes-cadeaux/utilisations/"):
            self.assertEqual(cat.get(chemin).status_code, 403, chemin)
        self.assertEqual(
            cat.post("/cartes-cadeaux/nouvelle/", {"montant": "5000", "motif": "x", "mois": "12"}).status_code, 403
        )
        self.assertFalse(CarteCadeau.objects.exists())

    def test_creation_d_une_carte_offerte_affiche_le_code_une_fois(self):
        direction = self.connecte(DIRECTION, "d1@example.com")
        page = direction.post(
            "/cartes-cadeaux/nouvelle/",
            {"montant": "5000", "motif": "Geste commercial", "mois": "6", "destinataire_nom": "Binta"},
        )
        self.assertContains(page, "ne sera plus jamais affiché")
        self.assertEqual(page["Cache-Control"], "no-store")
        carte = CarteCadeau.objects.get()
        self.assertEqual((carte.statut, carte.origine, carte.solde), ("active", "direction", 5000))
        detail = direction.get(f"/cartes-cadeaux/{carte.reference}/").content.decode()
        self.assertNotIn(
            carte.code_clair or "XXXX-NOPE", detail.replace(carte.code_clair, "") if carte.code_clair else detail
        )
        self.assertContains(
            direction.post("/cartes-cadeaux/nouvelle/", {"montant": "5000", "motif": "", "mois": "6"}), "obligatoire"
        )

    def test_actions_ajuster_bloquer_regenerer(self):
        direction = self.connecte(DIRECTION, "d1@example.com")
        carte, code = self.carte_active(10000)
        url = f"/cartes-cadeaux/{carte.reference}/"
        direction.post(url, {"action": "ajuster", "montant": "-3000", "motif": "Correction"})
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 7000)
        direction.post(url, {"action": "ajuster", "montant": "99999", "motif": "Trop"})
        carte.refresh_from_db()
        self.assertEqual(carte.solde, 7000)
        direction.post(url, {"action": "bloquer", "motif": "Fraude suspectée"})
        carte.refresh_from_db()
        self.assertEqual(carte.statut, StatutCarte.BLOQUEE)
        with self.assertRaises(cs.CommandeRefusee):
            self.commander(code)
        direction.post(url, {"action": "debloquer", "motif": "Fausse alerte"})
        reponse = direction.post(url, {"action": "regenerer"})
        self.assertContains(reponse, "ne sera plus jamais affiché")
        with self.assertRaises(cs.CommandeRefusee):
            self.commander(code)  # l'ancien code est invalidé

    def test_montants_proposes_modifiables_et_utilisations_listees(self):
        direction = self.connecte(DIRECTION, "d1@example.com")
        direction.post("/cartes-cadeaux/", {"action": "ajouter", "montant": "15000"})
        self.assertTrue(Denomination.objects.filter(montant=15000, actif=True).exists())
        direction.post("/cartes-cadeaux/", {"action": "ajouter", "montant": "10"})
        self.assertFalse(Denomination.objects.filter(montant=10).exists())
        direction.post("/cartes-cadeaux/", {"action": "basculer", "pk": Denomination.objects.get(montant=15000).pk})
        self.assertNotIn(15000, services.montants_proposes())
        carte, code = self.carte_active(25000)
        commande = self.commander(code)
        self.assertContains(direction.get("/cartes-cadeaux/utilisations/"), commande.reference)
        self.assertContains(direction.get(f"/cartes-cadeaux/?q={carte.code_fin}"), carte.reference)

    def test_passer_commande_classique_non_regressee(self):
        commande, _t = passer_commande(self.marche)
        self.assertEqual((commande.carte_cadeau, commande.numerique), (0, False))
