"""Configuration par environnement, vérifiée dans des processus séparés."""

import json
import os
import subprocess
import sys
from pathlib import Path

from django.test import RequestFactory, SimpleTestCase, override_settings

from core.checks import passkeys_exigees
from core.reseau import ip_client

RACINE = Path(__file__).resolve().parents[2]
SCRIPT = (
    "import json, django; django.setup(); from django.conf import settings as s; "
    "print(json.dumps({k: getattr(s, k) for k in ['DEBUG', 'ALLOWED_HOSTS', 'SECURE_SSL_REDIRECT', "
    "'SESSION_COOKIE_SECURE', 'CSRF_COOKIE_SECURE', 'SESSION_COOKIE_NAME', 'CSRF_COOKIE_NAME', "
    "'SECURE_HSTS_SECONDS', 'CSRF_TRUSTED_ORIGINS', 'SESSION_COOKIE_DOMAIN', 'NEVARYS_ENV', "
    "'SECURE_PROXY_SSL_HEADER', 'NEVARYS_BEAUTY_HOST', 'NEVARYS_WORKSHOP_HOST']}, default=list))"
)
CLE = "k3J9x!Qm2#vL8zR4tW7yB1nC6pD0fG5hS-aE_uI+oP@qX$jM^recette-ci"  # noqa: S105 — clé de test
PROD_VALIDE = {
    "DJANGO_SECRET_KEY": CLE,
    "NEVARYS_BEAUTY_HOST": "boutique.nevarys-recette.cm",
    "NEVARYS_WORKSHOP_HOST": "atelier.nevarys-recette.cm",
    "DATABASE_URL": "postgres://nevarys:mot-de-passe@db:5432/nevarys",
    "NOTCHPAY_PUBLIC_KEY": "pk_fictive_production",
    "NOTCHPAY_HASH_KEY": "hsk_fictive_production",
    "NEVARYS_MEDIA_STOCKAGE": "media.stockage.StockageGCS",
    "NEVARYS_GCS_BUCKET_PRIVE": "nevarys-fictif-medias-prives",
    "NEVARYS_GCS_BUCKET_PUBLIC": "nevarys-fictif-medias-publies",
    "NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE": "1",  # LOT 07 (R-63) : imposé en production
    # E02-A A02 V02 : clé HMAC dédiée et proxy approuvé (valeurs fictives de contrôle, jamais de secret réel).
    "NEVARYS_CLE_LIMITES": "fictif-limites-recette-REC02-0a1b2c3d4e5f6g7h8i9j",
    "NEVARYS_PROXIES_APPROUVES": "172.20.0.10",
}


def lancer(module, variables):
    env = {"PATH": os.environ["PATH"], "DJANGO_SETTINGS_MODULE": module, **variables}
    return subprocess.run(
        [sys.executable, "-c", SCRIPT], cwd=RACINE, env=env, capture_output=True, text=True, timeout=60, check=False
    )


class ProductionTests(SimpleTestCase):
    def test_demarrage_refuse_sans_secrets_ni_hotes(self):
        resultat = lancer("nevarys.settings.production", {})
        self.assertNotEqual(resultat.returncode, 0)
        for nom in ("DJANGO_SECRET_KEY", "NEVARYS_BEAUTY_HOST", "NEVARYS_WORKSHOP_HOST", "DATABASE_URL"):
            self.assertIn(nom, resultat.stderr)

    def test_production_exige_l_identite_de_personne(self):
        sans = {k: v for k, v in PROD_VALIDE.items() if k != "NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE"}
        resultat = lancer("nevarys.settings.production", sans)
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE", resultat.stderr)

    def test_valeurs_refusees(self):
        cas = {
            "clé locale": {"DJANGO_SECRET_KEY": "django-insecure-" + "a" * 60},
            "clé courte": {"DJANGO_SECRET_KEY": "trop-courte"},
            "hôte localhost": {"NEVARYS_BEAUTY_HOST": "beauty.localhost"},
            "hôte d'exemple": {"NEVARYS_WORKSHOP_HOST": "workshop.example.com"},
            "adresse IP": {"NEVARYS_BEAUTY_HOST": "10.0.0.4"},
            "hôtes identiques": {"NEVARYS_WORKSHOP_HOST": PROD_VALIDE["NEVARYS_BEAUTY_HOST"]},
            "base sans mot de passe": {"DATABASE_URL": "postgres://nevarys@db:5432/nevarys"},
            "sonde publique": {"NEVARYS_PROBE_HOSTS": "localhost,boutique.nevarys-recette.cm"},
            "environnement inconnu": {"NEVARYS_ENV": "local"},
            "paiement simulé en production": {"NEVARYS_PAIEMENT_ADAPTATEUR": "simule"},
            "clé Notch Pay de test en production": {"NOTCHPAY_PUBLIC_KEY": "pk_test_abc"},
            "clé de hachage absente": {"NOTCHPAY_HASH_KEY": ""},
            "clé de production en recette": {"NEVARYS_ENV": "recette", "NEVARYS_PAIEMENT_ADAPTATEUR": "notchpay"},
            "médias locaux en production": {"NEVARYS_MEDIA_STOCKAGE": "media.stockage.StockageLocal"},
            "bucket public absent": {"NEVARYS_GCS_BUCKET_PUBLIC": ""},
            "bucket unique": {"NEVARYS_GCS_BUCKET_PUBLIC": "nevarys-fictif-medias-prives"},
            "limitation désactivée en production": {"NEVARYS_LIMITES_ACTIVES": "0"},
            "clé de limitation absente": {"NEVARYS_CLE_LIMITES": ""},
            "clé de limitation égale à SECRET_KEY": {"NEVARYS_CLE_LIMITES": CLE},
            "clé de limitation trop courte": {"NEVARYS_CLE_LIMITES": "courte"},
            "proxy non approuvé absent": {"NEVARYS_PROXIES_APPROUVES": ""},
            "passkeys levées sans dérogation (E02-B)": {"NEVARYS_PASSKEY_OBLIGATOIRE": "0"},
            "passkeys levées, motif trop court (E02-B)": {
                "NEVARYS_PASSKEY_OBLIGATOIRE": "0",
                "NEVARYS_PASSKEY_DEROGATION": "panne",
            },
            "époque de limitation invalide (V03)": {"NEVARYS_EPOQUE_LIMITES": "0"},
            "budget d'identités nul en production (V03)": {"NEVARYS_LIMITES_BUDGET_LIGNES": "0"},
        }
        for nom, surcharge in cas.items():
            with self.subTest(nom):
                resultat = lancer("nevarys.settings.production", {**PROD_VALIDE, **surcharge})
                self.assertNotEqual(resultat.returncode, 0, resultat.stdout)
                self.assertIn("Configuration de production invalide", resultat.stderr)
                for valeur in surcharge.values():  # aucune valeur recopiée dans l'erreur
                    if "mot-de-passe" in valeur or "insecure" in valeur:
                        self.assertNotIn(valeur, resultat.stderr)

    def test_derogation_passkey_motivee_admise_et_signalee(self):
        motif = {"NEVARYS_PASSKEY_OBLIGATOIRE": "0", "NEVARYS_PASSKEY_DEROGATION": "changement de nom d'hôte, 24 h"}
        resultat = lancer("nevarys.settings.production", {**PROD_VALIDE, **motif})
        self.assertEqual(resultat.returncode, 0, resultat.stderr)
        with override_settings(NEVARYS_ENV="production", NEVARYS_PASSKEY_OBLIGATOIRE=False):
            self.assertEqual([a.id for a in passkeys_exigees(None)], ["nevarys.W010"])
        with override_settings(NEVARYS_ENV="production", NEVARYS_PASSKEY_OBLIGATOIRE=True):
            self.assertEqual(passkeys_exigees(None), [])

    def test_production_valide_https_et_cookies_par_hote(self):
        resultat = lancer("nevarys.settings.production", PROD_VALIDE)
        self.assertEqual(resultat.returncode, 0, resultat.stderr)
        r = json.loads(resultat.stdout)
        self.assertFalse(r["DEBUG"])
        self.assertTrue(r["SECURE_SSL_REDIRECT"] and r["SESSION_COOKIE_SECURE"] and r["CSRF_COOKIE_SECURE"])
        self.assertEqual(r["SESSION_COOKIE_NAME"], "__Host-nevarys-session")
        self.assertEqual(r["CSRF_COOKIE_NAME"], "__Host-nevarys-csrf")
        self.assertIsNone(r["SESSION_COOKIE_DOMAIN"])
        self.assertEqual(r["SECURE_HSTS_SECONDS"], 31536000)
        self.assertEqual(
            r["CSRF_TRUSTED_ORIGINS"], ["https://boutique.nevarys-recette.cm", "https://atelier.nevarys-recette.cm"]
        )
        self.assertEqual(
            r["ALLOWED_HOSTS"], ["boutique.nevarys-recette.cm", "atelier.nevarys-recette.cm", "localhost", "127.0.0.1"]
        )

    def test_recette_distincte(self):
        resultat = lancer("nevarys.settings.production", {**PROD_VALIDE, "NEVARYS_ENV": "recette"})
        self.assertEqual(resultat.returncode, 0, resultat.stderr)
        r = json.loads(resultat.stdout)
        self.assertEqual(r["NEVARYS_ENV"], "recette")
        self.assertEqual(r["SECURE_HSTS_SECONDS"], 3600)

    def test_recette_accepte_les_cles_de_test_notch_pay_avec_point(self):
        """Notch Pay délivre des clés « pk_test.… » : la recette doit les accepter."""
        variables = {
            **PROD_VALIDE,
            "NEVARYS_ENV": "recette",
            "NEVARYS_PAIEMENT_ADAPTATEUR": "notchpay",
            "NOTCHPAY_PUBLIC_KEY": "pk_test.exemple",
            "NOTCHPAY_PRIVATE_KEY": "sk_test.exemple",
            "NOTCHPAY_HASH_KEY": "hsk_test.exemple",
        }
        resultat = lancer("nevarys.settings.production", variables)
        self.assertEqual(resultat.returncode, 0, resultat.stderr)

    def test_check_deploy_sans_avertissement(self):
        env = {"PATH": os.environ["PATH"], "DJANGO_SETTINGS_MODULE": "nevarys.settings.production", **PROD_VALIDE}
        resultat = subprocess.run(
            [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
            cwd=RACINE,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        self.assertEqual(resultat.returncode, 0, resultat.stdout + resultat.stderr)


class LocalTests(SimpleTestCase):
    def test_local_sur_hotes_localhost(self):
        resultat = lancer("nevarys.settings.local", {})
        self.assertEqual(resultat.returncode, 0, resultat.stderr)
        r = json.loads(resultat.stdout)
        self.assertTrue(r["DEBUG"])
        self.assertEqual(r["ALLOWED_HOSTS"][:2], ["beauty.localhost", "workshop.localhost"])
        self.assertFalse(r["SESSION_COOKIE_SECURE"])


class IpClientTests(SimpleTestCase):
    def test_sans_proxy_remote_addr(self):
        requete = RequestFactory().get("/", REMOTE_ADDR="203.0.113.9", HTTP_X_FORWARDED_FOR="1.2.3.4")
        self.assertEqual(ip_client(requete), "203.0.113.9")

    @override_settings(NEVARYS_PROXY_COUNT=1, NEVARYS_PROXIES_APPROUVES=["172.18.0.3"])
    def test_derriere_caddy_derniere_entree(self):
        requete = RequestFactory().get("/", REMOTE_ADDR="172.18.0.3", HTTP_X_FORWARDED_FOR="6.6.6.6, 198.51.100.7")
        self.assertEqual(ip_client(requete), "198.51.100.7")

    @override_settings(NEVARYS_PROXY_COUNT=1, NEVARYS_PROXIES_APPROUVES=["172.18.0.3"])
    def test_valeur_invalide_neutralisee(self):
        requete = RequestFactory().get("/", REMOTE_ADDR="172.18.0.3", HTTP_X_FORWARDED_FOR="pas-une-ip")
        self.assertEqual(ip_client(requete), "0.0.0.0")
