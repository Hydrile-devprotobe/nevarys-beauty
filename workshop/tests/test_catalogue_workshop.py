"""WORKSHOP : parcours rédiger → variantes → visuels → aperçu → publier, droits serveur."""

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE, ROLES
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from catalog.models import Famille, Prix, Produit, Statut, Variante
from catalog.tests.fabriques import categorie, image_jpeg, marche_cm, produit_complet
from inventory.models import MouvementStock
from operations.models import AuditEvent


def donnees(produit, variantes, **fiche):
    champs = {
        "nom": produit.nom,
        "categorie": produit.categorie_id,
        "accroche": produit.accroche,
        "description": "",
        "usage": "",
        "code_fiscal": "standard",
        "fonction": produit.fonction,
        "inci": produit.inci,
        "precautions": produit.precautions,
        "dossier_fournisseur": produit.dossier_fournisseur,
        **fiche,
    }
    data = {f"fiche-{k}": v for k, v in champs.items()}
    existantes = list(produit.variantes.order_by("ordre", "sku"))
    data.update(
        {
            "variantes-TOTAL_FORMS": str(len(variantes)),
            "variantes-INITIAL_FORMS": str(len(existantes)),
            "variantes-MIN_NUM_FORMS": "0",
            "variantes-MAX_NUM_FORMS": "1000",
        }
    )
    for i, v in enumerate(variantes):
        if i < len(existantes):
            data[f"variantes-{i}-id"] = str(existantes[i].pk)
        for cle, valeur in {"seuil_alerte": "2", "actif": "on", **v}.items():
            if valeur is not None:
                data[f"variantes-{i}-{cle}"] = valeur
    return data


class ParcoursTests(TestCase):
    def setUp(self):
        marche_cm()
        categorie(Famille.COSMETIQUE)
        self.client = client_workshop()
        self.user = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        connecter(self.client, self.user)

    def test_rediger_variantes_visuel_apercu_publier_consulter(self):
        reponse = self.client.post(
            "/catalogue/nouveau/",
            {"nom": "Lait Corps Karité", "categorie": categorie().pk, "accroche": "Un lait corps fondant."},
        )
        produit = Produit.objects.get(slug="lait-corps-karite")
        self.assertRedirects(reponse, f"/catalogue/{produit.pk}/", fetch_redirect_response=False)
        self.assertEqual(produit.statut, Statut.BROUILLON)
        url = f"/catalogue/{produit.pk}/"
        reponse = self.client.post(
            url,
            donnees(
                produit,
                [{"sku": "lait-200", "contenance": "200 ml", "montant": "8500"}],
                fonction="Hydratant corps",
                inci="Aqua, Glycerin",
                precautions="Usage externe.",
                dossier_fournisseur="DOS-1",
            ),
        )
        self.assertEqual(reponse.status_code, 302, reponse.content[:500])
        variante = Variante.objects.get(sku="LAIT-200")
        self.assertEqual(Prix.objects.get(variante=variante).montant, 8500)
        self.client.post(f"{url}publier/")
        produit.refresh_from_db()
        self.assertEqual(produit.statut, Statut.BROUILLON)  # aucun visuel : refusé
        self.assertEqual(client_beauty().get("/produit/lait-corps-karite/").status_code, 404)
        fichier = SimpleUploadedFile("lait.jpg", image_jpeg(), content_type="image/jpeg")
        self.client.post(
            f"{url}visuels/",
            {"fichier": fichier, "alt": "Flacon de lait corps", "source": "Studio NÉVARYS", "droits": "Photo NÉVARYS"},
        )
        self.assertEqual(produit.images.count(), 1)
        apercu = self.client.get(f"{url}apercu/")
        self.assertContains(apercu, "APERÇU — non publié")
        self.assertContains(apercu, "8 500 FCFA")
        self.client.post(f"{url}publier/")
        produit.refresh_from_db()
        self.assertEqual(produit.statut, Statut.PUBLIE)
        self.assertContains(client_beauty().get("/produit/lait-corps-karite/"), "Lait Corps Karité")
        actions = set(AuditEvent.objects.filter(cible_id=str(produit.pk)).values_list("action", flat=True))
        self.assertTrue({"produit_cree", "prix_modifie", "media_ajoute", "produit_refuse", "produit_publie"} <= actions)

    def test_sku_duplique_refuse(self):
        produit_complet(sku="ECLAT-30")
        autre = produit_complet(slug="autre", sku="AUTRE-30")
        reponse = self.client.post(
            f"/catalogue/{autre.pk}/", donnees(autre, [{}, {"sku": "eclat-30", "contenance": "50 ml"}])
        )
        self.assertContains(reponse, "Ce SKU existe déjà dans le catalogue.")
        reponse = self.client.post(
            f"/catalogue/{autre.pk}/",
            donnees(autre, [{}, {"sku": "NOUVEAU-1", "contenance": "1"}, {"sku": "nouveau-1", "contenance": "2"}]),
        )
        self.assertContains(reponse, "Ce SKU est saisi deux fois.")
        self.assertEqual(Variante.objects.filter(sku__iexact="nouveau-1").count(), 0)

    def test_fiche_publiee_reste_complete(self):
        produit = produit_complet()
        self.client.post(f"/catalogue/{produit.pk}/publier/")
        reponse = self.client.post(f"/catalogue/{produit.pk}/", donnees(produit, [{}], inci=""), follow=True)
        self.assertContains(reponse, "Modification refusée")
        produit.refresh_from_db()
        self.assertEqual(produit.inci, "Aqua, Glycerin")

    def test_sku_fige_apres_creation(self):
        produit = produit_complet(sku="FIXE-30")
        self.client.post(f"/catalogue/{produit.pk}/", donnees(produit, [{"sku": "CHANGE-30"}]))
        self.assertTrue(Variante.objects.filter(sku="FIXE-30").exists())
        self.assertFalse(Variante.objects.filter(sku="CHANGE-30").exists())

    def test_ajustement_de_stock_motive(self):
        produit = produit_complet(sku="STOCK-1", stock=3)
        reponse = self.client.post(
            "/stock/STOCK-1/",
            {"ajuster": "1", "ajuster-type": "correction", "ajuster-quantite": "4", "ajuster-motif": ""},
        )
        self.assertContains(reponse, "Ce champ est obligatoire")
        self.client.post(
            "/stock/STOCK-1/",
            {"ajuster": "1", "ajuster-type": "correction", "ajuster-quantite": "4", "ajuster-motif": "Inventaire"},
        )
        variante = produit.variantes.get()
        self.assertEqual(variante.stock_physique, 7)
        self.assertEqual(sum(MouvementStock.objects.filter(variante=variante).values_list("quantite", flat=True)), 7)


class DroitsTests(TestCase):
    def setUp(self):
        marche_cm()
        self.produit = produit_complet()

    def _client(self, role, email):
        client = client_workshop()
        connecter(client, creer_compte(email=email, role=role))
        return client

    def test_catalogue_edite_sans_modifier_les_prix(self):
        client = self._client(CATALOGUE, "c@nevarys.test")
        page = client.get(f"/catalogue/{self.produit.pk}/")
        self.assertContains(page, "Prix modifiables par la Direction")
        client.post(
            f"/catalogue/{self.produit.pk}/", donnees(self.produit, [{"montant": "1"}], accroche="Nouvelle accroche")
        )
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.accroche, "Nouvelle accroche")
        self.assertEqual(Prix.objects.get(variante__produit=self.produit).montant, 14500)
        self.assertEqual(client.get("/stock/").status_code, 403)
        self.assertEqual(client.post("/stock/SERUM-30/", {"ajuster": "1"}).status_code, 403)

    def test_catalogue_exclu_des_champs_clients(self):
        from django.contrib.auth.models import Group

        codes = set(Group.objects.get(name=CATALOGUE).permissions.values_list("codename", flat=True))
        self.assertFalse(codes & {"voir_coordonnees_clients", "voir_commandes", "traiter_expeditions"})
        self.assertNotIn(("accounts", "voir_coordonnees_clients"), ROLES[CATALOGUE])
        client = self._client(CATALOGUE, "c2@nevarys.test")
        self.assertEqual(client.get("/commandes/").status_code, 403)
        self.assertEqual(client.get("/admin/accounts/user/").status_code, 403)

    def test_logistique_stock_sans_catalogue(self):
        client = self._client(LOGISTIQUE, "l@nevarys.test")
        for url in (
            "/catalogue/",
            f"/catalogue/{self.produit.pk}/",
            f"/catalogue/{self.produit.pk}/apercu/",
            "/collections/",
            "/medias/",
        ):
            with self.subTest(url=url):
                self.assertEqual(client.get(url).status_code, 403)
        self.assertEqual(client.post(f"/catalogue/{self.produit.pk}/publier/").status_code, 403)
        self.assertEqual(client.get("/stock/").status_code, 200)
        client.post(
            "/stock/SERUM-30/",
            {"ajuster": "1", "ajuster-type": "casse", "ajuster-quantite": "-1", "ajuster-motif": "Flacon fêlé"},
        )
        self.assertEqual(self.produit.variantes.get().stock_physique, 4)

    def test_anonyme_et_beauty_n_atteignent_pas_l_apercu(self):
        self.assertEqual(client_workshop().get(f"/catalogue/{self.produit.pk}/apercu/").status_code, 302)
        self.assertEqual(client_beauty().get(f"/catalogue/{self.produit.pk}/apercu/").status_code, 404)

    def test_direction_modifie_un_prix_journalise(self):
        client = self._client(DIRECTION, "d@nevarys.test")
        client.post(f"/catalogue/{self.produit.pk}/", donnees(self.produit, [{"montant": "15000"}]))
        self.assertEqual(Prix.objects.get(variante__produit=self.produit).montant, 15000)
        evenement = AuditEvent.objects.get(action="prix_modifie")
        self.assertEqual((evenement.details["avant"], evenement.details["apres"]), (14500, 15000))
