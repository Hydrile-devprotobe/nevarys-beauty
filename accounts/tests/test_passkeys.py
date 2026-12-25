"""E02-B : passkeys WORKSHOP. Authentificateur logiciel : vraies clés ES256 et vraies signatures, sans navigateur."""

import json
import time
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from django.contrib.auth.models import Group
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice
from fido2.cose import ES256
from fido2.utils import sha256, websafe_encode
from fido2.webauthn import AttestationObject, AttestedCredentialData, AuthenticatorData, CollectedClientData

from accounts import equipe, mfa, passkeys
from accounts.models import CredentialPasskey, LienComptePersonne, PersonneEquipe, StatutLien
from accounts.roles import CATALOGUE, DIRECTION, FINANCE
from operations.models import AuditEvent

from .outils import MOT_DE_PASSE, WORKSHOP, autoriser_reutilisation, client_workshop, code_totp, connecter, creer_compte

F = AuthenticatorData.FLAG
PAGE, VERIF = "/comptes/passkeys/", "/comptes/verification/"


class Authentificateur:
    def __init__(self, identifiant=b"cle-de-test-0001", compteur=0):
        self.cle = ec.generate_private_key(ec.SECP256R1())
        self.id, self.compteur = identifiant, compteur

    def _client(self, type_, defi, origine, **extra):
        return CollectedClientData.create(type=type_, challenge=defi, origin=origine, **extra)

    def _reponse(self, response):
        i = websafe_encode(self.id)
        return json.dumps(
            {"id": i, "rawId": i, "type": "public-key", "clientExtensionResults": {}, "response": response}
        )

    def creer(self, options, origine=f"http://{WORKSHOP}", rp=WORKSHOP, drapeaux=F.UP | F.UV, **extra):
        donnees = AttestedCredentialData.create(b"\0" * 16, self.id, ES256.from_cryptography_key(self.cle.public_key()))
        auth = AuthenticatorData.create(sha256(rp.encode()), drapeaux | F.AT, self.compteur, donnees)
        return self._reponse(
            {
                "clientDataJSON": websafe_encode(
                    self._client("webauthn.create", options["challenge"], origine, **extra)
                ),
                "attestationObject": websafe_encode(AttestationObject.create("none", auth, {})),
            }
        )

    def signer(self, options, origine=f"http://{WORKSHOP}", rp=WORKSHOP, drapeaux=F.UP | F.UV, cle=None, **extra):
        auth = AuthenticatorData.create(sha256(rp.encode()), drapeaux, self.compteur)
        client = self._client("webauthn.get", options["challenge"], origine, **extra)
        signature = (cle or self.cle).sign(auth + client.hash, ec.ECDSA(hashes.SHA256()))
        return self._reponse(
            {
                "clientDataJSON": websafe_encode(client),
                "authenticatorData": websafe_encode(auth),
                "signature": websafe_encode(signature),
            }
        )


@override_settings(NEVARYS_PASSKEY_OBLIGATOIRE=True)
class Socle(TestCase):
    def options(self, client, chemin):
        reponse = client.get(chemin)
        self.assertEqual(reponse.status_code, 200, reponse.headers.get("Location"))
        return json.loads(reponse.context["options"])

    def enroler(self, client, cle, nom="Bureau", **k):
        options = self.options(client, PAGE)
        return client.post(PAGE, {"passkey": cle.creer(options, **k), "nom": nom}, follow=True)

    def mot_de_passe(self, user):
        client = client_workshop()
        client.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE})
        return client

    def entrer(self, user, cle):
        client = self.mot_de_passe(user)
        reponse = client.post(VERIF, {"passkey": cle.signer(self.options(client, VERIF))})
        self.assertEqual(reponse.headers.get("Location"), "/")
        return client

    def compte_avec_passkey(self, role=DIRECTION, email="direction@nevarys.test", identifiant=b"cle-de-test-0001"):
        user, cle, client = creer_compte(email, role), Authentificateur(identifiant), client_workshop()
        connecter(client, user)
        self.enroler(client, cle)
        return user, cle, client


class ExigenceTests(Socle):
    def test_direction_et_finance_bloquees_sans_passkey_puis_admises(self):
        for i, role in enumerate((DIRECTION, FINANCE)):
            with self.subTest(role=role):
                user, client = creer_compte(f"r{i}@nevarys.test", role), client_workshop()
                connecter(client, user)
                for chemin in ("/", "/admin/", "/comptes/mfa/"):
                    self.assertRedirects(client.get(chemin), PAGE, fetch_redirect_response=False)
                self.assertEqual(client.post("/deconnexion-inconnue/").headers["Location"], PAGE)
                self.enroler(client, Authentificateur(f"cle-role-{i}-000000".encode()))
                self.assertEqual(client.get("/").status_code, 200)

    def test_autres_roles_totp_suffisant_et_passkey_facultative(self):
        user, client = creer_compte("cat@nevarys.test", CATALOGUE), client_workshop()
        connecter(client, user)
        self.assertEqual(client.get("/").status_code, 200)
        cle = Authentificateur()
        self.enroler(client, cle)
        self.entrer(user, cle)
        autre = client_workshop()
        connecter(autre, user)  # TOTP de repli
        self.assertEqual(autre.get("/").status_code, 200)

    def test_code_totp_seul_refuse_des_qu_une_passkey_existe(self):
        user, _cle, _c = self.compte_avec_passkey()
        client = self.mot_de_passe(user)
        appareil = TOTPDevice.objects.get(user=user)
        autoriser_reutilisation(appareil)
        reponse = client.post(VERIF, {"jeton": f"{code_totp(appareil):06d}"})
        self.assertContains(reponse, "exige votre passkey")
        self.assertRedirects(client.get("/"), VERIF, fetch_redirect_response=False)

    def test_role_sensible_recu_en_cours_de_session_totp(self):
        user, client = creer_compte("promu@nevarys.test", CATALOGUE), client_workshop()
        connecter(client, user)
        cle = Authentificateur()
        self.enroler(client, cle)
        totp = client_workshop()
        connecter(totp, user)
        user.groups.add(Group.objects.get(name=FINANCE))
        self.assertRedirects(totp.get("/"), VERIF, fetch_redirect_response=False)
        self.assertRedirects(totp.get(PAGE), VERIF, fetch_redirect_response=False)  # n'ajoute pas de passkey
        reponse = totp.post(VERIF, {"passkey": cle.signer(self.options(totp, VERIF))})
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(totp.get("/").status_code, 200)

    @override_settings(NEVARYS_PASSKEY_OBLIGATOIRE=False)
    def test_retour_arriere_exigence_levee_table_vide(self):
        user, client = creer_compte(role=DIRECTION), client_workshop()
        connecter(client, user)
        self.assertEqual(client.get("/").status_code, 200)
        self.assertFalse(CredentialPasskey.objects.exists())


class CeremonieTests(Socle):
    def test_enrolement_ne_conserve_que_la_cle_publique(self):
        user, cle, _c = self.compte_avec_passkey()
        passkey = CredentialPasskey.objects.get(user=user)
        self.assertEqual(passkey.name, "Bureau")
        privee = cle.cle.private_numbers().private_value.to_bytes(32, "big")
        self.assertNotIn(privee, bytes(passkey.donnees))
        self.assertTrue(AuditEvent.objects.filter(action="mfa_active", details__moyen="passkey").exists())

    def test_enrolements_non_conformes_refuses(self):
        user, client = creer_compte(role=DIRECTION), client_workshop()
        connecter(client, user)
        cas = {
            "origine": {"origine": "http://faux.localhost"},
            "origine sosie": {"origine": f"http://{WORKSHOP}.exemple.test"},
            "domaine": {"rp": "faux.localhost"},
            "sans vérification de l'utilisateur": {"drapeaux": F.UP},
            "cadre tiers": {"cross_origin": True},
        }
        for nom, k in cas.items():
            with self.subTest(nom):
                self.enroler(client, Authentificateur(), **k)
                self.assertFalse(CredentialPasskey.objects.exists())

    def test_reponses_illisibles_refusees_sans_erreur_500(self):
        user, client = creer_compte(role=DIRECTION), client_workshop()
        connecter(client, user)
        for charge in ("", "x", "[]", "{}", '{"id":"a","rawId":"a"}', "[" * 5000, '{"a":"' + "x" * 30000 + '"}'):
            with self.subTest(charge[:12]):
                client.get(PAGE)
                self.assertEqual(client.post(PAGE, {"passkey": charge}).status_code, 302)
        self.assertFalse(CredentialPasskey.objects.exists())

    def test_verifications_non_conformes_refusees(self):
        user, cle, _c = self.compte_avec_passkey()
        cas = {
            "origine": {"origine": "http://faux.localhost"},
            "domaine": {"rp": "faux.localhost"},
            "sans vérification de l'utilisateur": {"drapeaux": F.UP},
            "autre clé privée": {"cle": ec.generate_private_key(ec.SECP256R1())},
            "cadre tiers": {"cross_origin": True},
        }
        for nom, k in cas.items():
            with self.subTest(nom):
                client = self.mot_de_passe(user)
                client.post(VERIF, {"passkey": cle.signer(self.options(client, VERIF), **k)})
                self.assertRedirects(client.get("/"), VERIF, fetch_redirect_response=False)
        self.entrer(user, cle)

    def test_defi_a_usage_unique_lie_a_la_session_et_expirant(self):
        user, cle, _c = self.compte_avec_passkey()
        client = self.mot_de_passe(user)
        reponse = cle.signer(self.options(client, VERIF))
        voleur = self.mot_de_passe(user)
        self.options(voleur, VERIF)
        voleur.post(VERIF, {"passkey": reponse})
        self.assertRedirects(voleur.get("/"), VERIF, fetch_redirect_response=False)
        self.assertEqual(client.post(VERIF, {"passkey": reponse}).headers["Location"], "/")
        rejeu = self.mot_de_passe(user)
        rejeu.post(VERIF, {"passkey": reponse})
        self.assertRedirects(rejeu.get("/"), VERIF, fetch_redirect_response=False)
        tardif = self.mot_de_passe(user)
        reponse = cle.signer(self.options(tardif, VERIF))
        session = tardif.session
        ceremonie = session[passkeys.CLE_CEREMONIE]
        session[passkeys.CLE_CEREMONIE] = {**ceremonie, "le": int(time.time()) - passkeys.DUREE_CEREMONIE - 5}
        session.save()
        tardif.post(VERIF, {"passkey": reponse})
        self.assertRedirects(tardif.get("/"), VERIF, fetch_redirect_response=False)

    def test_passkey_d_un_autre_compte_refusee(self):
        self.compte_avec_passkey()
        _u, cle, _c = self.compte_avec_passkey(FINANCE, "finance@nevarys.test", b"cle-de-test-0002")
        client = self.mot_de_passe(CredentialPasskey.objects.order_by("pk").first().user)
        client.post(VERIF, {"passkey": cle.signer(self.options(client, VERIF))})
        self.assertRedirects(client.get("/"), VERIF, fetch_redirect_response=False)

    def test_compteur_qui_recule_refuse_et_journalise(self):
        user, cle, _c = self.compte_avec_passkey()
        cle.compteur = 5
        self.entrer(user, cle)
        for compteur in (5, 4, 0):
            cle.compteur = compteur
            client = self.mot_de_passe(user)
            client.post(VERIF, {"passkey": cle.signer(self.options(client, VERIF))})
            self.assertRedirects(client.get("/"), VERIF, fetch_redirect_response=False)
        self.assertEqual(AuditEvent.objects.filter(details__operation="passkey_compteur_suspect").count(), 3)
        cle.compteur = 6
        self.entrer(user, cle)

    def test_cle_de_session_renouvelee(self):
        user, cle, _c = self.compte_avec_passkey()
        client = self.mot_de_passe(user)
        options = self.options(client, VERIF)
        avant = client.session.session_key
        client.post(VERIF, {"passkey": cle.signer(options)})
        self.assertNotEqual(client.session.session_key, avant)


class RevocationTests(Socle):
    def test_derniere_passkey_protegee_puis_revocation_effective(self):
        user, cle, client = self.compte_avec_passkey()
        premiere = CredentialPasskey.objects.get(user=user)
        client.post(PAGE, {"action": "revoquer", "id": premiere.pk})
        self.assertTrue(CredentialPasskey.objects.filter(pk=premiere.pk).exists())
        ouverte = self.entrer(user, cle)
        self.assertEqual(ouverte.get("/").status_code, 200)
        self.enroler(client, Authentificateur(b"cle-de-test-0009"), "Clé de secours")
        client.post(PAGE, {"action": "revoquer", "id": premiere.pk})
        self.assertFalse(CredentialPasskey.objects.filter(pk=premiere.pk).exists())
        self.assertEqual(client.get("/").status_code, 200)
        self.assertRedirects(ouverte.get("/"), VERIF, fetch_redirect_response=False)  # session de la clé révoquée
        self.assertTrue(AuditEvent.objects.filter(details__operation="passkey_revoquee").exists())

    def test_revocation_entre_le_defi_et_la_reponse(self):
        user, cle, client = self.compte_avec_passkey()
        self.enroler(client, Authentificateur(b"cle-de-test-0002"), nom="Secours")
        attente = self.mot_de_passe(user)
        reponse = cle.signer(self.options(attente, VERIF))  # signée avec la première clé
        passkeys.revoquer(user, passkeys.de(user).order_by("pk").first().pk)
        attente.post(VERIF, {"passkey": reponse})
        self.assertRedirects(attente.get("/"), VERIF, fetch_redirect_response=False)

    def test_passkey_d_autrui_intouchable(self):
        autre, _cle, _c = self.compte_avec_passkey()
        _u, _cle, client = self.compte_avec_passkey(FINANCE, "finance@nevarys.test", b"cle-de-test-0002")
        for identifiant in (CredentialPasskey.objects.get(user=autre).pk, "x", ""):
            client.post(PAGE, {"action": "revoquer", "id": identifiant})
        self.assertEqual(passkeys.de(autre).count(), 1)

    def test_modification_exige_une_preuve_recente(self):
        user, _cle, client = self.compte_avec_passkey()
        session = client.session
        session[passkeys.CLE_PREUVE] = int(time.time()) - passkeys.DUREE_PREUVE - 5
        session.save()
        self.assertEqual(client.get(PAGE).context["options"], "")
        client.post(PAGE, {"passkey": "{}"})
        client.post(PAGE, {"action": "revoquer", "id": passkeys.de(user).get().pk})
        self.assertEqual(passkeys.de(user).count(), 1)

    def test_doublon_et_plafond(self):
        user, cle, client = self.compte_avec_passkey()
        self.enroler(client, cle)
        self.assertEqual(passkeys.de(user).count(), 1)
        for i in range(12):
            self.enroler(client, Authentificateur(f"cle-serie-{i:04d}-xx".encode()))
        self.assertEqual(passkeys.de(user).count(), passkeys.MAX_PAR_COMPTE)


class RecuperationTests(Socle):
    def test_passkey_perdue_code_de_secours_limite_a_l_enrolement(self):
        user, _cle, _c = self.compte_avec_passkey()
        code = mfa.creer_codes_secours(user)[0]
        client = self.mot_de_passe(user)
        client.post(VERIF, {"jeton": code})
        self.assertRedirects(client.get("/"), PAGE, fetch_redirect_response=False)
        self.enroler(client, Authentificateur(b"cle-de-test-0010"))
        self.assertEqual(client.get("/").status_code, 200)
        client = self.mot_de_passe(user)
        client.post(VERIF, {"jeton": code})  # usage unique
        self.assertRedirects(client.get("/"), VERIF, fetch_redirect_response=False)

    def demander(self, acteur, cible):
        return equipe.recuperer_acces(acteur=acteur, cible_id=cible.pk, motif="appareil perdu")

    def trio(self):
        cible = self.compte_avec_passkey()[0]
        return cible, creer_compte("b@nevarys.test", DIRECTION), creer_compte("c@nevarys.test", DIRECTION)

    def test_deux_personnes_distinctes(self):
        cible, b, c = self.trio()
        self.assertFalse(self.demander(b, cible))
        self.assertEqual((passkeys.de(cible).count(), mfa.a_mfa_actif(cible)), (1, True))  # rien n'a changé
        with self.assertRaises(equipe.EquipeRefusee) as refus:
            self.demander(b, cible)
        self.assertEqual(refus.exception.code, "deux_personnes")
        with self.assertRaises(equipe.EquipeRefusee):
            self.demander(cible, cible)
        self.assertTrue(self.demander(c, cible))
        cible.refresh_from_db()
        self.assertEqual((passkeys.de(cible).count(), mfa.a_mfa_actif(cible)), (0, False))
        self.assertTrue(cible.peut_enroler_mfa())
        self.assertFalse(StaticDevice.objects.filter(user=cible).exists())
        self.assertFalse(self.demander(c, cible))  # une nouvelle demande repart de zéro

    def test_recuperation_ferme_les_sessions_ouvertes(self):
        cible, cle, ouverte = self.compte_avec_passkey()
        b, c = creer_compte("b@nevarys.test", DIRECTION), creer_compte("c@nevarys.test", DIRECTION)
        self.assertEqual(ouverte.get("/").status_code, 200)
        self.demander(b, cible)
        self.assertEqual(ouverte.get("/").status_code, 200)  # une seule personne : rien ne change
        self.assertTrue(self.demander(c, cible))
        self.assertEqual(ouverte.get("/").status_code, 302)
        self.assertIn("/comptes/connexion/", ouverte.get("/").headers["Location"])

    def test_suspension_pendant_la_ceremonie(self):
        cible, cle, ouverte = self.compte_avec_passkey()
        attente = self.mot_de_passe(cible)
        reponse = cle.signer(self.options(attente, VERIF))
        equipe.suspendre(acteur=creer_compte("b@nevarys.test", DIRECTION), cible_id=cible.pk, motif="départ fictif")
        attente.post(VERIF, {"passkey": reponse})
        for poste in (attente, ouverte):
            self.assertIn("/comptes/connexion/", poste.get("/").headers["Location"])

    def test_deux_comptes_d_une_meme_personne_refuses(self):
        cible, b, c = self.trio()
        personne = PersonneEquipe.objects.create(libelle="B", cree_par=b)
        tiers = creer_compte("tiers@nevarys.test", DIRECTION)
        for compte in (b, c):
            LienComptePersonne.objects.create(
                compte=compte,
                personne=personne,
                statut=StatutLien.APPROUVE,
                propose_par=cible,
                decide_par=tiers,
                decide_le=timezone.now(),
            )
        self.demander(b, cible)
        with self.assertRaises(equipe.EquipeRefusee) as refus:
            self.demander(c, cible)
        self.assertEqual(refus.exception.code, "deux_personnes")

    def test_une_seule_personne_ne_contourne_pas_la_regle_en_changeant_les_roles(self):
        cible, b, _c = self.trio()
        equipe.modifier_roles(acteur=b, cible_id=cible.pk, roles=[CATALOGUE])
        self.assertFalse(self.demander(b, cible))  # rôle retiré : la seconde personne reste exigée
        equipe.revoquer(acteur=b, cible_id=cible.pk, motif="départ fictif")
        cible.refresh_from_db()
        self.assertFalse(cible.peut_enroler_mfa())  # la révocation n'ouvre aucune fenêtre d'enrôlement
        equipe.modifier_roles(acteur=b, cible_id=cible.pk, roles=[CATALOGUE])
        equipe.reactiver(acteur=b, cible_id=cible.pk, motif="retour fictif")
        self.assertFalse(self.demander(b, cible))
        cible.refresh_from_db()
        self.assertFalse(cible.peut_enroler_mfa())

    def test_demande_caduque(self):
        cible, b, c = self.trio()
        self.demander(b, cible)
        AuditEvent.objects.create(action=AuditEvent.Action.CONNEXION, acteur=cible)  # le titulaire se connecte
        self.assertFalse(self.demander(c, cible))
        c.is_active = False
        c.save(update_fields=["is_active"])  # le premier demandeur n'est plus habilité
        self.assertFalse(self.demander(b, cible))
        self.assertEqual(passkeys.de(cible).count(), 1)

    def test_demande_expiree(self):
        cible, b, c = self.trio()
        self.demander(b, cible)
        with patch.object(equipe, "DUREE_RECUPERATION", timedelta(0)):
            self.assertFalse(self.demander(c, cible))

    def test_interface_administration_et_ligne_de_commande(self):
        cible, b, _c = self.trio()
        client = client_workshop()
        connecter(client, b)
        self.enroler(client, Authentificateur(b"cle-de-test-0011"))
        client.post("/admin/accounts/user/", {"action": "reinitialiser_mfa", "_selected_action": [cible.pk]})
        self.assertTrue(mfa.a_mfa_actif(cible))
        page = client.post(f"/securite/{cible.pk}/mfa/", {"motif": "appareil perdu"}, follow=True)
        self.assertContains(page, "une autre personne habilitée")
        self.assertContains(page, "demandée par b@nevarys.test")
        commande = ["nevarys_reinitialiser_mfa", "--email", cible.email, "--motif", "perte", "--operateur", "Awa"]
        for suite in ([], ["--second-operateur", " awa "]):
            with self.assertRaises(CommandError):
                call_command(*commande, *suite, stdout=StringIO())
        call_command(*commande, "--second-operateur", "Bih", stdout=StringIO())
        self.assertFalse(mfa.a_mfa_actif(cible))
