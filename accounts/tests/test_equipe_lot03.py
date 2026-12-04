"""LOT 03 — Phase C : rôles, invitation, suspension, révocation, séparation des tâches, accès directs.

Tests positifs et négatifs par rôle (vertical), sur un compte d'autrui (horizontal), CSRF, session, exports.
Aucun mot de passe réel : comptes fictifs du domaine nevarys.test.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from accounts import equipe
from accounts.models import Invitation
from accounts.roles import (
    ADMINISTRATION,
    AFFILIE,
    CATALOGUE,
    CATALOGUE_STOCK,
    DIRECTION,
    FINANCE,
    LECTURE,
    LOGISTIQUE,
    NOMS,
    VENTES,
    a_acces_workshop,
    combinaison_refusee,
)
from accounts.tests.outils import MOT_DE_PASSE, client_workshop, connecter, creer_compte
from operations.models import AuditEvent, OutboxMessage

# Pages et droits attendus par rôle : (adresse, rôles autorisés). Toute autre combinaison doit donner 403.
PAGES = [
    ("/securite/", {DIRECTION, ADMINISTRATION}),
    ("/reglages/", {DIRECTION, ADMINISTRATION}),
    ("/commandes/", {DIRECTION, ADMINISTRATION, LOGISTIQUE, VENTES, FINANCE, LECTURE}),
    ("/stock/", {DIRECTION, ADMINISTRATION, LOGISTIQUE, VENTES, CATALOGUE_STOCK, LECTURE}),
    ("/reservations/", {DIRECTION, LOGISTIQUE, VENTES}),
    ("/finance/", {DIRECTION, FINANCE}),
    ("/catalogue/", {DIRECTION, CATALOGUE, CATALOGUE_STOCK}),
    ("/clients/", {DIRECTION, VENTES}),
    ("/reapprovisionnement/export/", {DIRECTION, LOGISTIQUE, CATALOGUE_STOCK}),
]


class Base(TestCase):
    def nav(self, role, email):
        user = creer_compte(email=email, role=role)
        nav = client_workshop()
        connecter(nav, user)
        return nav, user


class MatriceRolesTests(Base):
    def test_chaque_role_voit_ses_pages_et_rien_d_autre(self):
        for i, role in enumerate(NOMS):
            nav, _u = self.nav(role, f"r{i}@nevarys.test")
            for adresse, autorises in PAGES:
                code = nav.get(adresse).status_code
                if role in autorises:
                    self.assertIn(code, (200, 302), f"{role} devrait accéder à {adresse} ({code})")
                else:
                    self.assertEqual(code, 403, f"{role} ne doit pas accéder à {adresse} ({code})")

    def test_affilie_n_entre_jamais_dans_workshop_meme_staff(self):
        user = creer_compte(email="aff@nevarys.test", role=AFFILIE)
        self.assertFalse(a_acces_workshop(user))
        nav = client_workshop()
        connecter(nav, user)
        self.assertEqual(nav.get("/").status_code, 403)
        self.assertEqual(nav.get("/commandes/").status_code, 403)
        self.assertFalse(Group.objects.get(name=AFFILIE).permissions.exists())

    def test_lecture_seule_ne_peut_rien_modifier_par_acces_direct(self):
        from payments.tests.outils import catalogue, passer_commande

        nav, _u = self.nav(LECTURE, "lecture@nevarys.test")
        commande, _t = passer_commande(catalogue(stock=3)[0])
        reponse = nav.post(f"/commandes/{commande.reference}/", {"action": "preparer"})
        self.assertEqual(reponse.status_code, 403)
        reponse = nav.post(f"/commandes/{commande.reference}/", {"action": "annuler", "motif": "test lecture"})
        self.assertEqual(reponse.status_code, 403)
        commande.refresh_from_db()
        self.assertIsNone(commande.annulee_le)

    def test_combinaisons_interdites(self):
        self.assertIsNotNone(combinaison_refusee([FINANCE, LOGISTIQUE]))
        self.assertIsNotNone(combinaison_refusee([FINANCE, VENTES]))
        self.assertIsNotNone(combinaison_refusee([AFFILIE, CATALOGUE]))
        self.assertIsNone(combinaison_refusee([CATALOGUE, LOGISTIQUE]))

    def test_roles_historiques_inchanges_sauf_ajouts_livraison(self):
        from accounts.roles import ROLES

        catalogue = {c for _a, c in ROLES[CATALOGUE]}
        self.assertEqual(
            catalogue,
            {
                "acces_workshop",
                "gerer_catalogue",
                "publier_catalogue",
                "gerer_medias",
                "gerer_campagnes",
                "gerer_promotions",
                "gerer_contenus",
                "gerer_faq",
                "voir_agregats_crm",
            },
        )
        logistique = {c for _a, c in ROLES[LOGISTIQUE]}
        self.assertTrue({"traiter_expeditions", "ajuster_stock", "livrer_commandes"} <= logistique)
        self.assertNotIn("gerer_encaissements", logistique)


class InvitationTests(Base):
    def setUp(self):
        self.direction = creer_compte(email="dir@nevarys.test", role=DIRECTION)

    def test_invitation_complete_sans_jeton_en_clair_puis_acceptation_unique(self):
        invitation, jeton = equipe.inviter(acteur=self.direction, email="Nouvelle@Nevarys.test", roles=[VENTES])
        self.assertEqual(invitation.email, "nouvelle@nevarys.test")
        self.assertNotEqual(invitation.empreinte, jeton)
        message = OutboxMessage.objects.get(cle_dedup=f"invitation:{invitation.pk}")
        self.assertEqual(message.destinataire, "nouvelle@nevarys.test")
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.EQUIPE).exists())

        nav = client_workshop()
        page = nav.get(f"/comptes/invitation/{jeton}/")
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page["Referrer-Policy"], "no-referrer")
        reponse = nav.post(
            f"/comptes/invitation/{jeton}/",
            {"prenom": "Ada", "nom": "Test", "mot_de_passe": MOT_DE_PASSE, "confirmation": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 302)
        user = get_user_model().objects.get(email="nouvelle@nevarys.test")
        self.assertTrue(user.is_staff)
        self.assertEqual({g.name for g in user.groups.all()}, {VENTES})
        self.assertTrue(user.peut_enroler_mfa())
        # Usage unique
        self.assertEqual(nav.get(f"/comptes/invitation/{jeton}/").status_code, 404)

    def test_envoi_reel_efface_le_code_du_message(self):
        from django.core import mail

        from operations.outbox import traiter_file

        invitation, jeton = equipe.inviter(acteur=self.direction, email="x@nevarys.test", roles=[LECTURE])
        traiter_file()
        self.assertEqual(len(mail.outbox), 1)  # capture locale (backend de test), aucun SMTP
        self.assertIn(jeton, mail.outbox[0].body)
        message = OutboxMessage.objects.get(cle_dedup=f"invitation:{invitation.pk}")
        self.assertNotIn("code", message.contexte)

    def test_mot_de_passe_faible_et_jeton_expire_ou_revoque(self):
        _i, jeton = equipe.inviter(acteur=self.direction, email="y@nevarys.test", roles=[LECTURE])
        nav = client_workshop()
        reponse = nav.post(
            f"/comptes/invitation/{jeton}/",
            {"prenom": "Y", "nom": "", "mot_de_passe": "court", "confirmation": "court"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(email="y@nevarys.test").exists())
        invitation, jeton2 = equipe.inviter(acteur=self.direction, email="z@nevarys.test", roles=[LECTURE])
        Invitation.objects.filter(pk=invitation.pk).update(expire_le=timezone.now() - timedelta(minutes=1))
        self.assertEqual(nav.get(f"/comptes/invitation/{jeton2}/").status_code, 404)
        invitation3, jeton3 = equipe.inviter(acteur=self.direction, email="w@nevarys.test", roles=[LECTURE])
        equipe.revoquer_invitation(acteur=self.direction, invitation_id=invitation3.pk)
        self.assertEqual(nav.get(f"/comptes/invitation/{jeton3}/").status_code, 404)
        self.assertEqual(nav.get("/comptes/invitation/inconnu/").status_code, 404)

    def test_refus_compte_existant_role_sensible_et_combinaison(self):
        admin = creer_compte(email="admin@nevarys.test", role=ADMINISTRATION)
        with self.assertRaises(equipe.EquipeRefusee) as e:
            equipe.inviter(acteur=admin, email="n@nevarys.test", roles=[DIRECTION])
        self.assertEqual(e.exception.code, "sensible")
        with self.assertRaises(equipe.EquipeRefusee) as e:
            equipe.inviter(acteur=self.direction, email="n@nevarys.test", roles=[FINANCE, LOGISTIQUE])
        self.assertEqual(e.exception.code, "combinaison")
        with self.assertRaises(equipe.EquipeRefusee) as e:
            equipe.inviter(acteur=self.direction, email="admin@nevarys.test", roles=[LECTURE])
        self.assertEqual(e.exception.code, "existe")
        logisticien = creer_compte(email="log@nevarys.test", role=LOGISTIQUE)
        with self.assertRaises(equipe.EquipeRefusee) as e:
            equipe.inviter(acteur=logisticien, email="n@nevarys.test", roles=[LECTURE])
        self.assertEqual(e.exception.code, "permission")
        # L'administration invite sur les rôles non sensibles.
        equipe.inviter(acteur=admin, email="n@nevarys.test", roles=[CATALOGUE_STOCK])


class CycleDeVieTests(Base):
    def test_suspension_ferme_les_sessions_et_reactivation(self):
        nav_dir, direction = self.nav(DIRECTION, "d@nevarys.test")
        nav_vente, vendeur = self.nav(VENTES, "v@nevarys.test")
        self.assertEqual(nav_vente.get("/reservations/").status_code, 200)
        reponse = nav_dir.post(f"/securite/{vendeur.pk}/membre/", {"action": "suspendre", "motif": "Absence longue"})
        self.assertEqual(reponse.status_code, 302)
        vendeur.refresh_from_db()
        self.assertFalse(vendeur.is_active)
        self.assertEqual(nav_vente.get("/reservations/").status_code, 302)  # session fermée → connexion
        self.assertEqual(equipe.statut_membre(vendeur), "suspendu")
        equipe.reactiver(acteur=direction, cible_id=vendeur.pk, motif="Retour de congé")
        vendeur.refresh_from_db()
        self.assertTrue(vendeur.is_active)
        evt = AuditEvent.objects.filter(action=AuditEvent.Action.EQUIPE, details__operation="suspension").get()
        self.assertEqual(evt.details["avant"], {"actif": True})
        self.assertNotIn("password", str(evt.details))

    def test_revocation_conserve_le_compte_retire_roles_et_mfa(self):
        from django_otp.plugins.otp_totp.models import TOTPDevice

        direction = creer_compte(email="d@nevarys.test", role=DIRECTION)
        vendeur = creer_compte(email="v@nevarys.test", role=VENTES)
        equipe.revoquer(acteur=direction, cible_id=vendeur.pk, motif="Départ de l'entreprise")
        vendeur.refresh_from_db()
        self.assertFalse(vendeur.is_active)
        self.assertFalse(vendeur.groups.exists())
        self.assertFalse(TOTPDevice.objects.filter(user=vendeur).exists())
        self.assertEqual(equipe.statut_membre(vendeur), "revoque")
        with self.assertRaises(equipe.EquipeRefusee):
            equipe.reactiver(acteur=direction, cible_id=vendeur.pk, motif="Erreur de saisie")

    def test_jamais_sur_soi_derniere_direction_et_administration_limitee(self):
        direction = creer_compte(email="d@nevarys.test", role=DIRECTION)
        admin = creer_compte(email="a@nevarys.test", role=ADMINISTRATION)
        with self.assertRaises(equipe.EquipeRefusee) as e:
            equipe.suspendre(acteur=direction, cible_id=direction.pk, motif="essai sur moi")
        self.assertEqual(e.exception.code, "soi")
        with self.assertRaises(equipe.EquipeRefusee) as e:
            equipe.suspendre(acteur=admin, cible_id=direction.pk, motif="prise de contrôle")
        self.assertEqual(e.exception.code, "sensible")
        with self.assertRaises(equipe.EquipeRefusee) as e:
            equipe.modifier_roles(acteur=admin, cible_id=admin.pk, roles=[DIRECTION])
        self.assertEqual(e.exception.code, "soi")
        vendeur = creer_compte(email="v@nevarys.test", role=VENTES)
        with self.assertRaises(equipe.EquipeRefusee) as e:
            equipe.modifier_roles(acteur=admin, cible_id=vendeur.pk, roles=[VENTES, ADMINISTRATION])
        self.assertEqual(e.exception.code, "sensible")
        equipe.modifier_roles(acteur=admin, cible_id=vendeur.pk, roles=[VENTES, LECTURE])
        evt = AuditEvent.objects.filter(action=AuditEvent.Action.ROLES_MODIFIES).latest("cree_le")
        self.assertEqual(evt.details["avant"], [VENTES])
        self.assertEqual(sorted(evt.details["apres"]), sorted([LECTURE, VENTES]))
        # Dernière Direction active : protégée (même par une autre Direction, une fois seule).
        autre = creer_compte(email="d2@nevarys.test", role=DIRECTION)
        equipe.suspendre(acteur=autre, cible_id=direction.pk, motif="test dernière direction")
        with self.assertRaises(equipe.EquipeRefusee):
            equipe.modifier_roles(acteur=direction, cible_id=autre.pk, roles=[LECTURE])  # acteur inactif
        direction.refresh_from_db()
        self.assertFalse(direction.is_active)

    def test_reinitialisation_mfa_de_la_direction_refusee_a_l_administration(self):
        from django_otp.plugins.otp_totp.models import TOTPDevice

        nav_admin, _a = self.nav(ADMINISTRATION, "a@nevarys.test")
        direction = creer_compte(email="d@nevarys.test", role=DIRECTION)
        nav_admin.post(f"/securite/{direction.pk}/mfa/", {"motif": "Téléphone perdu"})
        self.assertTrue(TOTPDevice.objects.filter(user=direction).exists())

    def test_csrf_exige_sur_les_actions_d_equipe(self):
        nav = client_workshop()
        direction = creer_compte(email="d@nevarys.test", role=DIRECTION)
        vendeur = creer_compte(email="v@nevarys.test", role=VENTES)
        connecter(nav, direction)
        nav.handler.enforce_csrf_checks = True
        reponse = nav.post(f"/securite/{vendeur.pk}/membre/", {"action": "suspendre", "motif": "sans jeton csrf"})
        self.assertEqual(reponse.status_code, 403)
        vendeur.refresh_from_db()
        self.assertTrue(vendeur.is_active)

    def test_horizontal_un_membre_sans_droit_ne_touche_pas_un_autre_compte(self):
        nav, _u = self.nav(FINANCE, "f@nevarys.test")
        vendeur = creer_compte(email="v@nevarys.test", role=VENTES)
        self.assertEqual(
            nav.post(f"/securite/{vendeur.pk}/membre/", {"action": "revoquer", "motif": "tentative"}).status_code, 403
        )
        self.assertEqual(
            nav.post("/securite/inviter/", {"email": "h@nevarys.test", "roles": [FINANCE]}).status_code, 403
        )
        vendeur.refresh_from_db()
        self.assertTrue(vendeur.is_active)


class CorrectionsRevueSecurite(TestCase):
    """Revue d'agent LOT 03 (I-2, I-3, I-4, M-1) : tests de non-régression."""

    def setUp(self):
        from accounts.roles import DIRECTION, FINANCE

        self.d1 = creer_compte(email="rd1@nevarys.test", role=DIRECTION)
        self.d2 = creer_compte(email="rd2@nevarys.test", role=DIRECTION)
        self.FINANCE = FINANCE

    def test_invitation_revoquee_avec_son_auteur(self):
        from accounts import equipe
        from accounts.roles import DIRECTION

        _inv, jeton = equipe.inviter(acteur=self.d1, email="depart@nevarys.test", roles=[DIRECTION])
        equipe.suspendre(acteur=self.d2, cible_id=self.d1.pk, motif="Départ de l'entreprise")
        with self.assertRaises(equipe.EquipeRefusee):
            equipe.accepter_invitation(jeton=jeton, prenom="X", nom="Y", mot_de_passe="Tr3s-l0ng-mot-de-passe!")

    def test_jeton_d_invitation_masque_dans_les_journaux(self):
        from core.journal_gunicorn import masquer

        self.assertEqual(masquer("/comptes/invitation/abcDEF123_-/"), "/comptes/invitation/***/")

    def test_affichage_d_invitation_ne_deconnecte_pas(self):
        nav = client_workshop()
        connecter(nav, self.d1)
        nav.get("/comptes/invitation/jeton-inexistant/")
        self.assertEqual(nav.get("/").status_code, 200)

    def test_admin_ne_modifie_plus_roles_ni_activation(self):
        nav = client_workshop()
        connecter(nav, self.d1)
        page = nav.get(f"/admin/accounts/user/{self.d2.pk}/change/").content.decode()
        self.assertNotIn('name="groups"', page)
        self.assertNotIn('name="is_active"', page)


class ConcurrenceDirection(TransactionTestCase):
    def test_deux_directions_se_suspendent_en_meme_temps_une_seule_reussit(self):
        from accounts.roles import DIRECTION
        from reservations.tests.test_concurrence import sans_interblocage, simultanement

        a = creer_compte(email="ca@nevarys.test", role=DIRECTION)
        b = creer_compte(email="cb@nevarys.test", role=DIRECTION)
        sorties = simultanement(
            lambda: equipe.suspendre(acteur=a, cible_id=b.pk, motif="Test de concurrence"),
            lambda: equipe.suspendre(acteur=b, cible_id=a.pk, motif="Test de concurrence"),
        )
        sans_interblocage(sorties)
        actifs = get_user_model().objects.filter(is_active=True, groups__name=DIRECTION).count()
        self.assertEqual(actifs, 1)
