"""D04 — favoris synchronisés (web + API à jeton), recommandations déterministes, assistant IA inactif."""

import json
from datetime import timedelta

from django.test import Client as Navigateur
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.tests.outils import client_beauty
from assistant import fournisseurs
from catalog import publication, recommandations
from catalog.models import Famille, FamilleOlfactive, Marque, Produit
from catalog.tests.fabriques import marche_cm, produit_complet, zone
from customers import services
from customers.models import Favori, JetonApi
from customers.tests.test_comptes import MDP, inscrit
from orders.models import Commande


def creer_parfum(slug, sku, marque=None, famille=None, prix=10000, stock=20):
    produit = produit_complet(slug=slug, sku=sku, montant=prix, famille=Famille.PARFUM, stock=stock)
    Produit.objects.filter(pk=produit.pk).update(marque=marque, famille_olfactive=famille)
    produit.zones_autorisees.add(zone(marche_cm(), slug="douala-pilote"))  # parfum : transport par zone autorisée
    publication.publier(produit, None)
    produit.refresh_from_db()
    return produit


class FavorisWebTests(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        z = zone(self.marche, slug="douala-pilote")
        z.quartiers = ["Akwa"]
        z.save()
        self.p1 = creer_parfum("alpha", "AL-1")
        self.p2 = creer_parfum("beta", "BE-1")

    def basculer(self, nav, slug, suivant=""):
        return nav.post("/compte/favoris/basculer/", {"produit": slug, "suivant": suivant}, follow=False)

    def test_visiteur_redirige_vers_la_connexion_sans_etat_conserve(self):
        reponse = self.basculer(client_beauty(), "alpha", "/produit/alpha/")
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(reponse["Location"].startswith("/compte/connexion/"))
        self.assertEqual(Favori.objects.count(), 0)

    def test_ajout_puis_retrait(self):
        nav, client = inscrit()
        self.basculer(nav, "alpha")
        self.assertEqual(list(client.favoris.values_list("produit__slug", flat=True)), ["alpha"])
        self.basculer(nav, "alpha")
        self.assertEqual(client.favoris.count(), 0)

    def test_bouton_etat_et_libelle_accessibles(self):
        nav, _c = inscrit()
        self.assertContains(nav.get("/produit/alpha/"), 'aria-pressed="false"')
        self.basculer(nav, "alpha")
        page = nav.get("/produit/alpha/").content.decode()
        self.assertIn('aria-pressed="true"', page)
        self.assertIn("Retirer des favoris", page)
        self.assertIn("Retirer Alpha des favoris", nav.get("/boutique/").content.decode())

    def test_produit_inconnu_ou_brouillon_404(self):
        nav, _c = inscrit()
        produit_complet(slug="brouillon", sku="BR-1")
        self.assertEqual(self.basculer(nav, "inconnu").status_code, 404)
        self.assertEqual(self.basculer(nav, "brouillon").status_code, 404)

    def test_get_interdit_et_csrf_actif(self):
        nav, _c = inscrit()
        self.assertEqual(nav.get("/compte/favoris/basculer/").status_code, 405)
        brut = Navigateur(enforce_csrf_checks=True, HTTP_HOST="beauty.localhost")
        self.assertEqual(brut.post("/compte/favoris/basculer/", {"produit": "alpha"}).status_code, 403)

    def test_redirection_ouverte_refusee(self):
        nav, _c = inscrit()
        reponse = self.basculer(nav, "alpha", "//evil.example/x")
        self.assertEqual(reponse["Location"], "/produit/alpha/")

    def test_page_favoris_vide_puis_remplie(self):
        nav, _c = inscrit()
        self.assertContains(nav.get("/compte/favoris/"), "Aucun favori pour le moment")
        self.basculer(nav, "alpha")
        page = nav.get("/compte/favoris/").content.decode()
        self.assertIn('href="/produit/alpha/"', page)
        self.assertNotIn("Aucun favori pour le moment", page)

    def test_page_exige_la_connexion(self):
        self.assertEqual(client_beauty().get("/compte/favoris/").status_code, 302)

    def test_favori_retire_de_la_vente_signale_sans_etre_affiche(self):
        nav, client = inscrit()
        self.basculer(nav, "alpha")
        Produit.objects.filter(slug="alpha").update(statut="brouillon")
        page = nav.get("/compte/favoris/").content.decode()
        self.assertNotIn('href="/produit/alpha/"', page)
        self.assertIn("n’est plus en vente", page)
        self.assertEqual(client.favoris.count(), 1)  # conservé : revient si la fiche est republiée

    def test_favoris_propres_a_chaque_client(self):
        nav1, c1 = inscrit()
        nav2, c2 = inscrit(email="autre@example.com")
        self.basculer(nav1, "alpha")
        self.assertEqual(c2.favoris.count(), 0)
        self.assertContains(nav2.get("/produit/alpha/"), 'aria-pressed="false"')

    def test_suppression_du_compte_efface_les_favoris(self):
        nav, client = inscrit()
        self.basculer(nav, "alpha")
        services.supprimer_compte(client)
        self.assertEqual(Favori.objects.count(), 0)

    def test_export_des_donnees_inclut_les_favoris(self):
        nav, client = inscrit()
        self.basculer(nav, "alpha")
        self.assertIn("alpha", json.dumps(services.exporter_donnees(client)))


class ApiFavorisTests(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        zone(self.marche)
        creer_parfum("alpha", "AL-1")
        _nav, self.client_obj = inscrit()
        self.http = Navigateur(HTTP_HOST="beauty.localhost")

    def jeton(self, mdp=MDP, email="aicha@example.com"):
        return self.http.post(
            "/api/account/token", json.dumps({"email": email, "password": mdp}), content_type="application/json"
        )

    def entete(self, brut):
        return {"HTTP_AUTHORIZATION": f"Bearer {brut}"}

    def test_jeton_puis_favoris_idempotents(self):
        reponse = self.jeton()
        self.assertEqual(reponse.status_code, 201)
        brut = reponse.json()["token"]
        for _ in range(2):  # idempotent
            self.assertEqual(self.http.put("/api/favorites/alpha", **self.entete(brut)).status_code, 200)
        liste = self.http.get("/api/favorites", **self.entete(brut)).json()
        self.assertEqual((liste["count"], liste["items"][0]["slug"]), (1, "alpha"))
        for _ in range(2):
            self.assertEqual(self.http.delete("/api/favorites/alpha", **self.entete(brut)).status_code, 200)
        self.assertEqual(self.http.get("/api/favorites", **self.entete(brut)).json()["count"], 0)

    def test_synchronisation_web_et_api(self):
        brut = self.jeton().json()["token"]
        self.http.put("/api/favorites/alpha", **self.entete(brut))
        nav = client_beauty()
        nav.post("/compte/connexion/", {"email": "aicha@example.com", "mot_de_passe": MDP})
        self.assertContains(nav.get("/produit/alpha/"), 'aria-pressed="true"')
        nav.post("/compte/favoris/basculer/", {"produit": "alpha"})
        self.assertEqual(self.http.get("/api/favorites", **self.entete(brut)).json()["count"], 0)

    def test_acces_refuse_sans_jeton_ou_avec_jeton_invalide(self):
        for entete in ({}, self.entete("faux"), {"HTTP_AUTHORIZATION": "Basic abc"}):
            reponse = self.http.get("/api/favorites", **entete)
            self.assertEqual(reponse.status_code, 401)
            self.assertEqual(reponse["WWW-Authenticate"], "Bearer")
        self.assertEqual(self.http.put("/api/favorites/alpha").status_code, 401)

    def test_identifiants_incorrects_message_uniforme_et_limitation(self):
        a = self.jeton(mdp="faux-faux-faux")
        b = self.jeton(email="inconnu@example.com")
        self.assertEqual((a.status_code, b.status_code), (401, 401))
        self.assertEqual(a.json(), b.json())
        for _ in range(6):
            self.jeton(mdp="faux-faux-faux")
        self.assertEqual(self.jeton().status_code, 429)

    def test_corps_invalide_422(self):
        for corps in ("pas du json", "[]", json.dumps({"email": 1, "password": "x"})):
            reponse = self.http.post("/api/account/token", corps, content_type="application/json")
            self.assertEqual(reponse.status_code, 422)

    def test_compte_non_verifie_refuse(self):
        inscrit(email="nv@example.com", verifie=False)
        self.assertEqual(self.jeton(email="nv@example.com").status_code, 403)

    def test_jeton_stocke_haché_et_revocable(self):
        brut = self.jeton().json()["token"]
        self.assertNotIn(brut, [j.empreinte for j in JetonApi.objects.all()])
        self.assertEqual(self.http.delete("/api/account/token", **self.entete(brut)).status_code, 204)
        self.assertEqual(self.http.get("/api/favorites", **self.entete(brut)).status_code, 401)

    def test_jeton_expire_invalide(self):
        brut = self.jeton().json()["token"]
        JetonApi.objects.update(expire_le=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.http.get("/api/favorites", **self.entete(brut)).status_code, 401)

    def test_changement_de_mot_de_passe_invalide_les_jetons(self):
        brut = self.jeton().json()["token"]
        services.changer_mot_de_passe(self.client_obj, "Nouveau-mot-2026!")
        self.assertEqual(self.http.get("/api/favorites", **self.entete(brut)).status_code, 401)

    def test_compte_supprime_invalide_les_jetons(self):
        brut = self.jeton().json()["token"]
        services.supprimer_compte(self.client_obj)
        self.assertEqual(self.http.get("/api/favorites", **self.entete(brut)).status_code, 401)

    def test_produit_inconnu_404_et_retrait_idempotent(self):
        brut = self.jeton().json()["token"]
        self.assertEqual(self.http.put("/api/favorites/inconnu", **self.entete(brut)).status_code, 404)
        self.assertEqual(self.http.delete("/api/favorites/inconnu", **self.entete(brut)).status_code, 204)

    def test_un_jeton_ne_voit_que_ses_favoris(self):
        brut = self.jeton().json()["token"]
        self.http.put("/api/favorites/alpha", **self.entete(brut))
        inscrit(email="b@example.com")
        autre = self.http.post(
            "/api/account/token",
            json.dumps({"email": "b@example.com", "password": MDP}),
            content_type="application/json",
        ).json()["token"]
        self.assertEqual(self.http.get("/api/favorites", **self.entete(autre)).json()["count"], 0)

    def test_reponse_sans_donnee_personnelle(self):
        brut = self.jeton().json()["token"]
        self.http.put("/api/favorites/alpha", **self.entete(brut))
        corps = self.http.get("/api/favorites", **self.entete(brut)).content.decode()
        self.assertNotIn("aicha@example.com", corps)


class RecommandationsTests(TestCase):
    def setUp(self):
        self.marche = marche_cm()
        z = zone(self.marche, slug="douala-pilote")
        z.quartiers = ["Akwa", "Bonapriso"]
        z.save()
        self.m1, self.m2 = Marque.objects.create(nom="M1", slug="m1"), Marque.objects.create(nom="M2", slug="m2")
        self.f1, self.f2 = (
            FamilleOlfactive.objects.create(nom="F1", slug="f1"),
            FamilleOlfactive.objects.create(nom="F2", slug="f2"),
        )
        self.a = creer_parfum("ancre", "AN-1", self.m1, self.f1)
        self.meme_famille = creer_parfum("meme-famille", "MF-1", self.m2, self.f1)
        self.meme_marque = creer_parfum("meme-marque", "MM-1", self.m1, self.f2)
        self.autre = creer_parfum("autre", "AU-1", self.m2, self.f2)

    def noms(self, **kw):
        return [p.slug for p, _r in recommandations.recommander(self.marche, **kw)]

    def test_ordre_par_score_puis_nom_et_ancre_exclue(self):
        # tous partagent la catégorie « parfum » (+1) ; famille +3 ; marque +2
        self.assertEqual(self.noms(produit=self.a), ["meme-famille", "meme-marque", "autre"])

    def test_raisons_explicites(self):
        raisons = {p.slug: r for p, r in recommandations.recommander(self.marche, produit=self.a)}
        self.assertIn("Même famille olfactive", raisons["meme-famille"])
        self.assertIn("Même marque", raisons["meme-marque"])
        self.assertEqual(raisons["autre"], ["Même catégorie"])

    def test_deterministe(self):
        premier = self.noms(produit=self.a)
        for _ in range(3):
            self.assertEqual(self.noms(produit=self.a), premier)

    def test_sans_ancre_aucune_recommandation(self):
        self.assertEqual(recommandations.recommander(self.marche), [])
        _nav, client = inscrit()
        self.assertEqual(recommandations.recommander(self.marche, client=client), [])

    def test_hors_stock_et_hors_vente_exclus(self):
        autre = Produit.objects.get(slug="autre")
        Produit.objects.filter(pk=autre.pk).update(statut="brouillon")
        self.assertNotIn("autre", self.noms(produit=self.a))
        from catalog.models import Variante

        Variante.objects.filter(sku="MF-1").update(stock_physique=0)
        self.assertNotIn("meme-famille", self.noms(produit=self.a))

    def test_co_achat_prime_sur_les_autres_criteres(self):
        from orders import services as commandes_services

        # même commande contenant l'ancre et « autre »
        commande2 = commandes_services.creer_commande(
            self.marche,
            [commandes_services.LigneDemandee("AN-1", 1), commandes_services.LigneDemandee("AU-1", 1)],
            commandes_services.Coordonnees("Client", "+237699000000", "c@example.com", "douala-pilote", "Akwa", ""),
            "mtn",
            "web",
            fournisseur="simule",
        )
        Commande.objects.filter(pk=commande2.pk).update(statut_paiement="paye")
        self.assertEqual(self.noms(produit=self.a)[0], "autre")  # 4 + 1 contre 3 + 1

    def test_commande_non_payee_ne_compte_pas(self):
        from orders import services as cs

        commande = cs.creer_commande(
            self.marche,
            [cs.LigneDemandee("AN-1", 1), cs.LigneDemandee("AU-1", 1)],
            cs.Coordonnees("Client", "+237699000000", "c@example.com", "douala-pilote", "Akwa", ""),
            "mtn",
            "web",
            fournisseur="simule",
        )
        self.assertEqual(commande.statut_paiement, "en_attente")
        self.assertEqual(self.noms(produit=self.a)[0], "meme-famille")

    def test_ancres_du_client_favoris_et_achats(self):
        nav, client = inscrit()
        services.definir_favori(client, self.a, True)
        self.assertEqual(self.noms(client=client)[0], "meme-famille")
        page = nav.get("/compte/favoris/").content.decode()
        self.assertIn("Recommandé pour vous", page)
        self.assertIn("Même famille olfactive", page)

    def test_fiche_produit_affiche_les_raisons(self):
        page = client_beauty().get("/produit/ancre/").content.decode()
        self.assertIn("Vous aimerez aussi", page)
        self.assertIn("Même famille olfactive", page)


class AssistantInactifTests(TestCase):
    def setUp(self):
        zone(marche_cm())

    def test_aucun_fournisseur_par_defaut(self):
        self.assertFalse(fournisseurs.actif())
        with self.assertRaises(fournisseurs.AssistantIndisponible):
            fournisseurs.fournisseur_actif().repondre("Bonjour", [])

    def test_valeur_inconnue_retombe_sur_aucun(self):
        with override_settings(NEVARYS_ASSISTANT_FOURNISSEUR="openai"):
            self.assertFalse(fournisseurs.actif())

    def test_page_honnete_sans_reponse_simulee(self):
        page = client_beauty().get("/assistant/").content.decode()
        self.assertIn("Fonction non activée", page)
        self.assertIn("Aucune réponse n’est simulée", page)
        principal = page.split("<main", 1)[1].split("</main>", 1)[0]
        self.assertNotIn("<textarea", principal)  # aucune question à écrire tant que la fonction n'est pas activée
        self.assertNotIn('method="post"', principal)
        self.assertIn('action="/recherche/"', principal)  # la seule saisie mène à la recherche réelle
        reponse = client_beauty().post("/assistant/", {"question": "Quel parfum ?"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Fonction non activée")

    def test_aucune_question_conservee(self):
        from operations.models import AuditEvent

        avant = AuditEvent.objects.count()
        client_beauty().post("/assistant/", {"question": "Texte personnel"})
        self.assertEqual(AuditEvent.objects.count(), avant)

    def test_contexte_catalogue_sans_donnee_personnelle(self):
        from assistant.contexte import contexte_catalogue

        creer_parfum("alpha", "AL-1")
        cles = set(contexte_catalogue(marche_cm())[0])
        self.assertEqual(cles, {"nom", "categorie", "marque", "famille_olfactive", "prix_min", "devise"})

    def test_aucune_cle_ni_fournisseur_dans_le_depot(self):
        import pathlib

        for fichier in pathlib.Path("assistant").rglob("*.py"):
            texte = fichier.read_text(encoding="utf-8").lower()
            self.assertNotIn("api_key", texte, fichier)
            self.assertNotIn("sk-", texte, fichier)
