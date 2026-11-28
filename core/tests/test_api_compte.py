"""API mobile v1 — compte : inscription, OTP, connexion, mot de passe, profil, adresses, confidentialité, config."""

import json

from django.test import TestCase

from accounts.tests.outils import client_beauty
from catalog.models import ZoneLivraison
from customers.models import Client
from customers.tests.test_comptes import dernier_code
from payments.tests.outils import catalogue

MDP = "Prune-et-Or-2026!"
AUTRE = "Nouvelle-Prune-2027!"


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, _v = catalogue()
        self.api = client_beauty()

    def post(self, chemin, corps, jeton=None, methode="post"):
        extra = {"HTTP_AUTHORIZATION": f"Bearer {jeton}"} if jeton else {}
        return getattr(self.api, methode)(chemin, json.dumps(corps), content_type="application/json", **extra)

    def get(self, chemin, jeton=None):
        extra = {"HTTP_AUTHORIZATION": f"Bearer {jeton}"} if jeton else {}
        return self.api.get(chemin, **extra)

    def inscrire(self, email="aicha@example.com", **extra):
        return self.post(
            "/api/account/register",
            {
                "email": email,
                "password": MDP,
                "firstName": "Aïcha",
                "lastName": "Ngono",
                "acceptedTerms": True,
                **extra,
            },
        )

    def compte(self, email="aicha@example.com"):
        self.inscrire(email)
        reponse = self.post("/api/account/verify", {"email": email, "code": dernier_code()})
        assert reponse.status_code == 201, reponse.content
        return reponse.json()["token"]


class InscriptionTests(Base):
    def test_inscription_puis_code_ouvre_la_session(self):
        reponse = self.inscrire()
        self.assertEqual((reponse.status_code, reponse.json()["status"]), (202, "verification_required"))
        self.assertFalse(Client.objects.get().verifie)
        ok = self.post("/api/account/verify", {"email": "aicha@example.com", "code": dernier_code()})
        self.assertEqual(ok.status_code, 201)
        self.assertTrue(ok.json()["customer"]["emailVerified"])
        self.assertEqual(self.get("/api/account/profile", ok.json()["token"]).json()["firstName"], "Aïcha")

    def test_cgv_obligatoires_et_mot_de_passe_faible(self):
        sans = self.post("/api/account/register", {"email": "a@example.com", "password": MDP})
        self.assertEqual(sans.json()["error"], "terms_required")
        faible = self.post(
            "/api/account/register", {"email": "a@example.com", "password": "court", "acceptedTerms": True}
        )
        self.assertEqual((faible.status_code, faible.json()["error"]), (422, "weak_password"))
        self.assertEqual(Client.objects.count(), 0)

    def test_aucune_fuite_sur_une_adresse_existante(self):
        self.compte()
        reponse = self.inscrire()
        self.assertEqual((reponse.status_code, reponse.json()["status"]), (202, "verification_required"))
        self.assertEqual(Client.objects.count(), 1)

    def test_mauvais_code_puis_verrouillage(self):
        self.inscrire()
        for _ in range(5):
            r = self.post("/api/account/verify", {"email": "aicha@example.com", "code": "000000"})
            self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()["error"], "code_locked")
        # Le bon code ne passe plus : il faut en redemander un.
        self.assertEqual(
            self.post("/api/account/verify", {"email": "aicha@example.com", "code": dernier_code()}).status_code, 422
        )

    def test_connexion_refusee_tant_que_l_email_n_est_pas_verifie(self):
        self.inscrire()
        r = self.post("/api/account/token", {"email": "aicha@example.com", "password": MDP})
        self.assertEqual((r.status_code, r.json()["error"]), (403, "email_not_verified"))

    def test_renvoi_de_code_ne_revele_rien(self):
        self.assertEqual(self.post("/api/account/resend", {"email": "inconnu@example.com"}).status_code, 202)
        self.inscrire()
        self.assertEqual(self.post("/api/account/resend", {"email": "aicha@example.com"}).status_code, 202)

    def test_telephone_invalide_refuse(self):
        r = self.inscrire(phone="12")
        self.assertEqual((r.status_code, r.json()["error"]), (422, "invalid_phone"))


class MotDePasseTests(Base):
    def test_oubli_puis_reinitialisation(self):
        self.compte()
        self.assertEqual(self.post("/api/account/password/forgot", {"email": "aicha@example.com"}).status_code, 202)
        self.assertEqual(self.post("/api/account/password/forgot", {"email": "nul@example.com"}).status_code, 202)
        code = dernier_code()
        faible = self.post(
            "/api/account/password/reset", {"email": "aicha@example.com", "code": code, "password": "court"}
        )
        self.assertEqual(faible.json()["error"], "weak_password")
        # Le code n'a pas été consommé par la tentative à mot de passe faible.
        ok = self.post("/api/account/password/reset", {"email": "aicha@example.com", "code": code, "password": AUTRE})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(
            self.post("/api/account/token", {"email": "aicha@example.com", "password": MDP}).status_code, 401
        )
        self.assertEqual(
            self.post("/api/account/token", {"email": "aicha@example.com", "password": AUTRE}).status_code, 201
        )

    def test_changement_exige_l_ancien_mot_de_passe_et_revoque_les_jetons(self):
        ancien = self.compte()
        refus = self.post("/api/account/password", {"current": "faux", "new": AUTRE}, ancien)
        self.assertEqual(refus.status_code, 422)
        ok = self.post("/api/account/password", {"current": MDP, "new": AUTRE}, ancien)
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(self.get("/api/account/profile", ancien).status_code, 401)
        self.assertEqual(self.get("/api/account/profile", ok.json()["token"]).status_code, 200)


class ProfilEtAdressesTests(Base):
    def test_profil_modifiable_et_isole(self):
        jeton = self.compte()
        r = self.post(
            "/api/account/profile", {"firstName": "Awa", "phone": "6 99 00 00 00", "marketing": True}, jeton, "patch"
        )
        self.assertEqual(
            (r.json()["firstName"], r.json()["phone"], r.json()["marketing"]), ("Awa", "+237699000000", True)
        )
        self.assertEqual(self.get("/api/account/profile").status_code, 401)

    def adresse(self, **extra):
        return {
            "label": "Domicile",
            "fullName": "Aïcha Ngono",
            "phone": "699000000",
            "zoneId": self.zone.slug,
            "area": "Akwa",
            **extra,
        }

    def test_adresses_crud_defaut_et_cloisonnement(self):
        jeton = self.compte()
        autre = self.compte("autre@example.com")
        zone = ZoneLivraison.objects.get(pk=self.zone.pk)
        valide = self.adresse(area=(zone.quartiers or ["Akwa"])[0])
        cree = self.post("/api/account/addresses", valide, jeton)
        self.assertEqual(cree.status_code, 201, cree.content)
        self.assertTrue(cree.json()["default"])
        pk = cree.json()["id"]
        modif = self.post(f"/api/account/addresses/{pk}", {**valide, "label": "Bureau"}, jeton, "put")
        self.assertEqual(modif.json()["label"], "Bureau")
        self.assertEqual(self.get("/api/account/addresses", autre).json()["items"], [])
        self.assertEqual(self.post(f"/api/account/addresses/{pk}", valide, autre, "put").status_code, 404)
        self.assertEqual(
            self.api.delete(f"/api/account/addresses/{pk}", HTTP_AUTHORIZATION=f"Bearer {jeton}").status_code, 204
        )

    def test_adresse_invalide(self):
        jeton = self.compte()
        r = self.post("/api/account/addresses", self.adresse(phone="123", zoneId="inconnue"), jeton)
        self.assertEqual(r.status_code, 422)
        self.assertEqual(set(r.json()["fields"]), {"phone", "zoneId"})

    def test_dix_adresses_au_maximum(self):
        jeton = self.compte()
        zone = ZoneLivraison.objects.get(pk=self.zone.pk)
        valide = self.adresse(area=(zone.quartiers or ["Akwa"])[0])
        for _ in range(10):
            self.assertEqual(self.post("/api/account/addresses", valide, jeton).status_code, 201)
        self.assertEqual(self.post("/api/account/addresses", valide, jeton).json()["error"], "address_limit")


class ConfidentialiteEtConfigTests(Base):
    def test_export_des_donnees_du_titulaire(self):
        jeton = self.compte()
        export = self.get("/api/account/export", jeton).json()
        self.assertEqual(export["client"]["email"], "aicha@example.com")

    def test_suppression_exige_mot_de_passe_et_code(self):
        jeton = self.compte()
        self.assertEqual(self.post("/api/account/delete/request", {}, jeton).status_code, 202)
        code = dernier_code()
        self.assertEqual(self.post("/api/account/delete", {"password": "faux", "code": code}, jeton).status_code, 422)
        self.assertEqual(self.post("/api/account/delete", {"password": MDP, "code": "000000"}, jeton).status_code, 422)
        self.assertEqual(self.post("/api/account/delete", {"password": MDP, "code": code}, jeton).status_code, 204)
        self.assertEqual(self.get("/api/account/profile", jeton).status_code, 401)
        self.assertTrue(Client.objects.get().supprime_le)

    def test_configuration_publique_et_politique_de_version(self):
        r = self.api.get("/api/app/config", HTTP_X_APP_VERSION="0.9.0").json()
        self.assertEqual((r["apiVersion"], r["market"]["currency"]), (1, "XAF"))
        self.assertTrue(r["updateRequired"])
        self.assertFalse(self.api.get("/api/app/config", HTTP_X_APP_VERSION="1.0.0").json()["updateRequired"])
        self.assertFalse(self.api.get("/api/app/config").json()["updateRequired"])


class Reponses204Tests(Base):
    def test_un_204_n_a_jamais_de_corps(self):
        """Un corps sur une réponse 204 casse les clients HTTP stricts (navigateurs, proxys)."""
        jeton = self.compte()
        reponse = self.api.delete("/api/account/token", HTTP_AUTHORIZATION=f"Bearer {jeton}")
        self.assertEqual((reponse.status_code, reponse.content), (204, b""))


class ReponseDeConnexionTests(Base):
    def test_la_connexion_renvoie_le_profil_complet(self):
        self.compte()
        r = self.post("/api/account/token", {"email": "aicha@example.com", "password": MDP}).json()["customer"]
        self.assertEqual((r["email"], r["firstName"], r["emailVerified"]), ("aicha@example.com", "Aïcha", True))
