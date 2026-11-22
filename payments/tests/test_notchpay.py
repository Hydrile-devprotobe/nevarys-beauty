"""Adaptateur Notch Pay sur réponses enregistrées (format de la documentation)."""

import hashlib
import hmac
import io
import json
import urllib.error
from unittest import mock

from django.test import TestCase, override_settings

from payments.fournisseurs.base import ANNULE, EN_ATTENTE, REUSSI, ErreurDefinitive, ErreurIncertaine, NonSupporte
from payments.fournisseurs.notchpay import NotchPay

from .outils import catalogue, passer_commande

CLES = {
    "NOTCHPAY_PUBLIC_KEY": "pk_test_exemple",
    "NOTCHPAY_PRIVATE_KEY": "sk_test_exemple",
    "NOTCHPAY_HASH_KEY": "hsk_test_exemple",
}


class Reponse(io.BytesIO):
    def __init__(self, statut, corps):
        super().__init__(json.dumps(corps).encode())
        self.status = statut

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def erreur_http(code, corps):
    return urllib.error.HTTPError("https://api.notchpay.co", code, "x", {}, io.BytesIO(json.dumps(corps).encode()))


@override_settings(**CLES)
class NotchPayTests(TestCase):
    def setUp(self):
        marche, _z, _v = catalogue(stock=2)
        self.commande, self.tentative = passer_commande(marche, operateur="orange", initier=False)

    def test_initialisation_page_hebergee(self):
        reponse = Reponse(
            201,
            {
                "status": "Accepted",
                "code": 201,
                "transaction": {"id": "pay_1", "reference": self.tentative.reference_marchande, "status": "pending"},
                "authorization_url": "https://pay.notchpay.co/pay_1",
            },
        )
        with mock.patch("urllib.request.urlopen", return_value=reponse) as appel:
            resultat = NotchPay().initier(self.tentative, self.commande, "https://boutique.test/commande/retour/")
        requete = appel.call_args.args[0]
        corps = json.loads(requete.data)
        self.assertEqual(requete.full_url, "https://api.notchpay.co/payments")
        self.assertEqual(requete.get_header("Authorization"), "pk_test_exemple")
        self.assertIsNone(requete.get_header("X-grant"))
        self.assertEqual(
            (corps["amount"], corps["currency"], corps["locked_channel"], corps["locked_country"]),
            (16000, "XAF", "cm.orange", "CM"),
        )
        self.assertEqual(corps["reference"], self.tentative.reference_marchande)
        self.assertNotIn("phone", corps)  # le portefeuille débité est saisi chez le prestataire
        self.assertEqual(
            (resultat.reference_fournisseur, resultat.url_paiement), ("pay_1", "https://pay.notchpay.co/pay_1")
        )

    def test_reference_deja_creee_409_puis_lecture(self):
        lecture = Reponse(
            202,
            {"transaction": {"id": "pay_1", "reference": "x", "status": "pending", "amount": 16000, "currency": "XAF"}},
        )
        with mock.patch("urllib.request.urlopen", side_effect=[erreur_http(409, {"message": "exists"}), lecture]):
            resultat = NotchPay().initier(self.tentative, self.commande, "https://x/")
        self.assertEqual(
            (resultat.reference_fournisseur, resultat.url_paiement, resultat.statut), ("pay_1", "", EN_ATTENTE)
        )

    def test_delai_depasse_et_5xx_incertains_4xx_definitif(self):
        for effet, attendu in (
            (TimeoutError(), ErreurIncertaine),
            (erreur_http(503, {}), ErreurIncertaine),
            (erreur_http(429, {}), ErreurIncertaine),
            (erreur_http(422, {"message": "x"}), ErreurDefinitive),
        ):
            with (
                self.subTest(effet=effet),
                mock.patch("urllib.request.urlopen", side_effect=effet),
                self.assertRaises(attendu),
            ):
                NotchPay().initier(self.tentative, self.commande, "https://x/")

    def test_consultation_par_reference_marchande_et_statuts(self):
        for brut, normalise in (("complete", REUSSI), ("processing", EN_ATTENTE), ("canceled", ANNULE)):
            reponse = Reponse(
                202,
                {
                    "transaction": {
                        "id": "pay_1",
                        "reference": self.tentative.reference_marchande,
                        "status": brut,
                        "amount": 16000,
                        "currency": "XAF",
                    }
                },
            )
            with self.subTest(brut=brut), mock.patch("urllib.request.urlopen", return_value=reponse) as appel:
                statut = NotchPay().consulter(self.tentative)
                self.assertEqual((statut.statut, statut.montant, statut.devise), (normalise, 16000, "XAF"))
                self.assertTrue(
                    appel.call_args.args[0].full_url.endswith(f"/payments/{self.tentative.reference_marchande}")
                )
        with mock.patch("urllib.request.urlopen", side_effect=erreur_http(404, {"message": "Payment Not Found"})):
            self.assertTrue(NotchPay().consulter(self.tentative).introuvable)
        with (
            mock.patch("urllib.request.urlopen", side_effect=erreur_http(401, {})),
            self.assertRaises(ErreurIncertaine),
        ):
            NotchPay().consulter(self.tentative)

    def test_montant_non_entier_detecte(self):
        reponse = Reponse(202, {"transaction": {"status": "complete", "amount": 16000.5, "currency": "XAF"}})
        with mock.patch("urllib.request.urlopen", return_value=reponse):
            self.assertIsNone(NotchPay().consulter(self.tentative).montant)

    def test_signature_webhook_hmac_sha256(self):
        corps = b'{"id":"evt_1","type":"payment.complete","data":{"id":"pay_1","reference":"NV-1-P1"}}'
        signature = hmac.new(b"hsk_test_exemple", corps, hashlib.sha256).hexdigest()
        adaptateur = NotchPay()
        self.assertTrue(adaptateur.verifier_signature(corps, {"X-Notch-Signature": signature}))
        self.assertFalse(adaptateur.verifier_signature(corps + b" ", {"X-Notch-Signature": signature}))
        self.assertFalse(adaptateur.verifier_signature(corps, {}))
        notif = adaptateur.lire_notification(corps)
        self.assertEqual((notif.cle_dedup, notif.reference_marchande), ("evt_1", "NV-1-P1"))

    def test_annulation_documentee(self):
        with mock.patch("urllib.request.urlopen", return_value=Reponse(202, {"message": "canceled"})) as appel:
            self.assertTrue(NotchPay().annuler(self.tentative))
        self.assertEqual(appel.call_args.args[0].get_method(), "DELETE")

    def test_remboursement_api_desactive_par_defaut(self):
        with self.assertRaises(NonSupporte):
            NotchPay().rembourser(self.tentative, 1000, "x")

    @override_settings(NOTCHPAY_REMBOURSEMENT_API=True)
    def test_remboursement_api_si_valide(self):
        reponse = Reponse(201, {"refund": {"id": "ref_1", "status": "pending"}})
        with mock.patch("urllib.request.urlopen", return_value=reponse) as appel:
            self.assertEqual(NotchPay().rembourser(self.tentative, 1000, "Retour"), ("ref_1", "pending"))
        self.assertEqual(appel.call_args.args[0].get_header("X-grant"), "sk_test_exemple")
