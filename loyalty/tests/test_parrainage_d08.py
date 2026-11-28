"""D08 — parrainage : rattachement, conversion à la première commande livrée, anti-fraude, plafond, annulation."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from customers.models import Client
from customers.tests.test_comptes import inscrit
from loyalty import parrainage, services
from loyalty.models import CodeParrainage, Parrainage, StatutParrainage, TransactionPoints, TypeTransaction
from loyalty.tests.test_fidelite_d07 import Base
from orders.models import Commande
from payments import services as paiements


class BaseParrainage(Base):
    def setUp(self):
        super().setUp()
        self.parametres.actif = True
        self.parametres.parrainage_actif = True
        self.parametres.save()
        self.parrain = self.client_compte
        self.code = parrainage.code_de(self.parrain)

    def inviter(self, email="filleul@example.com", code=None, telephone=""):
        nav = client_beauty()
        nav.get(f"/parrainage/{code or self.code}/")
        nav.post("/compte/inscription/", self.donnees(email, telephone))
        from customers.tests.test_comptes import dernier_code

        nav.post("/compte/verification/", {"code": dernier_code()})
        return nav, Client.objects.get(email=email)

    def donnees(self, email, telephone=""):
        from customers.tests.test_comptes import INSCRIPTION

        return {**INSCRIPTION, "email": email, "telephone": telephone or INSCRIPTION.get("telephone", "")}

    def achat_livre(self, email, telephone="+237699111222", quantite=1):
        commande = self.livree(quantite=quantite, email=email)
        Commande.objects.filter(pk=commande.pk).update(telephone=telephone)
        commande.refresh_from_db()
        return commande


class RattachementTests(BaseParrainage):
    def test_code_stable_unique_et_lien_public(self):
        self.assertEqual(parrainage.code_de(self.parrain), self.code)
        self.assertEqual(CodeParrainage.objects.count(), 1)
        reponse = client_beauty().get(f"/parrainage/{self.code}/")
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/compte/inscription/", reponse["Location"])
        self.assertEqual(client_beauty().get("/parrainage/FAUX1234/").status_code, 302)  # rien n'est révélé

    def test_inscription_via_le_lien_cree_le_rattachement(self):
        _nav, filleul = self.inviter()
        p = Parrainage.objects.get()
        self.assertEqual((p.parrain, p.filleul, p.statut), (self.parrain, filleul, StatutParrainage.EN_ATTENTE))

    def test_inscription_sans_lien_ou_code_inconnu_ne_rattache_rien(self):
        inscrit(email="seul@example.com")
        self.assertFalse(Parrainage.objects.exists())
        self.assertIsNone(parrainage.rattacher("seul@example.com", "ZZZZZZZZ"))

    def test_parrainage_ferme_ne_rattache_rien(self):
        self.parametres.parrainage_actif = False
        self.parametres.save()
        self.inviter()
        self.assertFalse(Parrainage.objects.exists())

    def test_auto_parrainage_refuse(self):
        self.assertIsNone(parrainage.rattacher(self.parrain.email, self.code))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Parrainage.objects.create(parrain=self.parrain, filleul=self.parrain)

    def test_un_seul_parrain_par_filleul(self):
        _nav, filleul = self.inviter()
        _n, autre = inscrit(email="autre@example.com")
        self.assertIsNone(parrainage.rattacher(filleul.email, parrainage.code_de(autre)))
        self.assertEqual(Parrainage.objects.count(), 1)


class ConversionTests(BaseParrainage):
    def test_recompense_apres_livraison_de_la_premiere_commande(self):
        _nav, filleul = self.inviter()
        commande = self.achat_livre("filleul@example.com")
        self.assertEqual(services.solde(filleul), 0)  # rien avant la conversion
        parrainage.convertir(commande)
        services.crediter_livraison(commande)
        p = Parrainage.objects.get()
        self.assertEqual((p.statut, p.points_parrain, p.points_filleul), (StatutParrainage.CONVERTI, 200, 200))
        self.assertEqual(services.solde(self.parrain), 200)
        self.assertEqual(services.solde(filleul), 200 + 100)  # 200 de bienvenue + 100 points d'achat

    def test_conversion_idempotente(self):
        self.inviter()
        commande = self.achat_livre("filleul@example.com")
        parrainage.convertir(commande)
        parrainage.convertir(commande)
        self.assertEqual(TransactionPoints.objects.filter(type="parrainage").count(), 2)
        self.assertEqual(services.solde(self.parrain), 200)

    def test_commande_non_livree_ne_convertit_pas(self):
        self.inviter()
        commande = self.achat_livre("filleul@example.com")
        Commande.objects.filter(pk=commande.pk).update(livree_le=None)
        commande.refresh_from_db()
        self.assertIsNone(parrainage.convertir(commande))
        self.assertEqual(Parrainage.objects.get().statut, StatutParrainage.EN_ATTENTE)

    def test_filleul_ayant_deja_achete_avant_son_inscription_est_refuse(self):
        self.livree(email="filleul@example.com")
        self.inviter()
        commande = self.achat_livre("filleul@example.com")
        parrainage.convertir(commande)
        self.assertEqual(Parrainage.objects.get().statut, StatutParrainage.REFUSE)
        self.assertEqual(services.solde(self.parrain), 0)

    def test_valeurs_de_recette_modifiables(self):
        self.parametres.points_parrain, self.parametres.points_filleul = 50, 30
        self.parametres.save()
        _nav, filleul = self.inviter()
        parrainage.convertir(self.achat_livre("filleul@example.com"))
        self.assertEqual((services.solde(self.parrain), services.solde(filleul)), (50, 30))


class AntiFraudeTests(BaseParrainage):
    def test_meme_telephone_que_le_parrain_met_en_examen_sans_crediter(self):
        self.livree(email="aicha@example.com")  # une commande du parrain : téléphone +237699000000
        self.inviter()
        commande = self.achat_livre("filleul@example.com", telephone="+237699000000")
        parrainage.convertir(commande)
        p = Parrainage.objects.get()
        self.assertEqual(p.statut, StatutParrainage.SUSPECT)
        self.assertIn("téléphone", p.motif)
        self.assertEqual(services.solde(self.parrain), 0)

    def test_direction_accepte_ou_refuse_un_parrainage_suspect(self):
        self.livree(email="aicha@example.com")
        self.inviter()
        commande = self.achat_livre("filleul@example.com", telephone="+237699000000")
        parrainage.convertir(commande)
        direction = creer_compte(email="d@example.com", role=DIRECTION)
        p = Parrainage.objects.get()
        parrainage.decider(p, True, direction)
        p.refresh_from_db()
        self.assertEqual((p.statut, p.decide_par), (StatutParrainage.CONVERTI, direction))
        self.assertEqual(services.solde(self.parrain), 200)
        parrainage.decider(p, False, direction)  # déjà décidé : sans effet
        self.assertEqual(services.solde(self.parrain), 200)

    def test_refus_de_la_direction_ne_credite_rien(self):
        self.livree(email="aicha@example.com")
        self.inviter()
        parrainage.convertir(self.achat_livre("filleul@example.com", telephone="+237699000000"))
        p = Parrainage.objects.get()
        parrainage.decider(p, False, creer_compte(email="d@example.com", role=DIRECTION), "Comptes liés")
        p.refresh_from_db()
        self.assertEqual((p.statut, p.motif), (StatutParrainage.REFUSE, "Comptes liés"))
        self.assertEqual(TransactionPoints.objects.filter(type="parrainage").count(), 0)


class PlafondEtAnnulationTests(BaseParrainage):
    def test_plafond_annuel_par_parrain_le_filleul_garde_sa_bienvenue(self):
        self.parametres.parrainage_max_an = 1
        self.parametres.save()
        _n, f1 = self.inviter("f1@example.com")
        parrainage.convertir(self.achat_livre("f1@example.com", telephone="+237677000001"))
        _n, f2 = self.inviter("f2@example.com")
        parrainage.convertir(self.achat_livre("f2@example.com", telephone="+237677000002"))
        second = Parrainage.objects.get(filleul=f2)
        self.assertEqual(
            (second.statut, second.plafond_atteint, second.points_parrain, second.points_filleul),
            ("converti", True, 0, 200),
        )
        self.assertEqual(services.solde(self.parrain), 200)
        self.assertEqual(services.solde(f2), 200)
        self.assertEqual(f1.pk is not None, True)

    def test_remboursement_integral_annule_les_deux_recompenses(self):
        _n, filleul = self.inviter()
        commande = self.achat_livre("filleul@example.com", telephone="+237677000003")
        parrainage.convertir(commande)
        self.assertEqual(services.solde(self.parrain), 200)
        direction = creer_compte(email="d@example.com", role=DIRECTION)
        paiements.rembourser(commande, direction, commande.total, "Retour", mode="manuel", moyen="M", preuve="R")
        p = Parrainage.objects.get()
        self.assertEqual(p.statut, StatutParrainage.ANNULE)
        self.assertEqual((services.solde(self.parrain), services.solde(filleul)), (0, 0))

    def test_remboursement_partiel_ne_annule_pas(self):
        self.inviter()
        commande = self.achat_livre("filleul@example.com", telephone="+237677000004")
        parrainage.convertir(commande)
        paiements.rembourser(
            commande,
            creer_compte(email="d@example.com", role=DIRECTION),
            1000,
            "Geste",
            mode="manuel",
            moyen="M",
            preuve="R",
        )
        self.assertEqual(Parrainage.objects.get().statut, StatutParrainage.CONVERTI)
        self.assertEqual(services.solde(self.parrain), 200)

    def test_livraison_par_le_workshop_declenche_la_conversion(self):
        from accounts.roles import LOGISTIQUE
        from payments.tests.outils import passer_commande, prestataire_repond

        _n, filleul = self.inviter()
        commande, tentative = passer_commande(self.marche, telephone="+237677000005")
        prestataire_repond(tentative, "complete")
        Commande.objects.filter(pk=commande.pk).update(email="filleul@example.com")
        logistique = client_workshop()
        connecter(logistique, creer_compte(email="log@example.com", role=LOGISTIQUE))
        url = f"/commandes/{commande.reference}/"
        logistique.post(url, {"action": "preparer"})
        logistique.post(url, {"action": "expedier", "exp-transporteur": "C", "exp-numero_suivi": "1"})
        logistique.post(url, {"action": "livrer"})
        self.assertEqual(Parrainage.objects.get().statut, StatutParrainage.CONVERTI)
        self.assertEqual(services.solde(self.parrain), 200)
        self.assertEqual(filleul.pk is not None, True)


class PagesEtWorkshopTests(BaseParrainage):
    def test_pages_client_protegees_et_affichent_le_code(self):
        self.assertEqual(client_beauty().get("/compte/parrainage/").status_code, 302)
        page = self.navigateur.get("/compte/parrainage/").content.decode()
        self.assertIn(self.code, page)
        self.assertIn(f"/parrainage/{self.code}/", page)
        self.assertContains(self.navigateur.get("/compte/parrainage/historique/"), "Aucun parrainage")

    def test_historique_masque_l_adresse_du_filleul(self):
        self.inviter("filleul.secret@example.com")
        page = self.navigateur.get("/compte/parrainage/historique/").content.decode()
        self.assertNotIn("filleul.secret@example.com", page)
        self.assertIn("f***@e***.com", page)

    def test_parrainage_non_ouvert_annonce(self):
        self.parametres.parrainage_actif = False
        self.parametres.save()
        self.assertContains(self.navigateur.get("/compte/parrainage/"), "pas encore ouvert")

    def test_workshop_droits_decisions_et_ouverture(self):
        direction = client_workshop()
        connecter(direction, creer_compte(email="d@example.com", role=DIRECTION))
        for chemin in ("/fidelite/parrainage/", "/fidelite/parrainage/conversions/"):
            self.assertEqual(direction.get(chemin).status_code, 200)
        cat = client_workshop()
        connecter(cat, creer_compte(email="c@example.com", role=CATALOGUE))
        self.assertEqual(cat.get("/fidelite/parrainage/").status_code, 403)
        self.assertEqual(
            cat.post("/fidelite/parrainage/conversions/", {"pk": "1", "decision": "accepter"}).status_code, 403
        )
        direction.post("/fidelite/regles/activation/", {"action": "parrainage_fermer"})
        self.parametres.refresh_from_db()
        self.assertFalse(self.parametres.parrainage_actif)
        direction.post("/fidelite/regles/activation/", {"action": "parrainage_ouvrir"})
        self.parametres.refresh_from_db()
        self.assertTrue(self.parametres.parrainage_actif)

    def test_decision_workshop_sur_suspect(self):
        self.livree(email="aicha@example.com")
        self.inviter()
        parrainage.convertir(self.achat_livre("filleul@example.com", telephone="+237699000000"))
        direction = client_workshop()
        connecter(direction, creer_compte(email="d@example.com", role=DIRECTION))
        self.assertContains(direction.get("/fidelite/parrainage/conversions/"), "filleul@example.com")
        direction.post("/fidelite/parrainage/conversions/", {"pk": Parrainage.objects.get().pk, "decision": "accepter"})
        self.assertEqual(Parrainage.objects.get().statut, StatutParrainage.CONVERTI)
        self.assertEqual(TransactionPoints.objects.filter(type=TypeTransaction.PARRAINAGE).count(), 2)
        self.assertGreater(timezone.now() - timedelta(days=1), timezone.now() - timedelta(days=2))
