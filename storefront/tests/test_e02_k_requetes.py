"""E02-K K14 : le nombre de requêtes SQL d'une liste d'API ne croît pas avec le nombre d'éléments."""

from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.tests.outils import client_beauty
from boxes import services as bs
from boxes.models import FormuleAbonnement, Periodicite
from boxes.tests.test_abonnements import ADRESSE, BaseBox
from catalog.models import Collection, CollectionProduit, Nature, Produit, Statut
from catalog.tests.fabriques import produit_complet, visuel
from contents.models import Contenu, QuestionFAQ, StatutContenu, TypeContenu
from customers import services as comptes
from customers.models import AdresseClient, Favori
from giftcards.models import CarteCadeau, StatutCarte
from messaging import services as messagerie
from orders.models import Commande
from orders.tests.test_composition_d05 import creer_compose
from payments.tests.outils import passer_commande
from promotions.models import Promotion, StatutPromotion, TypePromotion, TypeRemise

LISTES = [
    "/api/catalog",
    "/api/home",
    "/api/products",
    "/api/filters",
    "/api/collections",
    "/api/recommendations",
    "/api/coffrets",
    "/api/boxes",
    "/api/subscriptions",
    "/api/orders",
    "/api/favorites",
    "/api/gift-cards",
    "/api/notifications",
    "/api/messages",
    "/api/promotions",
    "/api/account/addresses",
    "/api/content/faq",
    "/api/content/articles",
]


class NombreDeRequetesTests(BaseBox):
    def setUp(self):
        super().setUp()
        self.entete = {"HTTP_AUTHORIZATION": f"Bearer {comptes.creer_jeton(self.client_obj)}"}
        self.rang = 0

    def ajouter(self):
        """Un élément de plus dans chacune des listes."""
        self.rang += 1
        n = self.rang
        produit = produit_complet(slug=f"parfum-{n}", sku=f"P-{n}", stock=50, montant=9000)
        Produit.objects.filter(pk=produit.pk).update(statut=Statut.PUBLIE)
        variante = produit.variantes.get()
        collection = Collection.objects.create(
            nom=f"Collection {n}", slug=f"collection-{n}", statut=Statut.PUBLIE, visuel=visuel()
        )
        CollectionProduit.objects.create(collection=collection, produit=produit, ordre=n)
        for nature, prefixe in ((Nature.COFFRET, "CF"), (Nature.BOX, "BX")):
            compose = creer_compose(
                f"{prefixe.lower()}-{n}", f"{prefixe}-{n + 10}", [(variante, 1, False)], montant=15000, nature=nature
            )
            if nature == Nature.BOX:
                formule = FormuleAbonnement.objects.create(
                    box=compose.produit, libelle="Mensuelle", periodicite=Periodicite.MENSUELLE
                )
                bs.souscrire(self.client_obj, formule, [], {}, ADRESSE(self.zone), "mtn")
        commande, _tentative = passer_commande(self.marche, sku=variante.sku, telephone="699000001", initier=False)
        Commande.objects.filter(pk=commande.pk).update(client=self.client_obj)
        Favori.objects.create(client=self.client_obj, produit=produit)
        AdresseClient.objects.create(
            client=self.client_obj,
            libelle=f"Adresse {n}",
            nom_complet="Aïcha Ngono",
            telephone="+237699000001",
            zone=self.zone,
            quartier="Akwa",
            repere="Face pharmacie",
        )
        CarteCadeau.objects.create(
            reference=f"CC-{n:08d}",
            empreinte=f"{n:064d}",
            code_fin=f"{n:04d}",
            montant_initial=10000,
            solde=10000,
            statut=StatutCarte.ACTIVE,
            proprietaire=self.client_obj,
        )
        messagerie.notifier(self.client_obj, "commande", f"Note {n}", cle=f"essai-{n}")
        messagerie.ouvrir(
            client=self.client_obj,
            email=self.client_obj.email,
            nom="Aïcha",
            sujet=f"Question numéro {n}",
            texte="Bonjour, une question.",
        )
        Promotion.objects.create(
            nom=f"Promo {n}",
            slug=f"promo-{n}",
            type=TypePromotion.AUTOMATIQUE,
            type_remise=TypeRemise.POURCENTAGE,
            valeur=5,
            statut=StatutPromotion.ACTIVE,
        ).produits.add(produit)
        QuestionFAQ.objects.create(categorie="Livraison", question=f"Question {n} ?", reponse="Oui.", publiee=True)
        Contenu.objects.create(
            type=TypeContenu.ARTICLE,
            slug=f"article-{n}",
            titre=f"Titre {n}",
            corps="Texte",
            statut=StatutContenu.PUBLIE,
            publie_le=timezone.now(),
            droits_verifies=True,
            visuel=visuel(),
        )

    def mesurer(self):
        mesures = {}
        for chemin in LISTES:
            cache.clear()
            with CaptureQueriesContext(connection) as requetes:
                reponse = client_beauty().get(chemin, **self.entete)
            self.assertEqual(reponse.status_code, 200, (chemin, reponse.content[:300]))
            mesures[chemin] = len(requetes)
        return mesures

    def test_les_listes_ne_multiplient_pas_les_requetes(self):
        self.ajouter()
        un = self.mesurer()
        for _ in range(5):
            self.ajouter()
        six = self.mesurer()
        # Limite connue : lire /api/subscriptions synchronise chaque abonnement sous verrou (logique d'argent, non
        # modifiée). Le coût est linéaire et borné ; toute autre liste doit être constante.
        abonnements = "/api/subscriptions"
        croissance = {c: (un[c], six[c]) for c in LISTES if six[c] > un[c] and c != abonnements}
        self.assertEqual(croissance, {})
        self.assertLessEqual((six[abonnements] - un[abonnements]) / 5, 9)
