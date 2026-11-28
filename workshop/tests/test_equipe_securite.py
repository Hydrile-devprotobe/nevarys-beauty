"""WORKSHOP : équipe et sécurité, récupération d'accès, profil, catégories, alertes, activités, session expirée."""

from django.test import TestCase
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_workshop, connecter, creer_compte
from catalog.models import Categorie
from operations.models import AuditEvent
from orders.models import DemandeSAV
from payments.tests.outils import catalogue, passer_commande, prestataire_repond


class Base(TestCase):
    def _client(self, role, email):
        nav = client_workshop()
        user = creer_compte(email=email, role=role)
        connecter(nav, user)
        return nav, user


class SecuriteTests(Base):
    def test_page_reservee_a_la_direction_avec_matrice_et_membres(self):
        direction, _u = self._client(DIRECTION, "d@nevarys.test")
        page = direction.get("/securite/")
        self.assertContains(page, "Permissions par rôle")
        self.assertContains(page, "d@nevarys.test")
        for role, email in ((CATALOGUE, "c@nevarys.test"), (LOGISTIQUE, "l@nevarys.test")):
            nav, _x = self._client(role, email)
            self.assertEqual(nav.get("/securite/").status_code, 403)

    def test_recuperation_d_acces_motivee_tracee_et_pas_sur_soi_meme(self):
        direction, moi = self._client(DIRECTION, "d2@nevarys.test")
        _nav, autre = self._client(LOGISTIQUE, "l2@nevarys.test")
        self.assertTrue(TOTPDevice.objects.filter(user=autre).exists())
        direction.post(f"/securite/{autre.pk}/mfa/", {"motif": ""})
        self.assertTrue(TOTPDevice.objects.filter(user=autre).exists())  # motif obligatoire
        direction.post(f"/securite/{moi.pk}/mfa/", {"motif": "test sur moi"})
        self.assertTrue(TOTPDevice.objects.filter(user=moi).exists())  # jamais sur son propre compte
        direction.post(f"/securite/{autre.pk}/mfa/", {"motif": "Téléphone perdu"})
        self.assertFalse(TOTPDevice.objects.filter(user=autre).exists())
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.MFA_REINITIALISE).exists())

    def test_reinitialisation_interdite_hors_direction(self):
        nav, _u = self._client(CATALOGUE, "c3@nevarys.test")
        _n, autre = self._client(LOGISTIQUE, "l3@nevarys.test")
        self.assertEqual(nav.post(f"/securite/{autre.pk}/mfa/", {"motif": "Téléphone perdu"}).status_code, 403)


class ProfilTests(Base):
    def test_profil_modifiable_et_mot_de_passe_trace(self):
        nav, user = self._client(LOGISTIQUE, "p@nevarys.test")
        nav.post("/profil/", {"action": "profil", "first_name": "Awa", "last_name": "Mbida"})
        user.refresh_from_db()
        self.assertEqual(user.last_name, "Mbida")
        r = nav.post(
            "/profil/", {"action": "mot_de_passe", "old_password": "faux", "new_password1": "x", "new_password2": "x"}
        )
        self.assertEqual(r.status_code, 200)
        self.assertFalse(AuditEvent.objects.filter(action=AuditEvent.Action.MOT_DE_PASSE_MODIFIE).exists())


class CategoriesTests(Base):
    def test_direction_cree_une_categorie_logistique_refusee(self):
        direction, _u = self._client(DIRECTION, "d4@nevarys.test")
        direction.post(
            "/categories/", {"nom": "Soins du corps", "slug": "soins-corps", "ordre": 3, "meta_description": ""}
        )
        self.assertTrue(Categorie.objects.filter(slug="soins-corps").exists())
        self.assertContains(direction.get("/categories/"), "Soins du corps")
        nav, _x = self._client(LOGISTIQUE, "l4@nevarys.test")
        self.assertEqual(nav.get("/categories/").status_code, 403)


class TableauTests(Base):
    def test_alertes_selon_les_droits_et_activites_recentes(self):
        marche, _z, _v = catalogue(stock=5)
        commande, tentative = passer_commande(marche)
        prestataire_repond(tentative, "complete")
        DemandeSAV.objects.create(numero="SAV-X1", commande=commande, type="autre", message="x")
        direction, _u = self._client(DIRECTION, "d5@nevarys.test")
        page = direction.get("/")
        self.assertContains(page, "demande SAV ouverte")
        self.assertContains(page, "Activités récentes de l")
        nav, _x = self._client(CATALOGUE, "c5@nevarys.test")
        self.assertNotContains(nav.get("/"), "demande SAV ouverte")
        self.assertContains(nav.get("/"), "Mes activités récentes")


class SessionExpireeTests(TestCase):
    def test_message_quand_une_page_protegee_renvoie_a_la_connexion(self):
        nav = client_workshop()
        r = nav.get("/commandes/", follow=True)
        self.assertContains(r, "Votre session a expiré")
        self.assertNotContains(nav.get("/comptes/connexion/"), "Votre session a expiré")
