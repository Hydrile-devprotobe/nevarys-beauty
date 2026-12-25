"""Production et recette (NEVARYS_ENV=recette) derrière Caddy en HTTPS.

Le démarrage échoue si un secret ou un hôte requis manque ou est invalide.
Les messages citent les noms des variables, jamais leurs valeurs.
"""

import re

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .env import ajouter_alias_proprietaire, database_from_env, env, env_bool, env_int, env_list

NEVARYS_ENV = env("NEVARYS_ENV", "production")
# E02-E : variante d'étude Quiet Luxury, possible en recette seulement ; en production la variable est sans effet.
NEVARYS_THEMES_ETUDE = NEVARYS_ENV == "recette" and env_bool("NEVARYS_THEMES_ETUDE", False)
NEVARYS_THEMES_CIBLE = env_list("NEVARYS_THEMES_CIBLE") if NEVARYS_THEMES_ETUDE else []
DEBUG = False

_erreurs = []

if NEVARYS_ENV not in {"production", "recette", "demo"}:  # LOT 04 (revue M-6) : « demo » admis pour LOT 08
    _erreurs.append("NEVARYS_ENV doit valoir production, recette ou demo.")

SECRET_KEY = env("DJANGO_SECRET_KEY", "")
if len(SECRET_KEY) < 50 or SECRET_KEY.startswith("django-insecure") or len(set(SECRET_KEY)) < 10:
    _erreurs.append("DJANGO_SECRET_KEY manquante ou trop faible (50 caractères aléatoires minimum).")

_HOTE_INTERDIT = re.compile(r"(^|\.)(localhost|local|example\.(com|net|org))$|^\d+\.\d+\.\d+\.\d+$|^\[")
NEVARYS_BEAUTY_HOST = env("NEVARYS_BEAUTY_HOST", "").lower()
NEVARYS_WORKSHOP_HOST = env("NEVARYS_WORKSHOP_HOST", "").lower()
for _nom, _hote in (("NEVARYS_BEAUTY_HOST", NEVARYS_BEAUTY_HOST), ("NEVARYS_WORKSHOP_HOST", NEVARYS_WORKSHOP_HOST)):
    if not _hote:
        _erreurs.append(f"{_nom} manquant.")
    elif _HOTE_INTERDIT.search(_hote) or "." not in _hote or ":" in _hote:
        _erreurs.append(f"{_nom} doit être un nom de domaine public, sans port (localhost et example.* refusés).")
if NEVARYS_BEAUTY_HOST and NEVARYS_BEAUTY_HOST == NEVARYS_WORKSHOP_HOST:
    _erreurs.append("NEVARYS_BEAUTY_HOST et NEVARYS_WORKSHOP_HOST doivent être différents.")

# Sondes : adresse locale du conteneur (HEALTHCHECK Docker) et nom de
# service interne joint par Caddy.
NEVARYS_PROBE_HOSTS = env_list("NEVARYS_PROBE_HOSTS", ["localhost", "127.0.0.1"])
if set(NEVARYS_PROBE_HOSTS) & {NEVARYS_BEAUTY_HOST, NEVARYS_WORKSHOP_HOST}:
    _erreurs.append("NEVARYS_PROBE_HOSTS ne doit pas contenir les hôtes publics.")
ALLOWED_HOSTS = [NEVARYS_BEAUTY_HOST, NEVARYS_WORKSHOP_HOST, *NEVARYS_PROBE_HOSTS]

DATABASES = ajouter_alias_proprietaire({"default": database_from_env()})
_db = DATABASES["default"]
if not (_db["NAME"] and _db["USER"] and _db["PASSWORD"] and _db["HOST"]):
    _erreurs.append(
        "Base de données incomplète : DATABASE_URL ou POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD et POSTGRES_HOST."
    )

NEVARYS_BEAUTY_URL = f"https://{NEVARYS_BEAUTY_HOST}"
NEVARYS_WORKSHOP_URL = f"https://{NEVARYS_WORKSHOP_HOST}"
NEVARYS_PAIEMENT_ADAPTATEUR = env(
    "NEVARYS_PAIEMENT_ADAPTATEUR", "notchpay" if NEVARYS_ENV == "production" else "simule"
)
if NEVARYS_PAIEMENT_ADAPTATEUR not in {"simule", "notchpay"}:
    _erreurs.append("NEVARYS_PAIEMENT_ADAPTATEUR doit valoir simule ou notchpay.")
if NEVARYS_ENV == "production" and NEVARYS_PAIEMENT_ADAPTATEUR == "simule":
    _erreurs.append("Le paiement simulé est interdit en production.")
if NEVARYS_PAIEMENT_ADAPTATEUR == "notchpay":
    for _nom in ("NOTCHPAY_PUBLIC_KEY", "NOTCHPAY_HASH_KEY"):
        if not env(_nom):
            _erreurs.append(f"{_nom} manquante pour l'adaptateur Notch Pay.")
    # Notch Pay délivre des clés de test « pk_test.… » (point) ou « pk_test_… » (tiret bas).
    _test = env("NOTCHPAY_PUBLIC_KEY", "").startswith(("pk_test_", "pk_test."))
    if NEVARYS_ENV in ("recette", "demo") and env("NOTCHPAY_PUBLIC_KEY") and not _test:
        _erreurs.append("La recette n'accepte que des clés Notch Pay de test (pk_test., sk_test., hsk_test.).")
    if NEVARYS_ENV == "production" and _test:
        _erreurs.append("La production refuse les clés Notch Pay de test.")

if NEVARYS_AFFILIE_CANAL not in ("aucun", "simule") or (  # noqa: F405
    NEVARYS_AFFILIE_CANAL == "simule" and NEVARYS_ENV != "demo"  # noqa: F405
):
    _erreurs.append("NEVARYS_AFFILIE_CANAL simulé n'est admis qu'en démonstration isolée (aucun canal réel au LOT 05).")
if NEVARYS_AFFILIE_ENROLEMENT_RENFORCE and NEVARYS_ENV != "demo":  # noqa: F405
    _erreurs.append("NEVARYS_AFFILIE_ENROLEMENT_RENFORCE exige un canal de vérification réel : aucun n'est branché.")
if NEVARYS_COMMISSIONS_AFFILIES_SIMULATION and NEVARYS_ENV != "demo":  # noqa: F405
    _erreurs.append("L'affichage des commissions simulées n'est admis qu'en démonstration isolée.")
if NEVARYS_ENV == "production" and not NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE:  # noqa: F405
    _erreurs.append("NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE=1 est requis en production (identité de personne, R-63).")
if NEVARYS_RETRAITS_SIMULATION and NEVARYS_ENV != "demo":  # noqa: F405
    _erreurs.append("L'affichage des retraits simulés n'est admis qu'en démonstration isolée (aucun retrait réel).")
if NEVARYS_ENV == "production" and NEVARYS_PAYOUT_SECRET_SIMULE:  # noqa: F405
    _erreurs.append("Aucun secret de simulateur de décaissement n'est admis en production.")
if NEVARYS_COD_SIMULATION and NEVARYS_ENV != "demo":  # noqa: F405
    _erreurs.append(
        "Le paiement à la livraison simulé (NEVARYS_COD_SIMULATION) n'est admis qu'en démonstration isolée."
    )

if NEVARYS_ENV == "production" and not NEVARYS_MFA_OBLIGATOIRE:  # noqa: F405
    _erreurs.append("Le second facteur WORKSHOP est obligatoire en production (NEVARYS_MFA_OBLIGATOIRE=1).")

if NEVARYS_ENV == "production" and not NEVARYS_AFFILIE_MFA_OBLIGATOIRE:  # noqa: F405
    _erreurs.append(
        "Le second facteur des affiliés actifs est obligatoire en production (NEVARYS_AFFILIE_MFA_OBLIGATOIRE=1)."
    )

if NEVARYS_ENV == "production" and not NEVARYS_PASSKEY_OBLIGATOIRE and len(NEVARYS_PASSKEY_DEROGATION) < 20:  # noqa: F405
    _erreurs.append(
        "Les passkeys sont obligatoires en production pour la Direction et la Finance ; les lever exige un motif écrit "
        "d'au moins 20 caractères (NEVARYS_PASSKEY_DEROGATION)."
    )

# Médias : Cloud Storage obligatoire en production (médias durables hors VM),
# deux buckets distincts ; dossiers locaux admis en recette.
if NEVARYS_MEDIA_STOCKAGE == "media.stockage.StockageGCS":  # noqa: F405
    if not (NEVARYS_GCS_BUCKET_PRIVE and NEVARYS_GCS_BUCKET_PUBLIC):  # noqa: F405
        _erreurs.append("NEVARYS_GCS_BUCKET_PRIVE et NEVARYS_GCS_BUCKET_PUBLIC sont requis avec Cloud Storage.")
    elif NEVARYS_GCS_BUCKET_PRIVE == NEVARYS_GCS_BUCKET_PUBLIC:  # noqa: F405
        _erreurs.append("Originaux privés et dérivés publiés doivent être dans deux buckets distincts.")
elif NEVARYS_ENV == "production":
    _erreurs.append("La production stocke les médias sur Cloud Storage (NEVARYS_MEDIA_STOCKAGE=…StockageGCS).")
if NEVARYS_MEDIA_ROOT.resolve() == NEVARYS_MEDIA_PUBLIC_ROOT.resolve():  # noqa: F405
    _erreurs.append("NEVARYS_MEDIA_ROOT et NEVARYS_MEDIA_PUBLIC_ROOT doivent être distincts.")

# E02-A A02 : la limitation de débit ne se désactive pas en production (aucun interrupteur effectif) ; la clé HMAC
# dédiée, si elle est fournie, doit être assez longue ; une clé précédente exige une clé courante.
if not NEVARYS_LIMITES_ACTIVES:  # noqa: F405
    _erreurs.append("NEVARYS_LIMITES_ACTIVES=0 est refusé en production : la limitation de débit est obligatoire.")
NEVARYS_LIMITES_ACTIVES = True
if not NEVARYS_CLE_LIMITES:  # noqa: F405
    _erreurs.append(
        "NEVARYS_CLE_LIMITES est obligatoire en production (clé HMAC dédiée, variable d'environnement hors dépôt)."
    )
elif len(NEVARYS_CLE_LIMITES) < 32 or len(set(NEVARYS_CLE_LIMITES)) < 12:  # noqa: F405
    # 32 caractères au moins, dont 12 distincts au minimum : contrôle de forme, pas une preuve d'entropie.
    _erreurs.append("NEVARYS_CLE_LIMITES doit contenir au moins 32 caractères variés (clé HMAC dédiée).")
elif NEVARYS_CLE_LIMITES == SECRET_KEY:  # noqa: F405
    _erreurs.append("NEVARYS_CLE_LIMITES doit différer de SECRET_KEY (séparation des usages).")
if NEVARYS_CLE_LIMITES_PRECEDENTE and not NEVARYS_CLE_LIMITES:  # noqa: F405
    _erreurs.append("NEVARYS_CLE_LIMITES_PRECEDENTE n'a de sens qu'avec NEVARYS_CLE_LIMITES.")

if env_int("NEVARYS_PROXY_COUNT", 1) >= 1 and not NEVARYS_PROXIES_APPROUVES:  # noqa: F405
    _erreurs.append(
        "NEVARYS_PROXIES_APPROUVES est obligatoire lorsque NEVARYS_PROXY_COUNT ≥ 1 (adresse fixe du proxy Caddy)."
    )

# V03-01 / V03-02 : époque explicite, barrière de configuration imposée, budget d'identités strictement positif.
if NEVARYS_EPOQUE_LIMITES < 1:  # noqa: F405
    _erreurs.append("NEVARYS_EPOQUE_LIMITES doit être un entier ≥ 1 (époque de configuration de la limitation).")
NEVARYS_VERIFIER_CONFIGURATION_LIMITES = True  # imposé : aucun processus ne décide hors de la configuration admise
if NEVARYS_LIMITES_BUDGET_LIGNES < 1:  # noqa: F405
    _erreurs.append("NEVARYS_LIMITES_BUDGET_LIGNES doit être un entier ≥ 1 en production (budget global d'identités).")

if _erreurs:
    raise ImproperlyConfigured("Configuration de production invalide :\n- " + "\n- ".join(_erreurs))

# --- HTTPS, cookies et en-têtes -----------------------------------------
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# Préfixe __Host- : cookie Secure, Path=/, sans Domain, donc propre à l'hôte.
SESSION_COOKIE_NAME = "__Host-nevarys-session"
CSRF_COOKIE_NAME = "__Host-nevarys-csrf"
CSRF_TRUSTED_ORIGINS = [f"https://{NEVARYS_BEAUTY_HOST}", f"https://{NEVARYS_WORKSHOP_HOST}"]
SECURE_HSTS_SECONDS = env_int("NEVARYS_HSTS_SECONDES", 31536000 if NEVARYS_ENV == "production" else 3600)
SECURE_HSTS_INCLUDE_SUBDOMAINS = False  # BEAUTY et WORKSHOP sont deux hôtes distincts
SECURE_HSTS_PRELOAD = False
# Choix assumés tant que les domaines ne sont pas arrêtés : HSTS sur chaque
# hôte, sans imposer les sous-domaines ni la liste de préchargement.
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]
NEVARYS_PROXY_COUNT = env_int("NEVARYS_PROXY_COUNT", 1)

# --- Statiques -----------------------------------------------------------
STORAGES = {
    **STORAGES,  # noqa: F405
    "staticfiles": {"BACKEND": "core.stockage.StatiquesAllegees"},
}
WHITENOISE_MAX_AGE = 31536000

# --- Courriel ------------------------------------------------------------
# Aucun service réel au lot 1 : console par défaut, SMTP si configuré.
if env("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = env("EMAIL_HOST")
    EMAIL_PORT = env_int("EMAIL_PORT", 587)
    EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
