"""E02-K K05 : des envois simultanés d'une même demande ne créent jamais de double commande, de double abonnement,
de double échéance à payer ni de double dossier d'après-vente.

Chaque essai retient toutes les requêtes entre le contrôle et l'écriture : sans verrou, elles passent toutes le
contrôle ; avec verrou, la première avance seule et les autres attendent leur tour.
"""

import json
import re
import threading
from unittest.mock import patch

from django.db import connection
from django.test import TransactionTestCase

from accounts.tests.outils import client_beauty
from boxes import services as bs
from boxes.models import Abonnement, Echeance, StatutAbonnement
from boxes.tests.test_abonnements import BaseBox
from catalog.models import Variante
from customers import services as comptes
from customers.tests.test_comptes import inscrit
from giftcards import services as cartes
from giftcards.models import Denomination
from orders import apres_vente as av
from orders import services as commandes
from orders.models import Commande, DemandeSAV, StatutLogistique, TypeSAV
from payments.tests.outils import catalogue, corps_api, passer_commande, prestataire_repond
from storefront.tests.test_achat import DONNEES

N = 6


def _en_parallele(action, n=N):
    resultats, erreurs = [], []
    depart = threading.Barrier(n)

    def faire():
        try:
            depart.wait(timeout=20)
            resultats.append(action())
        except Exception as exc:  # noqa: BLE001
            erreurs.append(exc)
        finally:
            connection.close()

    fils = [threading.Thread(target=faire) for _ in range(n)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join(timeout=60)
    return resultats, erreurs


def _retenir(module, nom, n=N):
    """Remplace `module.nom` par la même fonction précédée d'un rendez-vous des n requêtes (abandonné après 1 s)."""
    original, rendez_vous = getattr(module, nom), threading.Barrier(n)

    def lent(*args, **kwargs):
        try:
            rendez_vous.wait(timeout=1)
        except threading.BrokenBarrierError:
            pass
        return original(*args, **kwargs)

    return patch.object(module, nom, lent)


class CommandeSimultaneeTests(TransactionTestCase):
    def test_la_meme_cle_sur_le_dernier_article_rend_la_meme_commande(self):
        _marche, _zone, variante = catalogue(stock=1)

        def envoyer():
            r = client_beauty().post(
                "/api/checkouts", corps_api(), content_type="application/json", HTTP_IDEMPOTENCY_KEY="cle-simultanee-01"
            )
            return r.status_code, r.json().get("id"), r.json().get("error")

        with _retenir(commandes, "creer_commande"):
            resultats, erreurs = _en_parallele(envoyer)
        self.assertEqual(erreurs, [])
        self.assertEqual(Commande.objects.count(), 1)
        identifiant = str(Commande.objects.get().pk)
        self.assertEqual({(i, e) for _s, i, e in resultats}, {(identifiant, None)}, resultats)
        self.assertEqual(sorted(s for s, _i, _e in resultats), [200] * (N - 1) + [201])
        self.assertEqual(Variante.objects.get(pk=variante.pk).stock_reserve, 1)


class CommandeWebSimultaneeTests(TransactionTestCase):
    def setUp(self):
        _marche, _zone, self.variante = catalogue(stock=2)
        self.nav = client_beauty()
        self.nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        page = self.nav.get("/commande/").content.decode()
        cle = re.search(r'name="cle_envoi" value="([^"]+)"', page)
        self.donnees = {**DONNEES, "total_attendu": "16000", "cle_envoi": cle.group(1) if cle else ""}

    def envoyer(self):
        nav = client_beauty()
        nav.cookies = self.nav.cookies
        r = nav.post("/commande/", self.donnees)
        return r.status_code, r.get("Location", "")

    def test_un_formulaire_envoye_plusieurs_fois_ne_cree_qu_une_commande(self):
        with _retenir(commandes, "creer_commande"):
            resultats, erreurs = _en_parallele(self.envoyer)
        self.assertEqual(erreurs, [])
        self.assertEqual(Commande.objects.count(), 1, resultats)
        # Le navigateur ne suit que la dernière réponse : chacune doit mener à la commande.
        url_paiement = Commande.objects.get().tentatives.get().url_paiement
        self.assertEqual(set(resultats), {(302, url_paiement)})

    def test_un_renvoi_ulterieur_ramene_a_la_meme_commande(self):
        premier = self.envoyer()
        self.assertEqual(self.envoyer(), premier)
        self.assertEqual(Commande.objects.count(), 1)


class AbonnementSimultaneTests(TransactionTestCase):
    setUp = BaseBox.setUp
    souscrire = BaseBox.souscrire
    payer = BaseBox.payer

    def test_une_seule_souscription_et_une_seule_commande(self):
        def souscrire():
            try:
                self.souscrire()
                return "ok"
            except bs.AbonnementRefuse:
                return "refus"

        with _retenir(commandes, "nettoyer_personnalisation"):
            resultats, erreurs = _en_parallele(souscrire)
        self.assertEqual(erreurs, [])
        self.assertEqual(Abonnement.objects.exclude(statut=StatutAbonnement.RESILIE).count(), 1, resultats)
        self.assertEqual(Commande.objects.count(), 1)
        self.assertEqual(sorted(resultats), ["ok"] + ["refus"] * (N - 1))

    def test_une_echeance_n_a_qu_une_commande_a_payer(self):
        abonnement, echeance = self.souscrire()
        Commande.objects.filter(pk=echeance.commande_id).update(annulee_le="2026-01-01T00:00:00Z")
        Echeance.objects.filter(pk=echeance.pk).update(commande=None)
        avant = Commande.objects.count()

        with _retenir(bs, "verifier_formule"):
            resultats, erreurs = _en_parallele(lambda: bs.renouveler(Abonnement.objects.get(pk=abonnement.pk)).pk)
        self.assertEqual(erreurs, [])
        self.assertEqual(Commande.objects.count() - avant, 1, "plusieurs commandes à payer pour la même échéance")
        self.assertEqual(len(set(resultats)), 1)
        self.assertEqual(Echeance.objects.get(pk=echeance.pk).commande_id, resultats[0])


class ApresVenteSimultaneTests(TransactionTestCase):
    def setUp(self):
        self.marche, _zone, _variante = catalogue(stock=5)
        commande, tentative = passer_commande(self.marche)
        prestataire_repond(tentative, "complete")
        Commande.objects.filter(pk=commande.pk).update(statut_logistique=StatutLogistique.LIVREE)
        commande.refresh_from_db()
        self.commande = commande

    def _deposer(self, fonction):
        def deposer():
            try:
                fonction(Commande.objects.get(pk=self.commande.pk))
                return "ok"
            except av.ApresVenteRefuse:
                return "refus"

        with _retenir(av, "_creer"):
            return _en_parallele(deposer)

    def test_une_seule_demande_de_remboursement_ouverte(self):
        resultats, erreurs = self._deposer(lambda c: av.deposer_remboursement(c, "Produit abîmé à l'arrivée"))
        self.assertEqual(erreurs, [])
        self.assertEqual(DemandeSAV.objects.filter(type=TypeSAV.REMBOURSEMENT).count(), 1, resultats)

    def test_un_article_n_est_retourne_qu_une_fois(self):
        choix = {"SERUM-30": {"quantite": 1, "motif": next(iter(av.CODES_MOTIFS))}}
        resultats, erreurs = self._deposer(lambda c: av.deposer_retour(c, TypeSAV.RETOUR, choix))
        self.assertEqual(erreurs, [])
        self.assertEqual(DemandeSAV.objects.filter(type=TypeSAV.RETOUR).count(), 1, resultats)


class CarteCadeauSimultaneeTests(TransactionTestCase):
    """Double envoi d'un achat de carte cadeau : une seule commande payable."""

    def setUp(self):
        catalogue()
        Denomination.objects.get_or_create(montant=10000, defaults={"actif": True})
        _nav, self.client_obj = inscrit()
        self.jeton = comptes.creer_jeton(self.client_obj)

    def acheter(self, cle=None, **champs):
        corps = {"amount": 10000, "operator": "mtn", "phone": "699000000", "acceptedTerms": True, **champs}
        entetes = {"HTTP_AUTHORIZATION": f"Bearer {self.jeton}"}
        if cle:
            entetes["HTTP_IDEMPOTENCY_KEY"] = cle
        return client_beauty().post(
            "/api/gift-cards/purchase", json.dumps(corps), content_type="application/json", **entetes
        )

    def test_la_meme_cle_rend_la_meme_commande(self):
        def envoyer():
            r = self.acheter("cle-carte-simultanee-01")
            return r.status_code, r.json().get("id")

        with _retenir(cartes, "montants_proposes"):
            resultats, erreurs = _en_parallele(envoyer)
        self.assertEqual(erreurs, [])
        self.assertEqual(Commande.objects.count(), 1, resultats)
        self.assertEqual(sorted(code for code, _id in resultats), [200] * (N - 1) + [201])
        self.assertEqual(len({identifiant for _code, identifiant in resultats}), 1)

    def test_la_meme_cle_avec_un_autre_montant_est_refusee(self):
        self.assertEqual(self.acheter("cle-carte-simultanee-02").status_code, 201)
        r = self.acheter("cle-carte-simultanee-02", recipientName="Autre")
        self.assertEqual((r.status_code, r.json()["error"]), (422, "idempotency_key_reused"))
        self.assertEqual(Commande.objects.count(), 1)

    def test_sans_cle_le_contrat_precedent_est_conserve(self):
        self.assertEqual([self.acheter().status_code, self.acheter().status_code], [201, 201])
        self.assertEqual(Commande.objects.count(), 2)

    def test_le_formulaire_web_envoye_plusieurs_fois_ne_cree_qu_une_commande(self):
        navigateur = client_beauty()
        page = navigateur.get("/cartes-cadeaux/10000/").content.decode()
        champ = re.search(r'name="cle_envoi" value="([^"]+)"', page)
        donnees = {
            "nom": "Aïcha Ngono",
            "email": "aicha@example.com",
            "telephone": "699000000",
            "operateur": "mtn",
            "cgv": "on",
            "cle_envoi": champ.group(1) if champ else "",
        }
        temoins = navigateur.cookies

        def envoyer():
            autre = client_beauty()
            autre.cookies.update(temoins)
            r = autre.post("/cartes-cadeaux/10000/", donnees)
            return r.status_code, r.get("Location")

        with _retenir(cartes, "montants_proposes"):
            resultats, erreurs = _en_parallele(envoyer)
        self.assertEqual(erreurs, [])
        self.assertEqual(Commande.objects.count(), 1, resultats)
        self.assertEqual({code for code, _url in resultats}, {302})
        self.assertEqual(len({url for _code, url in resultats}), 1, resultats)

    def test_le_formulaire_web_renvoye_apres_reponse_mene_a_la_meme_commande(self):
        navigateur = client_beauty()
        page = navigateur.get("/cartes-cadeaux/10000/").content.decode()
        champ = re.search(r'name="cle_envoi" value="([^"]+)"', page)
        donnees = {
            "nom": "Aïcha Ngono",
            "email": "aicha@example.com",
            "telephone": "699000000",
            "operateur": "mtn",
            "cgv": "on",
            "cle_envoi": champ.group(1),
        }
        premiere = navigateur.post("/cartes-cadeaux/10000/", donnees)
        seconde = navigateur.post("/cartes-cadeaux/10000/", donnees)
        self.assertEqual((premiere.status_code, seconde.status_code), (302, 302))
        self.assertEqual(premiere["Location"], seconde["Location"])
        self.assertEqual(Commande.objects.count(), 1)
