"""E02 V02 §9 : passkeys sous concurrence, sur PostgreSQL (requêtes réellement simultanées)."""

import threading
from unittest.mock import patch

from django.contrib.sessions.backends.base import UpdateError
from django.contrib.sessions.backends.db import SessionStore
from django.db import connection
from django.test import RequestFactory, TransactionTestCase, override_settings

from accounts import passkeys
from accounts.models import CredentialPasskey

from .outils import client_workshop
from .test_passkeys import PAGE, VERIF, Authentificateur, Socle


def en_parallele(actions):
    resultats, erreurs = [None] * len(actions), []

    def travail(i):
        try:
            resultats[i] = actions[i]()
        except Exception as exc:  # noqa: BLE001 — remontée au fil principal
            erreurs.append(repr(exc))
        finally:
            connection.close()

    fils = [threading.Thread(target=travail, args=(i,)) for i in range(len(actions))]
    for f in fils:
        f.start()
    for f in fils:
        f.join(timeout=90)
    return resultats, erreurs


def au_meme_instant(fonction, nombre):
    """Retient les appels jusqu'à ce que tous soient arrivés : leurs sessions sont alors déjà chargées."""
    barriere = threading.Barrier(nombre)

    def enveloppe(*args, **kwargs):
        barriere.wait(timeout=30)
        return fonction(*args, **kwargs)

    return enveloppe


@override_settings(NEVARYS_PASSKEY_OBLIGATOIRE=True)
class PasskeysSimultanees(TransactionTestCase):
    options = Socle.options
    enroler = Socle.enroler
    mot_de_passe = Socle.mot_de_passe
    entrer = Socle.entrer
    compte_avec_passkey = Socle.compte_avec_passkey

    def copie(self, client):
        autre = client_workshop()
        for nom, morceau in client.cookies.items():
            autre.cookies[nom] = morceau.value
        return autre

    def test_une_reponse_signee_ne_sert_qu_une_fois_meme_simultanement(self):
        user, cle, _c = self.compte_avec_passkey()  # compteur 0 : cas des passkeys synchronisées
        client = self.mot_de_passe(user)
        reponse = cle.signer(self.options(client, VERIF))
        jumeaux = [self.copie(client), self.copie(client)]
        with patch.object(passkeys, "_reprendre", au_meme_instant(passkeys._reprendre, 2)):
            resultats, erreurs = en_parallele(
                [lambda c=c: c.post(VERIF, {"passkey": reponse}).headers.get("Location") for c in jumeaux]
            )
        self.assertEqual(erreurs, [])
        self.assertEqual(resultats.count("/"), 1, resultats)

    def test_revocations_simultanees_gardent_une_passkey(self):
        user, cle, client = self.compte_avec_passkey()
        self.enroler(client, Authentificateur(b"cle-de-test-0002"), nom="Secours")
        ids = list(CredentialPasskey.objects.filter(user=user).values_list("pk", flat=True))
        self.assertEqual(len(ids), 2)

        def revoquer(identifiant):
            try:
                passkeys.revoquer(user, identifiant)
                return "revoquee"
            except passkeys.PasskeyRefusee as refus:
                return refus.code

        resultats, erreurs = en_parallele([lambda i=i: revoquer(i) for i in ids])
        self.assertEqual(erreurs, [])
        self.assertEqual(sorted(resultats), ["derniere", "revoquee"])
        self.assertEqual(CredentialPasskey.objects.filter(user=user).count(), 1)

    def test_enrolements_simultanes_respectent_le_plafond(self):
        user, cle, premier = self.compte_avec_passkey()
        second = self.entrer(user, cle)  # second poste du même compte, avec sa propre session
        envois = []
        for n, poste in enumerate((premier, second), start=2):
            cle = Authentificateur(f"cle-de-test-000{n}".encode())
            corps = {"passkey": cle.creer(self.options(poste, PAGE)), "nom": f"Poste {n}"}
            envois.append(lambda p=poste, c=corps: p.post(PAGE, c).status_code)
        with patch.object(passkeys, "MAX_PAR_COMPTE", 2):
            _resultats, erreurs = en_parallele(envois)
        self.assertEqual(erreurs, [])
        self.assertEqual(CredentialPasskey.objects.filter(user=user).count(), 2)


@override_settings(NEVARYS_PASSKEY_OBLIGATOIRE=True)
class SessionFermeeEntreTemps(TransactionTestCase):
    def test_ceremonie_refusee_si_la_session_a_ete_fermee(self):
        """Déconnexion dans un autre onglet pendant la cérémonie : refus explicite, aucune session recréée."""
        session = SessionStore()
        session[passkeys.CLE_CEREMONIE] = {"operation": "verification", "compte": 1, "le": 0, "etat": {}}
        session.create()
        requete = RequestFactory().post("/")
        requete.session = SessionStore(session.session_key)
        requete.session.get(passkeys.CLE_CEREMONIE)  # chargée par la requête en cours
        SessionStore(session.session_key).delete()  # fermeture concurrente
        with self.assertRaises(passkeys.PasskeyRefusee) as refus:
            passkeys._reprendre(requete, "verification")
        self.assertEqual(refus.exception.code, "defi")
        self.assertFalse(SessionStore().exists(session.session_key))

    def test_fermeture_entre_la_relecture_et_l_ecriture(self):
        session = SessionStore()
        session[passkeys.CLE_CEREMONIE] = {"operation": "verification", "compte": 1, "le": 0, "etat": {}}
        session.create()
        requete = RequestFactory().post("/")
        requete.session = SessionStore(session.session_key)
        with patch.object(requete.session, "save", side_effect=UpdateError):
            with self.assertRaises(passkeys.PasskeyRefusee) as refus:
                passkeys._reprendre(requete, "verification")
        self.assertEqual(refus.exception.code, "defi")
