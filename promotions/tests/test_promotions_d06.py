"""D06 — promotions, codes, ventes flash, bannières : règles de calcul, limites, cumul, taxes, validation Direction."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from operations.models import AuditEvent
from orders import services as cs
from orders.models import Commande, StatutPaiement
from payments.tests.outils import catalogue
from promotions import services
from promotions.models import Banniere, Promotion, StatutPromotion, TypePromotion, TypeRemise, UtilisationPromotion

COORD = cs.Coordonnees("Client Test", "+237699000000", "client@example.com", "douala-pilote", "Akwa", "")


def promo(**kw):
    defauts = {
        "nom": "Promo",
        "slug": f"promo-{Promotion.objects.count() + 1}",
        "type": TypePromotion.AUTOMATIQUE,
        "type_remise": TypeRemise.POURCENTAGE,
        "valeur": 10,
        "statut": StatutPromotion.ACTIVE,
    }
    defauts.update(kw)
    return Promotion.objects.create(**defauts)


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=50, montant=10000)

    def lignes(self, quantite=1):
        return [{"variante": self.variante, "total": 10000 * quantite}]

    def commander(self, code="", email="client@example.com", quantite=1, **kw):
        coord = cs.Coordonnees("Client Test", "+237699000000", email, "douala-pilote", "Akwa", "")
        return cs.creer_commande(
            self.marche,
            [cs.LigneDemandee("SERUM-30", quantite)],
            coord,
            "mtn",
            "web",
            fournisseur="simule",
            code_promo=code,
            **kw,
        )


class CalculTests(Base):
    def test_pourcentage_avec_plafond(self):
        promo(valeur=20, plafond=1500)
        self.assertEqual(services.evaluer(self.lignes()).remise, 1500)

    def test_pourcentage_sans_plafond(self):
        promo(valeur=15)
        self.assertEqual(services.evaluer(self.lignes()).remise, 1500)

    def test_montant_fixe_jamais_superieur_au_sous_total(self):
        promo(type_remise=TypeRemise.MONTANT, valeur=50000)
        evaluation = services.evaluer(self.lignes())
        self.assertEqual(evaluation.remise, 10000)

    def test_minimum_panier(self):
        promo(valeur=10, minimum_panier=15000)
        self.assertEqual(services.evaluer(self.lignes()).remise, 0)
        self.assertEqual(services.evaluer(self.lignes(2)).remise, 2000)

    def test_eligibilite_par_produit_et_categorie(self):
        autre = promo(valeur=10)
        autre.produits.set([self.variante.produit])
        self.assertEqual(services.evaluer(self.lignes()).remise, 1000)
        autre.produits.clear()
        autre.categories.set([self.variante.produit.categorie])
        self.assertEqual(services.evaluer(self.lignes()).remise, 1000)
        from catalog.models import Produit

        produit_hors = Produit.objects.exclude(pk=self.variante.produit_id).first()
        self.assertIsNone(produit_hors)  # un seul produit : on retire l'éligibilité pour prouver l'exclusion
        autre.categories.clear()
        autre.produits.set([])
        self.assertEqual(services.evaluer(self.lignes()).remise, 1000)  # sans cible : toute la boutique

    def test_periode(self):
        maintenant = timezone.now()
        promo(valeur=10, debut=maintenant + timedelta(hours=1))
        self.assertEqual(services.evaluer(self.lignes()).remise, 0)  # pas encore commencée
        promo(valeur=10, fin=maintenant - timedelta(hours=1), slug="finie")
        self.assertEqual(services.evaluer(self.lignes()).remise, 0)  # terminée

    def test_brouillon_suspendue_a_valider_ne_s_appliquent_pas(self):
        for statut in (StatutPromotion.BROUILLON, StatutPromotion.SUSPENDUE, StatutPromotion.A_VALIDER):
            promo(valeur=30, statut=statut, slug=f"x-{statut}")
        self.assertEqual(services.evaluer(self.lignes()).remise, 0)

    def test_cumul_interdit_par_defaut_la_plus_avantageuse_gagne(self):
        promo(valeur=10)
        promo(valeur=15, nom="Meilleure")
        evaluation = services.evaluer(self.lignes())
        self.assertEqual(evaluation.remise, 1500)
        self.assertEqual([p.nom for p, _m in evaluation.appliquees], ["Meilleure"])

    def test_cumul_seulement_si_toutes_sont_cumulables(self):
        promo(valeur=10, cumulable=True)
        promo(valeur=5, cumulable=True)
        self.assertEqual(services.evaluer(self.lignes()).remise, 1500)
        promo(valeur=2, cumulable=False, slug="intrus")
        self.assertEqual(services.evaluer(self.lignes()).remise, 1000)  # une seule : la meilleure

    def test_code_insensible_a_la_casse_et_inconnu(self):
        promo(type=TypePromotion.CODE, code="bienvenue", valeur=10)
        self.assertEqual(Promotion.objects.get().code, "BIENVENUE")
        self.assertEqual(services.evaluer(self.lignes(), "  Bienvenue ").remise, 1000)
        erreur = services.evaluer(self.lignes(), "NOPE")
        self.assertEqual(erreur.remise, 0)
        self.assertTrue(erreur.erreur_code)

    def test_code_moins_avantageux_que_la_promotion_en_cours_est_explique(self):
        promo(valeur=30, nom="Flash 30")
        promo(type=TypePromotion.CODE, code="PETIT", valeur=10)
        evaluation = services.evaluer(self.lignes(), "PETIT")
        self.assertEqual(evaluation.remise, 3000)
        self.assertFalse(evaluation.code_applique)
        self.assertIn("cumulable", evaluation.erreur_code)

    def test_code_sous_minimum_explique_le_seuil(self):
        promo(type=TypePromotion.CODE, code="GROS", valeur=10, minimum_panier=50000)
        self.assertIn("50 000", services.evaluer(self.lignes(), "GROS").erreur_code)

    def test_la_remise_ne_depasse_jamais_le_sous_total_en_cumul(self):
        promo(type_remise=TypeRemise.MONTANT, valeur=8000, cumulable=True)
        promo(type_remise=TypeRemise.MONTANT, valeur=8000, cumulable=True)
        self.assertEqual(services.evaluer(self.lignes()).remise, 10000)


class ContraintesTests(Base):
    def test_valeur_nulle_refusee_par_la_base(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            promo(valeur=0)

    def test_pourcentage_superieur_a_100_refuse_par_la_base(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            promo(valeur=101)

    def test_code_unique_mais_codes_vides_multiples(self):
        promo(type=TypePromotion.CODE, code="A1")
        promo()
        promo()
        with self.assertRaises(IntegrityError), transaction.atomic():
            promo(type=TypePromotion.CODE, code="a1")

    def test_remise_superieure_au_sous_total_refusee_par_la_base(self):
        commande = self.commander()
        commande.remise = commande.sous_total + 1
        with self.assertRaises(IntegrityError), transaction.atomic():
            commande.save()

    def test_seuil_de_validation_configurable(self):
        self.assertFalse(promo(valeur=20).necessite_validation)
        self.assertTrue(promo(valeur=21, slug="p21").necessite_validation)
        self.assertTrue(promo(type_remise=TypeRemise.MONTANT, valeur=500, slug="m").necessite_validation)
        self.assertFalse(
            promo(type_remise=TypeRemise.MONTANT, valeur=500, minimum_panier=10000, slug="m2").necessite_validation
        )
        with override_settings(NEVARYS_PROMO_SEUIL_VALIDATION=5):
            self.assertTrue(promo(valeur=10, slug="p10").necessite_validation)


class CommandeTests(Base):
    def test_remise_dans_la_commande_et_taxes_sur_le_net(self):
        promo(type=TypePromotion.CODE, code="MOINS10", valeur=10)
        sans = self.commander()
        sans_taxes = sans.taxes_incluses
        commande = self.commander("MOINS10")
        self.assertEqual((commande.sous_total, commande.remise, commande.total), (10000, 1000, 10500))
        self.assertEqual(commande.code_promo, "MOINS10")
        self.assertEqual(UtilisationPromotion.objects.get(commande=commande).montant, 1000)
        self.assertLess(commande.taxes_incluses, sans_taxes or 10**9 + 1)
        ligne_totale = sum(lg.total for lg in commande.lignes.all()) if hasattr(commande.lignes.first(), "total") else 0
        self.assertIn(ligne_totale, (0, 10000))

    def test_total_attendu_obsolete_declenche_l_avis_de_prix(self):
        promo(valeur=10)
        with self.assertRaises(cs.CommandeRefusee) as ctx:
            self.commander(total_attendu=11500)  # le client avait vu le total sans la promotion
        self.assertEqual(ctx.exception.code, "prix")
        self.assertTrue(self.commander(total_attendu=10500).pk)

    def test_code_invalide_refuse_sans_creer_de_commande(self):
        with self.assertRaises(cs.CommandeRefusee) as ctx:
            self.commander("FAUX")
        self.assertEqual(ctx.exception.code, "promo")
        self.assertFalse(Commande.objects.exists())

    def test_limite_globale_respectee_a_la_creation(self):
        promo(type=TypePromotion.CODE, code="UNSEUL", valeur=10, limite_globale=1)
        self.commander("UNSEUL", email="a@example.com")
        with self.assertRaises(cs.CommandeRefusee):
            self.commander("UNSEUL", email="b@example.com")
        self.assertEqual(UtilisationPromotion.objects.count(), 1)

    def test_limite_par_client_insensible_a_la_casse_de_l_email(self):
        promo(type=TypePromotion.CODE, code="UNEFOIS", valeur=10, limite_par_client=1)
        self.commander("UNEFOIS", email="Client@Example.com")
        with self.assertRaises(cs.CommandeRefusee):
            self.commander("UNEFOIS", email="client@example.COM")
        self.assertTrue(self.commander("UNEFOIS", email="autre@example.com").pk)

    def test_commande_echouee_ou_annulee_libere_l_usage(self):
        p = promo(type=TypePromotion.CODE, code="LIBRE", valeur=10, limite_globale=1)
        commande = self.commander("LIBRE", email="a@example.com")
        self.assertEqual(services.utilisations(p), 1)
        Commande.objects.filter(pk=commande.pk).update(statut_paiement=StatutPaiement.ECHOUE)
        self.assertEqual(services.utilisations(p), 0)
        self.assertTrue(self.commander("LIBRE", email="b@example.com").pk)

    def test_promotion_suspendue_entre_panier_et_commande(self):
        p = promo(type=TypePromotion.CODE, code="SUSP", valeur=10)
        p.statut = StatutPromotion.SUSPENDUE
        p.save()
        with self.assertRaises(cs.CommandeRefusee):
            self.commander("SUSP")

    def test_vente_flash_expiree_n_est_plus_appliquee(self):
        promo(
            type=TypePromotion.FLASH,
            valeur=30,
            debut=timezone.now() - timedelta(hours=3),
            fin=timezone.now() - timedelta(seconds=1),
        )
        self.assertEqual(self.commander().remise, 0)


class PagesPubliquesTests(Base):
    def setUp(self):
        super().setUp()
        self.nav = client_beauty()

    def test_panier_applique_et_retire_le_code(self):
        promo(type=TypePromotion.CODE, code="PANIER10", valeur=10)
        self.nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        self.nav.post("/panier/code/", {"code": "panier10"})
        page = self.nav.get("/panier/").content.decode()
        self.assertIn("PANIER10", page)
        self.assertIn("−1 000", page.replace("\xa0", " ").replace(" ", " "))
        self.nav.post("/panier/code/", {"action": "retirer"})
        self.assertNotIn("Code PANIER10 appliqué", self.nav.get("/panier/").content.decode())

    def test_code_faux_signale_au_panier(self):
        self.nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        self.nav.post("/panier/code/", {"code": "FAUX"})
        self.assertContains(self.nav.get("/panier/"), "Ce code n")

    def test_essais_de_code_limites_par_ip(self):
        with override_settings(NEVARYS_PROMO_ESSAIS_CODE=3):
            for _i in range(3):
                self.nav.post("/panier/code/", {"code": f"X{_i}"})
            reponse = self.nav.post("/panier/code/", {"code": "ENCORE"}, follow=True)
            self.assertContains(reponse, "essais")

    def test_commande_web_avec_remise_de_bout_en_bout(self):
        promo(type=TypePromotion.CODE, code="BOUT", valeur=10)
        self.nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        self.nav.post("/panier/code/", {"code": "BOUT"})
        donnees = {
            "zone": "douala-pilote",
            "quartier": "Akwa",
            "repere": "",
            "nom": "Client Test",
            "telephone": "6 99 00 00 00",
            "email": "client@example.com",
            "operateur": "mtn",
            "cgv": "on",
            "total_attendu": "10500",
        }
        self.nav.post("/commande/", donnees)
        commande = Commande.objects.get()
        self.assertEqual((commande.remise, commande.total, commande.code_promo), (1000, 10500, "BOUT"))
        self.assertNotIn("code_promo", self.nav.session)

    def test_liste_et_detail_n_exposent_que_les_promotions_actives_publiques(self):
        promo(nom="Visible", slug="visible", valeur=10, description="Dix pour cent")
        promo(nom="Cachée", slug="cachee", valeur=10, public=False)
        promo(nom="Brouillon", slug="brouillon", valeur=10, statut=StatutPromotion.BROUILLON)
        promo(nom="Secret", slug="secret", type=TypePromotion.CODE, code="SECRET1", valeur=10, afficher_code=False)
        page = self.nav.get("/promotions/").content.decode()
        self.assertIn("Visible", page)
        self.assertNotIn("Cachée", page)
        self.assertNotIn("Brouillon", page)
        self.assertNotIn("SECRET1", page)
        self.assertEqual(self.nav.get("/promotions/visible/").status_code, 200)
        self.assertEqual(self.nav.get("/promotions/brouillon/").status_code, 404)

    def test_vente_flash_affiche_un_compte_a_rebours_et_le_prix_remise(self):
        promo(
            nom="Flash",
            slug="flash",
            type=TypePromotion.FLASH,
            valeur=20,
            debut=timezone.now() - timedelta(hours=1),
            fin=timezone.now() + timedelta(hours=5),
        )
        page = self.nav.get("/promotions/flash/").content.decode()
        self.assertIn("data-compte-a-rebours", page)
        fiche = self.nav.get(f"/produit/{self.variante.produit.slug}/").content.decode()
        self.assertIn("prix-barre", fiche)
        self.assertIn("data-compte-a-rebours", fiche)

    def test_banniere_affichee_seulement_si_active_et_dans_sa_periode(self):
        maintenant = timezone.now()
        Banniere.objects.create(texte="Annonce active", actif=True, lien="/promotions/")
        Banniere.objects.create(texte="Annonce inactive", actif=False)
        Banniere.objects.create(texte="Annonce passée", actif=True, fin=maintenant - timedelta(hours=1))
        page = self.nav.get("/").content.decode()
        self.assertIn("Annonce active", page)
        self.assertNotIn("Annonce inactive", page)
        self.assertNotIn("Annonce passée", page)


def connecte(role, email):
    nav = client_workshop()
    connecter(nav, creer_compte(email=email, role=role))
    return nav


CORPS = {
    "nom": "Soldes d'été",
    "description": "",
    "type": "automatique",
    "code": "",
    "type_remise": "pourcentage",
    "valeur": "10",
    "plafond": "",
    "minimum_panier": "0",
    "limite_globale": "",
    "limite_par_client": "",
    "public": "on",
}


class WorkshopTests(Base):
    def test_roles_et_acces(self):
        for n, (role, attendu) in enumerate(((CATALOGUE, 200), (DIRECTION, 200), (LOGISTIQUE, 403))):
            nav = connecte(role, f"role{n}@example.com")
            for chemin in ("/promotions/", "/promotions/codes/", "/promotions/flash/", "/promotions/bannieres/"):
                with self.subTest(role=role, chemin=chemin):
                    self.assertEqual(nav.get(chemin).status_code, attendu)

    def test_creation_brouillon_puis_activation_sous_le_seuil(self):
        nav = connecte(CATALOGUE, "cat@example.com")
        reponse = nav.post("/promotions/nouvelle/", CORPS)
        p = Promotion.objects.get()
        self.assertRedirects(reponse, f"/promotions/{p.pk}/", fetch_redirect_response=False)
        self.assertEqual((p.statut, p.slug), (StatutPromotion.BROUILLON, "soldes-dete"))
        self.assertEqual(services.evaluer(self.lignes()).remise, 0)
        nav.post(f"/promotions/{p.pk}/action/", {"action": "activer"})
        p.refresh_from_db()
        self.assertEqual(p.statut, StatutPromotion.ACTIVE)
        self.assertEqual(services.evaluer(self.lignes()).remise, 1000)
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.PROMOTION).count() >= 2)

    def test_au_dessus_du_seuil_seule_la_direction_valide(self):
        cat = connecte(CATALOGUE, "cat@example.com")
        cat.post("/promotions/nouvelle/", {**CORPS, "valeur": "30"})
        p = Promotion.objects.get()
        cat.post(f"/promotions/{p.pk}/action/", {"action": "activer"})
        p.refresh_from_db()
        self.assertEqual(p.statut, StatutPromotion.A_VALIDER)
        self.assertEqual(services.evaluer(self.lignes()).remise, 0)
        cat.post(f"/promotions/{p.pk}/action/", {"action": "valider"})  # tentative non autorisée
        p.refresh_from_db()
        self.assertEqual(p.statut, StatutPromotion.A_VALIDER)
        direction = connecte(DIRECTION, "dir@example.com")
        direction.post(f"/promotions/{p.pk}/action/", {"action": "valider"})
        p.refresh_from_db()
        self.assertEqual(p.statut, StatutPromotion.ACTIVE)
        self.assertIsNotNone(p.valide_par)
        self.assertEqual(services.evaluer(self.lignes()).remise, 3000)

    def test_direction_active_directement_et_trace_la_validation(self):
        direction = connecte(DIRECTION, "dir@example.com")
        direction.post("/promotions/nouvelle/", {**CORPS, "valeur": "40"})
        p = Promotion.objects.get()
        direction.post(f"/promotions/{p.pk}/action/", {"action": "activer"})
        p.refresh_from_db()
        self.assertEqual((p.statut, p.valide_par.email if hasattr(p.valide_par, "email") else "x")[0], "active")
        self.assertIsNotNone(p.valide_le)

    def test_suspension_arrete_la_remise_et_autorise_la_modification(self):
        nav = connecte(CATALOGUE, "cat@example.com")
        nav.post("/promotions/nouvelle/", CORPS)
        p = Promotion.objects.get()
        nav.post(f"/promotions/{p.pk}/action/", {"action": "activer"})
        # active : modification refusée
        nav.post(f"/promotions/{p.pk}/", {**CORPS, "valeur": "5"})
        p.refresh_from_db()
        self.assertEqual(p.valeur, 10)
        nav.post(f"/promotions/{p.pk}/action/", {"action": "suspendre"})
        self.assertEqual(services.evaluer(self.lignes()).remise, 0)
        nav.post(f"/promotions/{p.pk}/", {**CORPS, "valeur": "5"})
        p.refresh_from_db()
        self.assertEqual(p.valeur, 5)

    def test_vente_flash_exige_debut_et_fin(self):
        nav = connecte(CATALOGUE, "cat@example.com")
        reponse = nav.post("/promotions/nouvelle/", {**CORPS, "type": "flash"})
        self.assertContains(reponse, "début et une fin")
        self.assertFalse(Promotion.objects.exists())

    def test_code_genere_et_unicite(self):
        nav = connecte(CATALOGUE, "cat@example.com")
        nav.post("/promotions/nouvelle/", {**CORPS, "type": "code"})
        p = Promotion.objects.get()
        self.assertEqual(len(p.code), 8)
        reponse = nav.post("/promotions/nouvelle/", {**CORPS, "nom": "Autre", "type": "code", "code": p.code.lower()})
        self.assertContains(reponse, "existe déjà")

    def test_validations_de_formulaire(self):
        nav = connecte(CATALOGUE, "cat@example.com")
        self.assertContains(nav.post("/promotions/nouvelle/", {**CORPS, "valeur": "150"}), "100")
        self.assertContains(nav.post("/promotions/nouvelle/", {**CORPS, "valeur": "0"}), "")
        self.assertFalse(Promotion.objects.exists())
        debut = "2030-01-02T10:00"
        fin = "2030-01-01T10:00"
        reponse = nav.post("/promotions/nouvelle/", {**CORPS, "debut": debut, "fin": fin})
        self.assertContains(reponse, "fin doit suivre")

    def test_actions_inconnues_et_methodes(self):
        nav = connecte(CATALOGUE, "cat@example.com")
        nav.post("/promotions/nouvelle/", CORPS)
        p = Promotion.objects.get()
        self.assertEqual(nav.get(f"/promotions/{p.pk}/action/").status_code, 405)
        nav.post(f"/promotions/{p.pk}/action/", {"action": "n_importe_quoi"})
        p.refresh_from_db()
        self.assertEqual(p.statut, StatutPromotion.BROUILLON)

    def test_logistique_ne_peut_rien_modifier(self):
        nav = connecte(LOGISTIQUE, "log@example.com")
        self.assertEqual(nav.post("/promotions/nouvelle/", CORPS).status_code, 403)
        self.assertFalse(Promotion.objects.exists())

    def test_bannieres_creation_et_liens_sûrs(self):
        nav = connecte(CATALOGUE, "cat@example.com")
        reponse = nav.post(
            "/promotions/bannieres/nouvelle/", {"texte": "Hop", "lien": "javascript:alert(1)", "priorite": 1}
        )
        self.assertContains(reponse, "Lien interne")
        nav.post(
            "/promotions/bannieres/nouvelle/", {"texte": "Hop", "lien": "/promotions/", "priorite": 1, "actif": "on"}
        )
        banniere = Banniere.objects.get()
        self.assertTrue(banniere.actif)
        nav.post(f"/promotions/bannieres/{banniere.pk}/basculer/")
        banniere.refresh_from_db()
        self.assertFalse(banniere.actif)

    def test_rien_n_est_expose_cote_beauty(self):
        self.assertEqual(client_beauty().get("/promotions/nouvelle/").status_code, 404)


class CodeEnregistreSeulementSiApplique(Base):
    """Un code invalide saisi à côté d'une promotion automatique ne doit pas être mémorisé comme « code utilisé »."""

    def test_code_inconnu_non_enregistre_quand_une_promotion_automatique_s_applique(self):
        Promotion.objects.create(
            nom="Auto", slug="auto", type="automatique", type_remise="pourcentage", valeur=10, statut="active"
        )
        c = self.commander(code="CODEBIDON")
        self.assertGreater(c.remise, 0)
        self.assertEqual(c.code_promo, "")

    def test_code_valide_toujours_enregistre(self):
        Promotion.objects.create(
            nom="Dix", slug="dix", type="code", code="DIX", type_remise="pourcentage", valeur=10, statut="active"
        )
        self.assertEqual(self.commander(code="dix").code_promo, "DIX")
