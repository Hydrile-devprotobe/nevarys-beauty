"""Administration, commandes de bootstrap et de récupération."""

import io
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import CommandError, call_command
from django.test import TestCase
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts import mfa
from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE, ROLES, synchroniser_roles
from operations.models import AuditEvent

from .outils import client_workshop, connecter, creer_compte

MDP_FORT = "Losange-Dore-Douala-2026"


class BootstrapTests(TestCase):
    def _bootstrap(self, mdp=MDP_FORT, email="awa@nevarys.test"):
        with mock.patch("sys.stdin", io.StringIO(mdp + "\n")):
            call_command(
                "nevarys_bootstrap_direction",
                email=email,
                prenom="Awa",
                nom="Ngo",
                mot_de_passe_stdin=True,
                stdout=io.StringIO(),
            )

    def test_cree_un_compte_direction_sans_secret_commite(self):
        self._bootstrap()
        user = get_user_model().objects.get(email="awa@nevarys.test")
        self.assertTrue(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(set(user.groups.values_list("name", flat=True)), {DIRECTION})
        self.assertTrue(user.peut_enroler_mfa())
        self.assertTrue(user.check_password(MDP_FORT))
        self.assertTrue(AuditEvent.objects.filter(action="compte_cree", cible_id=str(user.pk)).exists())

    def test_refuse_un_second_bootstrap(self):
        self._bootstrap()
        with self.assertRaisesMessage(CommandError, "existe déjà"):
            self._bootstrap(email="autre@nevarys.test")

    def test_refuse_un_mot_de_passe_faible(self):
        with self.assertRaises(CommandError):
            self._bootstrap(mdp="12345678")
        self.assertFalse(get_user_model().objects.exists())

    def test_parcours_complet_apres_bootstrap(self):
        self._bootstrap()
        user = get_user_model().objects.get(email="awa@nevarys.test")
        client = client_workshop()
        reponse = client.post("/comptes/connexion/", {"username": "AWA@nevarys.test", "password": MDP_FORT})
        self.assertEqual(reponse["Location"], "/comptes/enrolement/")
        client.get("/comptes/enrolement/")
        from .outils import code_totp

        appareil = TOTPDevice.objects.get(user=user)
        client.post("/comptes/enrolement/", {"jeton": f"{code_totp(appareil):06d}"})
        self.assertEqual(client.get("/admin/").status_code, 200)


class ReinitialisationTests(TestCase):
    def test_commande_de_recuperation_controlee(self):
        user = creer_compte(email="perdu@nevarys.test", role=LOGISTIQUE)
        client = client_workshop()
        connecter(client, user)
        self.assertEqual(client.get("/").status_code, 200)
        call_command(
            "nevarys_reinitialiser_mfa",
            email="perdu@nevarys.test",
            motif="téléphone volé",
            operateur="A. Ngo",
            stdout=io.StringIO(),
        )
        self.assertFalse(TOTPDevice.objects.filter(user=user).exists())
        user.refresh_from_db()
        self.assertTrue(user.peut_enroler_mfa())
        self.assertEqual(client.get("/").status_code, 302)  # sessions fermées
        evenement = AuditEvent.objects.get(action="mfa_reinitialise")
        self.assertEqual(evenement.details["motif"], "téléphone volé")
        self.assertIn("A. Ngo", evenement.acteur_libelle)

    def test_action_d_administration_reservee_et_pas_sur_soi(self):
        direction = creer_compte(email="d@nevarys.test", role=DIRECTION)
        cible = creer_compte(email="c@nevarys.test", role=CATALOGUE)
        client = client_workshop()
        connecter(client, direction)
        client.post("/admin/accounts/user/", {"action": "reinitialiser_mfa", "_selected_action": [cible.pk]})
        self.assertFalse(TOTPDevice.objects.filter(user=cible).exists())
        client.post("/admin/accounts/user/", {"action": "reinitialiser_mfa", "_selected_action": [direction.pk]})
        self.assertTrue(TOTPDevice.objects.filter(user=direction).exists())

    def test_creation_de_compte_par_la_direction(self):
        direction = creer_compte(email="d@nevarys.test", role=DIRECTION)
        client = client_workshop()
        connecter(client, direction)
        reponse = client.post(
            "/admin/accounts/user/add/",
            {
                "email": "nouveau@nevarys.test",
                "first_name": "Léa",
                "last_name": "Mbarga",
                "password1": MDP_FORT,
                "password2": MDP_FORT,
                "groups": [Group.objects.get(name=LOGISTIQUE).pk],
            },
        )
        self.assertEqual(reponse.status_code, 302, getattr(reponse, "context", None) and reponse.context.get("errors"))
        nouveau = get_user_model().objects.get(email="nouveau@nevarys.test")
        self.assertTrue(nouveau.is_staff)
        self.assertFalse(nouveau.is_superuser)
        self.assertTrue(nouveau.peut_enroler_mfa())
        self.assertTrue(AuditEvent.objects.filter(action="compte_cree", cible_id=str(nouveau.pk)).exists())

    def test_la_direction_ne_peut_pas_se_donner_superutilisateur(self):
        direction = creer_compte(email="d@nevarys.test", role=DIRECTION)
        client = client_workshop()
        connecter(client, direction)
        page = client.get(f"/admin/accounts/user/{direction.pk}/change/").content.decode()
        self.assertNotIn('name="is_superuser"', page)
        self.assertNotIn('name="user_permissions"', page)


class RolesSynchronisationTests(TestCase):
    def test_groupes_alignes_sur_roles_py(self):
        synchroniser_roles()
        for nom, codes in ROLES.items():
            groupe = Group.objects.get(name=nom)
            self.assertEqual(groupe.permissions.count(), len(codes), nom)

    def test_codes_de_secours(self):
        user = creer_compte(role=CATALOGUE)
        codes = mfa.creer_codes_secours(user)
        self.assertEqual(len(set(codes)), 10)
        self.assertEqual(mfa.codes_restants(user), 10)
        mfa.creer_codes_secours(user)
        self.assertEqual(mfa.codes_restants(user), 10)
