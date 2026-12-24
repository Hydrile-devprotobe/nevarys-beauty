"""D05 socle — coffrets et Box : stock calculé d'après les composants, réservation transactionnelle, restitutions."""

import threading

from django.db import connection, connections
from django.test import TestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext

from accounts.roles import DIRECTION
from accounts.tests.outils import client_workshop, connecter, creer_compte
from catalog import publication
from catalog.models import Categorie, ComposantVariante, Famille, Nature, Produit, Variante
from catalog.tests.fabriques import marche_cm, produit_complet, zone
from inventory.models import MouvementStock, TypeMouvement
from orders import apres_vente as av
from orders import services as cs
from orders.models import Commande, StatutReservation
from payments import services as paiements
from payments.tests.outils import prestataire_repond

COORD = cs.Coordonnees("Client Test", "+237699000000", "client@example.com", "douala-pilote", "Akwa", "")


def categorie_composee():
    return Categorie.objects.get_or_create(slug="coffrets", defaults={"nom": "Coffrets", "famille": Famille.COMPOSE})[0]


def creer_compose(slug, sku, composants, montant=30000, nature=Nature.COFFRET, nb_choix=0, marche=None):
    """composants : [(variante, quantité, optionnel)]. Le coffret n'a aucun stock propre."""
    marche = marche or marche_cm()
    produit = produit_complet(slug=slug, sku=sku, montant=montant, stock=0, marche=marche)
    Produit.objects.filter(pk=produit.pk).update(nature=nature, nb_choix=nb_choix, categorie=categorie_composee())
    parent = produit.variantes.get()
    for composant, quantite, optionnel in composants:
        ComposantVariante.objects.create(parent=parent, composant=composant, quantite=quantite, optionnel=optionnel)
    publication.publier(Produit.objects.get(pk=produit.pk), None)
    return Variante.objects.get(pk=parent.pk)


class BaseComposition(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        z = zone(self.marche, slug="douala-pilote")
        z.quartiers = ["Akwa"]
        z.save()
        self.a = produit_complet(slug="soin-a", sku="A-1", stock=10, montant=5000).variantes.get()
        self.b = produit_complet(slug="soin-b", sku="B-1", stock=6, montant=4000).variantes.get()
        self.c = produit_complet(slug="soin-c", sku="C-1", stock=4, montant=3000).variantes.get()
        for slug in ("soin-a", "soin-b", "soin-c"):
            Produit.objects.filter(slug=slug).update(statut="publie")

    def commander(self, *lignes, coord=COORD):
        return cs.creer_commande(self.marche, list(lignes), coord, "mtn", "web", fournisseur="simule")

    def stock(self, v):
        v = Variante.objects.get(pk=v.pk)
        return v.stock_physique, v.stock_reserve


class DisponibiliteTests(BaseComposition):
    def test_page_stock_lit_les_compositions_en_une_fois(self):
        """Même stock affiché, sans requête par référence ; hors de cette page, la composition est relue en base."""
        coffret = creer_compose("coffret-lot", "COF-LOT", [(self.a, 2, False), (self.c, 1, False)])
        client = client_workshop()
        connecter(client, creer_compte("direction@test.cm", DIRECTION))

        def lire():
            with CaptureQueriesContext(connection) as requetes:
                page = client.get("/stock/")
            return {x["v"].sku: x["v"].disponible for x in page.context["lignes"]}, len(requetes)

        lire()  # contenu mis en cache à la première visite
        avant, requetes = lire()
        self.assertEqual(avant, {v.sku: v.disponible for v in Variante.objects.all()})
        self.assertEqual(avant["COF-LOT"], 4)
        for n in range(4):
            produit_complet(slug=f"soin-lot-{n}", sku=f"LOT-{n}", stock=3)
        self.assertEqual(lire()[1], requetes)
        Variante.objects.filter(pk=self.c.pk).update(stock_physique=1)
        self.assertEqual(coffret.disponible, 1)

    def test_stock_calcule_sur_le_composant_limitant(self):
        coffret = creer_compose("coffret-1", "CF-1", [(self.a, 2, False), (self.b, 3, False)])
        # A : 10 // 2 = 5 ; B : 6 // 3 = 2  → 2
        self.assertEqual(coffret.disponible, 2)
        self.assertEqual((coffret.stock_physique, coffret.stock_reserve), (0, 0))  # aucun stock propre

    def test_la_disponibilite_suit_les_reservations_des_composants(self):
        coffret = creer_compose("coffret-1", "CF-1", [(self.a, 1, False), (self.c, 2, False)])
        self.assertEqual(coffret.disponible, 2)  # C : 4 // 2
        self.commander(cs.LigneDemandee("C-1", 2))  # réserve 2 unités de C
        self.assertEqual(Variante.objects.get(pk=coffret.pk).disponible, 1)

    def test_composant_epuise_rend_le_coffret_indisponible(self):
        coffret = creer_compose("coffret-1", "CF-1", [(self.a, 1, False), (self.c, 1, False)])
        Variante.objects.filter(pk=self.c.pk).update(stock_physique=0)
        self.assertEqual(Variante.objects.get(pk=coffret.pk).disponible, 0)

    def test_box_configurable_exige_assez_d_articles_au_choix(self):
        box = creer_compose(
            "box-1", "BX-1", [(self.a, 1, False), (self.b, 1, True), (self.c, 1, True)], nature=Nature.BOX, nb_choix=2
        )
        self.assertEqual(Variante.objects.get(pk=box.pk).disponible, min(10, (6 + 4) // 2))
        Variante.objects.filter(pk=self.c.pk).update(stock_physique=0)
        self.assertEqual(Variante.objects.get(pk=box.pk).disponible, 0)  # un seul article au choix disponible : 1 < 2

    def test_contraintes_de_composition(self):
        from django.db import IntegrityError, transaction

        coffret = creer_compose("coffret-1", "CF-1", [(self.a, 1, False)])
        with self.assertRaises(IntegrityError), transaction.atomic():
            ComposantVariante.objects.create(parent=coffret, composant=self.a, quantite=1)  # doublon
        with self.assertRaises(IntegrityError), transaction.atomic():
            ComposantVariante.objects.create(parent=coffret, composant=coffret, quantite=1)  # auto-référence
        with self.assertRaises(IntegrityError), transaction.atomic():
            ComposantVariante.objects.create(parent=coffret, composant=self.b, quantite=0)


class ReservationTests(BaseComposition):
    def test_commande_reserve_les_composants_et_non_le_coffret(self):
        coffret = creer_compose("coffret-1", "CF-1", [(self.a, 2, False), (self.b, 1, False)])
        commande = self.commander(cs.LigneDemandee("CF-1", 2))
        self.assertEqual(self.stock(self.a), (10, 4))
        self.assertEqual(self.stock(self.b), (6, 2))
        self.assertEqual(self.stock(coffret), (0, 0))
        reservations = {r.variante.sku: r.quantite for r in commande.reservations.all()}
        self.assertEqual(reservations, {"A-1": 4, "B-1": 2})
        self.assertEqual(commande.lignes.get().sku, "CF-1")

    def test_quantites_agregees_quand_un_composant_est_aussi_vendu_seul(self):
        creer_compose("coffret-1", "CF-1", [(self.a, 2, False)])
        commande = self.commander(cs.LigneDemandee("CF-1", 1), cs.LigneDemandee("A-1", 3))
        self.assertEqual({r.variante.sku: r.quantite for r in commande.reservations.all()}, {"A-1": 5})
        self.assertEqual(self.stock(self.a), (10, 5))

    def test_refus_sans_reservation_partielle(self):
        creer_compose("coffret-1", "CF-1", [(self.a, 1, False), (self.c, 5, False)])  # C : 4 < 5
        with self.assertRaises(cs.CommandeRefusee) as refus:
            self.commander(cs.LigneDemandee("CF-1", 1))
        self.assertEqual(refus.exception.code, "stock")
        self.assertEqual(Commande.objects.count(), 0)
        self.assertEqual((self.stock(self.a), self.stock(self.c)), ((10, 0), (4, 0)))

    def test_stock_agrege_insuffisant_sur_plusieurs_lignes(self):
        creer_compose("coffret-1", "CF-1", [(self.c, 2, False)])
        with self.assertRaises(cs.CommandeRefusee):
            self.commander(cs.LigneDemandee("CF-1", 1), cs.LigneDemandee("C-1", 3))  # 2 + 3 > 4
        self.assertEqual(self.stock(self.c), (4, 0))

    def test_paiement_consomme_les_composants(self):
        coffret = creer_compose("coffret-1", "CF-1", [(self.a, 2, False), (self.b, 1, False)])
        commande = self.commander(cs.LigneDemandee("CF-1", 1))
        tentative = commande.tentatives.get()
        paiements.initier(tentative)
        prestataire_repond(tentative, "complete")
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, "paye")
        self.assertEqual((self.stock(self.a), self.stock(self.b)), ((8, 0), (5, 0)))
        self.assertEqual(self.stock(coffret), (0, 0))
        self.assertEqual(MouvementStock.objects.filter(type=TypeMouvement.VENTE).count(), 2)

    def test_annulation_impayee_libere_les_composants(self):
        creer_compose("coffret-1", "CF-1", [(self.a, 2, False)])
        commande = self.commander(cs.LigneDemandee("CF-1", 1))
        av.annuler(commande, par="client")
        self.assertEqual(self.stock(self.a), (10, 0))

    def test_annulation_payee_remet_les_composants_en_stock(self):
        creer_compose("coffret-1", "CF-1", [(self.a, 2, False), (self.b, 1, False)])
        commande = self.commander(cs.LigneDemandee("CF-1", 1))
        t = commande.tentatives.get()
        paiements.initier(t)
        prestataire_repond(t, "complete")
        commande.refresh_from_db()
        av.annuler(commande, par="client")
        self.assertEqual((self.stock(self.a), self.stock(self.b)), ((10, 0), (6, 0)))

    def test_reaffectation_apres_succes_tardif_utilise_les_reservations(self):
        creer_compose("coffret-1", "CF-1", [(self.a, 2, False)])
        commande = self.commander(cs.LigneDemandee("CF-1", 1))
        t = commande.tentatives.get()
        paiements.initier(t)
        # expiration simulée : réservation libérée puis succès tardif
        cs.liberer_reservations(commande)
        Commande.objects.filter(pk=commande.pk).update(statut_paiement="a_verifier", statut_logistique="bloquee")
        commande.refresh_from_db()
        cs.reaffecter_stock(commande, creer_compte(email="d@nevarys.test", role=DIRECTION))
        commande.refresh_from_db()
        self.assertEqual((commande.statut_paiement, commande.statut_logistique), ("paye", "a_preparer"))
        self.assertEqual(self.stock(self.a), (8, 0))
        self.assertTrue(all(r.statut == StatutReservation.CONVERTIE for r in commande.reservations.all()))

    def test_retour_inspecte_remet_chaque_composant(self):
        creer_compose("coffret-1", "CF-1", [(self.a, 2, False), (self.b, 1, False)])
        commande = self.commander(cs.LigneDemandee("CF-1", 1))
        ligne = commande.lignes.get()
        from workshop.commandes import av_besoins

        self.assertEqual(
            {Variante.objects.get(pk=k).sku: v for k, v in av_besoins(ligne, 1).items()}, {"A-1": 2, "B-1": 1}
        )


class SelectionBoxTests(BaseComposition):
    def box(self):
        return creer_compose(
            "box-1", "BX-1", [(self.a, 1, False), (self.b, 1, True), (self.c, 1, True)], nature=Nature.BOX, nb_choix=1
        )

    def test_selection_exacte_obligatoire(self):
        self.box()
        for selection in ((), ("B-1", "C-1"), ("ZZZ",), ("A-1",)):
            with self.assertRaises(cs.CommandeRefusee, msg=selection):
                self.commander(cs.LigneDemandee("BX-1", 1, selection=selection))
        self.assertEqual(Commande.objects.count(), 0)

    def test_selection_valide_reserve_fixe_plus_choix(self):
        self.box()
        commande = self.commander(cs.LigneDemandee("BX-1", 1, selection=("C-1",)))
        self.assertEqual({r.variante.sku: r.quantite for r in commande.reservations.all()}, {"A-1": 1, "C-1": 1})
        self.assertEqual(commande.lignes.get().selection, ["C-1"])

    def test_box_personnalisee_a_l_unite(self):
        self.box()
        with self.assertRaises(cs.CommandeRefusee):
            self.commander(cs.LigneDemandee("BX-1", 2, selection=("C-1",)))

    def test_selection_refusee_sur_un_article_sans_composition(self):
        with self.assertRaises(cs.CommandeRefusee):
            self.commander(cs.LigneDemandee("A-1", 1, selection=("B-1",)))

    def test_personnalisation_cadeau_nettoyee_et_bornee(self):
        creer_compose("coffret-1", "CF-1", [(self.a, 1, False)])
        commande = self.commander(
            cs.LigneDemandee(
                "CF-1",
                1,
                personnalisation={"message": "  Joyeux   anniversaire  " + "x" * 300, "destinataire": "<b>Awa</b>"},
            )
        )
        perso = commande.lignes.get().personnalisation
        self.assertEqual(len(perso["message"]), 200)
        self.assertTrue(perso["message"].startswith("Joyeux anniversaire"))
        self.assertEqual(perso["destinataire"], "<b>Awa</b>")  # stocké brut, jamais interprété : échappé à l'affichage

    def test_panier_conserve_selection_et_cadeau(self):
        box = self.box()
        panier = cs.Panier.objects.create() if hasattr(cs, "Panier") else None
        from orders.models import Panier

        panier = Panier.objects.create()
        cs.ajouter_au_panier(panier, box, selection=["B-1"], personnalisation={"message": "Bravo"})
        cs.ajouter_au_panier(panier, box, selection=["C-1"])
        ligne = panier.lignes.get()
        self.assertEqual((ligne.quantite, ligne.selection, ligne.personnalisation), (1, ["C-1"], {"message": "Bravo"}))


class ZonesEtVisibiliteTests(BaseComposition):
    def test_composant_non_livrable_dans_la_zone_refuse_le_coffret(self):
        autre = zone(self.marche, slug="yaounde-pilote")
        self.a.produit.zones_autorisees.add(autre)  # A livrable à Yaoundé seulement
        creer_compose("coffret-1", "CF-1", [(self.a, 1, False)])
        with self.assertRaises(cs.CommandeRefusee) as refus:
            self.commander(cs.LigneDemandee("CF-1", 1))
        self.assertEqual(refus.exception.champs, {"zone": "non_autorisee"})

    def test_coffrets_et_box_absents_de_la_boutique_des_categories_et_des_alertes_de_stock(self):
        from accounts.tests.outils import client_beauty

        creer_compose("coffret-1", "CF-1", [(self.a, 1, False)])
        page = client_beauty().get("/boutique/").content.decode()
        self.assertNotIn('href="/produit/coffret-1/"', page)
        self.assertNotIn("?cat=coffrets", page)
        nav = client_workshop()
        connecter(nav, creer_compte(email="d@nevarys.test", role=DIRECTION))
        self.assertNotContains(nav.get("/stock/?filtre=rupture"), "CF-1")
        self.assertContains(nav.get("/stock/"), "CF-1")  # visible dans la liste complète

    def test_vitrine_des_produits_simples_inchangee(self):
        from catalog import vitrine

        creer_compose("coffret-1", "CF-1", [(self.a, 1, False)])
        slugs = {p.slug for p in vitrine.produits(self.marche)}
        self.assertEqual(slugs, {"soin-a", "soin-b", "soin-c"})
        self.assertEqual({p.slug for p in vitrine.produits(self.marche, natures=(Nature.COFFRET,))}, {"coffret-1"})


class ConcurrenceCoffretTests(TransactionTestCase):
    def test_deux_acheteurs_pour_le_dernier_coffret(self):
        marche = marche_cm()
        z = zone(marche, slug="douala-pilote")
        z.quartiers = ["Akwa"]
        z.save()
        a = produit_complet(slug="soin-a", sku="A-1", stock=2).variantes.get()
        Produit.objects.filter(slug="soin-a").update(statut="publie")
        creer_compose("coffret-1", "CF-1", [(a, 2, False)], marche=marche)
        resultats = []
        depart = threading.Barrier(2)

        def acheter(i):
            try:
                depart.wait()
                cs.creer_commande(
                    marche,
                    [cs.LigneDemandee("CF-1", 1)],
                    cs.Coordonnees(f"Client {i}", f"+23769900000{i}", f"c{i}@example.com", "douala-pilote", "Akwa", ""),
                    "mtn",
                    "web",
                    fournisseur="simule",
                )
                resultats.append("ok")
            except cs.CommandeRefusee as refus:
                resultats.append(refus.code)
            finally:
                connections.close_all()

        fils = [threading.Thread(target=acheter, args=(i,)) for i in (1, 2)]
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        self.assertEqual(sorted(resultats), ["ok", "stock"])
        v = Variante.objects.get(sku="A-1")
        self.assertEqual((v.stock_physique, v.stock_reserve), (2, 2))
