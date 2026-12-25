"""Réglages communs à tous les environnements NÉVARYS.

Chaque environnement a son module : local, test, production (production et
recette) et build (collecte des statiques pendant la construction de l'image).
"""

from pathlib import Path

from django.utils.translation import gettext_lazy as _

from .env import env, env_bool, env_int, env_list

BASE_DIR = Path(__file__).resolve().parents[2]

NEVARYS_ENV = env("NEVARYS_ENV", "local")  # local, test, recette, production
# Version de la plateforme (versionnage sémantique) : fichier VERSION ; commit injecté à la construction de l'image.
NEVARYS_VERSION = (
    (BASE_DIR / "VERSION").read_text(encoding="utf-8").strip() if (BASE_DIR / "VERSION").exists() else "0.0.0"
)
NEVARYS_COMMIT = env("NEVARYS_COMMIT", "inconnu")
DEBUG = False

# --- Hôtes ---------------------------------------------------------------
# Deux interfaces, une application : l'hôte validé choisit l'URLconf
# (nevarys.hosts.HostRoutingMiddleware). Les hôtes de sonde ne servent que
# /healthz et /readyz.
NEVARYS_BEAUTY_HOST = env("NEVARYS_BEAUTY_HOST", "beauty.localhost").lower()
NEVARYS_WORKSHOP_HOST = env("NEVARYS_WORKSHOP_HOST", "workshop.localhost").lower()
NEVARYS_PROBE_HOSTS = env_list("NEVARYS_PROBE_HOSTS", ["localhost", "127.0.0.1"])
ALLOWED_HOSTS = [NEVARYS_BEAUTY_HOST, NEVARYS_WORKSHOP_HOST, *NEVARYS_PROBE_HOSTS]

# --- Marché --------------------------------------------------------------
# Seul le Cameroun est actif au MVP. Les profils de marché (devise,
# opérateurs, fiscalité, catalogue éligible) seront des données au lot 2.
NEVARYS_MARCHES_ACTIFS = env_list("NEVARYS_MARCHES_ACTIFS", ["cm"])

# --- Applications --------------------------------------------------------
INSTALLED_APPS = [
    "nevarys.apps.NevarysAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "django_otp.plugins.otp_static",
    "axes",
    "core",
    "accounts",
    "operations",
    "catalog",
    "inventory",
    "media",
    "campaigns",
    "orders",
    "payments",
    "customers",
    "reviews",
    "assistant",
    "entreprise",
    "boxes",
    "promotions",
    "loyalty",
    "giftcards",
    "messaging",
    "contents",
    "analytics",
    "supervision",
    "logistics",
    "reservations",
    "livraisons",
    "affiliation",
    "commissions",
    "retraits",
    "storefront",
    "workshop",
]

MIDDLEWARE = [
    "core.middleware.IdentifiantRequeteMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "nevarys.hosts.HostRoutingMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "core.middleware.SecurityHeadersMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "core.middleware.OctetNulMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "customers.middleware.ClientMiddleware",
    "customers.middleware.LimiteIndisponibleMiddleware",
    "affiliation.middleware.AffilieMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "accounts.middleware.MfaFacultatifMiddleware",
    "accounts.middleware.StaffAccessMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",
]

# URLconf de repli : utilisée seulement si aucun hôte n'a été reconnu
# (réponse 400). Les URLconfs réelles sont choisies par hôte.
ROOT_URLCONF = "nevarys.urls_racine"
WSGI_APPLICATION = "nevarys.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.nevarys",
                "workshop.context_processors.navigation",
            ],
        },
    },
]

# --- Base de données -----------------------------------------------------
DATABASES = {}  # défini par chaque environnement
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Authentification ----------------------------------------------------
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]
LOGIN_URL = "comptes:connexion"
LOGIN_REDIRECT_URL = "workshop:tableau"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
# Fenêtre pendant laquelle un compte peut enrôler son application TOTP
# après création ou réinitialisation contrôlée.
NEVARYS_MFA_FENETRE_ENROLEMENT_HEURES = env_int("NEVARYS_MFA_FENETRE_ENROLEMENT_HEURES", 24)
NEVARYS_MFA_CODES_SECOURS = 10
# Second facteur exigé sur WORKSHOP. Désactivable en recette seulement
# (NEVARYS_MFA_OBLIGATOIRE=0) ; la production refuse de démarrer sans lui.
NEVARYS_MFA_OBLIGATOIRE = env_bool("NEVARYS_MFA_OBLIGATOIRE", True)
# E02-B : passkey exigée de la Direction et de la Finance (accounts/passkeys.py). La levée en production n'est possible
# qu'avec une dérogation écrite (NEVARYS_PASSKEY_DEROGATION), signalée au démarrage et dans Équipe et sécurité.
NEVARYS_PASSKEY_OBLIGATOIRE = env_bool("NEVARYS_PASSKEY_OBLIGATOIRE", True)
NEVARYS_PASSKEY_DEROGATION = env("NEVARYS_PASSKEY_DEROGATION", "").strip()
OTP_TOTP_ISSUER = "NÉVARYS WORKSHOP"
OTP_TOTP_THROTTLE_FACTOR = 1  # 1 s, 2 s, 4 s… après chaque échec

# Limitation des tentatives de connexion (django-axes, stockage en base).
AXES_ENABLED = True
AXES_FAILURE_LIMIT = env_int("NEVARYS_CONNEXION_ECHECS_MAX", 5)
AXES_COOLOFF_TIME = env_int("NEVARYS_CONNEXION_TEMPORISATION_MIN", 15) / 60  # en heures
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_USERNAME_FORM_FIELD = "username"
AXES_RESET_ON_SUCCESS = True
AXES_LOCKOUT_TEMPLATE = "comptes/verrouille.html"
AXES_HTTP_RESPONSE_CODE = 429
AXES_CLIENT_IP_CALLABLE = "core.reseau.ip_axes"
AXES_SENSITIVE_PARAMETERS = ["password", "jeton"]
AXES_CLIENT_STR_CALLABLE = "core.journal.client_axes"  # journaux : pseudonymes, jamais le courriel ni l'adresse
NEVARYS_PROXY_COUNT = env_int("NEVARYS_PROXY_COUNT", 0)  # 1 derrière Caddy
# E02-A A02 V02 (COR-02) : seules les sources listées (réseaux CIDR) peuvent porter un X-Forwarded-For de confiance.
# Production : adresse fixe de Caddy ; obligatoire dès que NEVARYS_PROXY_COUNT ≥ 1 (contrôlé par production.py).
NEVARYS_PROXIES_APPROUVES = env_list("NEVARYS_PROXIES_APPROUVES", [])

# --- Sessions et cookies -------------------------------------------------
# Cookies propres à l'hôte (pas d'attribut Domain) : une session WORKSHOP
# n'est jamais envoyée à BEAUTY, et réciproquement.
SESSION_COOKIE_DOMAIN = None
CSRF_COOKIE_DOMAIN = None
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = env_int("NEVARYS_SESSION_SECONDES", 10 * 3600)
SESSION_ENGINE = "django.contrib.sessions.backends.db"
CSRF_FAILURE_VIEW = "core.views.echec_csrf"
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
# Les sondes répondent aussi en HTTP direct (réseau privé, sans Caddy).
SECURE_REDIRECT_EXEMPT = [r"^healthz$", r"^readyz$", r"^metriques$"]

# --- Internationalisation ------------------------------------------------
LANGUAGE_CODE = "fr"
LANGUAGES = [("fr", _("Français")), ("en", _("Anglais"))]
LOCALE_PATHS = [BASE_DIR / "locale"]
USE_I18N = True
TIME_ZONE = "Africa/Douala"  # affichage ; stockage en UTC (USE_TZ)
USE_TZ = True

# --- Statiques -----------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
WHITENOISE_MAX_AGE = 3600

# --- Médias ------------------------------------------------------------
# Adaptateur local : fichiers privés hors des statiques, servis par une vue
# contrôlée (brouillons protégés). Le lot 4 ajoutera Cloud Storage.
NEVARYS_MEDIA_STOCKAGE = env("NEVARYS_MEDIA_STOCKAGE", "media.stockage.StockageLocal")
NEVARYS_MEDIA_ROOT = Path(env("NEVARYS_MEDIA_ROOT", str(BASE_DIR / "var" / "media")))
# Espace public : seulement les dérivés des visuels publiés (jamais d'original).
NEVARYS_MEDIA_PUBLIC_ROOT = Path(env("NEVARYS_MEDIA_PUBLIC_ROOT", str(BASE_DIR / "var" / "media-public")))
NEVARYS_GCS_BUCKET_PRIVE = env("NEVARYS_GCS_BUCKET_PRIVE", "")
NEVARYS_GCS_BUCKET_PUBLIC = env("NEVARYS_GCS_BUCKET_PUBLIC", "")
NEVARYS_GCS_DELAI_SECONDES = env_int("NEVARYS_GCS_DELAI_SECONDES", 10)
# Cache navigateur des dérivés publiés (URL versionnées) : borne la durée de
# vie d'une copie après un retrait exceptionnel.
NEVARYS_MEDIA_CACHE_SECONDES = env_int("NEVARYS_MEDIA_CACHE_SECONDES", 7 * 24 * 3600)
# Attente maximale du verrou de conversion (une seule conversion à la fois).
NEVARYS_MEDIA_VERROU_SECONDES = env_int("NEVARYS_MEDIA_VERROU_SECONDES", 15)
NEVARYS_MEDIA_POIDS_MAX = 10 * 1024 * 1024
NEVARYS_MEDIA_COTE_MAX = 6000
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024

# --- Commandes et paiement Mobile Money ------------------------------------
# simule (défaut, aucun débit) ou notchpay (clés de test en recette).
NEVARYS_PAIEMENT_ADAPTATEUR = env("NEVARYS_PAIEMENT_ADAPTATEUR", "simule")
NEVARYS_BEAUTY_URL = env("NEVARYS_BEAUTY_URL", f"http://{NEVARYS_BEAUTY_HOST}:8000").rstrip("/")
NEVARYS_WORKSHOP_URL = env("NEVARYS_WORKSHOP_URL", f"http://{NEVARYS_WORKSHOP_HOST}:8000").rstrip("/")
NEVARYS_RESERVATION_MINUTES = env_int("NEVARYS_RESERVATION_MINUTES", 15)
# E02 V02 (R-114) : commandes impayées simultanées admises par contact. 0 = pas de plafond (valeur à arbitrer).
NEVARYS_COMMANDES_IMPAYEES_MAX = env_int("NEVARYS_COMMANDES_IMPAYEES_MAX", 0)
# Fonction qui construit l'en-tête commun des pages BEAUTY (voir core/pages.py).
NEVARYS_CONTEXTE_PAGE = "storefront.views._contexte"
NEVARYS_PAIEMENT_DELAI_VERIFICATION = env_int("NEVARYS_PAIEMENT_DELAI_VERIFICATION", 60)  # secondes
# Demandes de réservation (LOT 02) : clé HMAC DÉDIÉE (jamais dérivée de SECRET_KEY) pour les jetons de suivi,
# les empreintes de téléphone et les limiteurs. Vide : le parcours de réservation refuse toute création.
# Rotation : nouvelle clé dans NEVARYS_RESA_CLE_HMAC, anciennes dans NEVARYS_RESA_CLES_ANCIENNES (lecture seule).
NEVARYS_RESA_CLE_HMAC = env("NEVARYS_RESA_CLE_HMAC", "")
NEVARYS_RESA_CLES_ANCIENNES = env_list("NEVARYS_RESA_CLES_ANCIENNES", ())
NEVARYS_RESA_JETON_JOURS = env_int("NEVARYS_RESA_JETON_JOURS", 7)  # hypothèse configurable, après le plafond absolu
NEVARYS_RESA_ALERTE_RETARD_SECONDES = env_int("NEVARYS_RESA_ALERTE_RETARD_SECONDES", 600)
# Adresse interne avertie d'une nouvelle demande (outbox ; vide = aucun e-mail équipe). Aucune adresse inventée.
NEVARYS_RESA_EMAIL_EQUIPE = env("NEVARYS_RESA_EMAIL_EQUIPE", "")
# Anti-abus technique (pas un seuil commercial) : accusés de réception par adresse e-mail et par 24 h.
NEVARYS_RESA_ACCUSES_PAR_JOUR = env_int("NEVARYS_RESA_ACCUSES_PAR_JOUR", 3)
# Commande issue d'une réservation (DEC-274) : préparer et expédier SANS paiement confirmé suppose le paiement à la
# livraison, désactivé tant que la Direction ne l'a pas décidé. Faux : une telle commande attend un paiement.
NEVARYS_RESA_EXPEDITION_SANS_PAIEMENT = env_bool("NEVARYS_RESA_EXPEDITION_SANS_PAIEMENT", False)
# LOT 03 (B-16) : paiement à la livraison SIMULÉ (déclaré, vérifié, rapproché). Démonstration uniquement :
# jamais de paiement marqué réussi, aucun prestataire, aucune dette client. Refusé en production.
NEVARYS_COD_SIMULATION = env_bool("NEVARYS_COD_SIMULATION", False)
# E02-D : catalogue interne des composants (/composants/), sans donnée réelle. Activé seulement en local ; la production
# ne lit aucune variable d'environnement pour ce réglage.
NEVARYS_CATALOGUE_COMPOSANTS = False
# E02-E : étude Quiet Luxury, au choix de la personne qui teste. Imperial Nocturne reste le thème par défaut.
# La variante n'existe qu'en local et, sur demande explicite, en recette (voir production.py) — jamais en production.
NEVARYS_THEMES_ETUDE = False
# Plateformes (beauty, affilier, workshop) dont le thème cible est le défaut ; lu seulement si l'étude est active.
NEVARYS_THEMES_CIBLE = []
# LOT 03 (B-15) : alertes internes par e-mail professionnel (file locale ; vide = aucun envoi). Aucune adresse inventée.
NEVARYS_ALERTES_EMAIL = env("NEVARYS_ALERTES_EMAIL", "")
NEVARYS_PAIEMENT_ATTENTE_MAX_MINUTES = env_int("NEVARYS_PAIEMENT_ATTENTE_MAX_MINUTES", 60)
# Taille technique d'un passage de rapprochement (E02-L) : le reste est traité au passage suivant.
NEVARYS_RAPPROCHEMENT_LOT = env_int("NEVARYS_RAPPROCHEMENT_LOT", 500)
NOTCHPAY_BASE_URL = env("NOTCHPAY_BASE_URL", "https://api.notchpay.co")
NOTCHPAY_PUBLIC_KEY = env("NOTCHPAY_PUBLIC_KEY", "")
NOTCHPAY_PRIVATE_KEY = env("NOTCHPAY_PRIVATE_KEY", "")
NOTCHPAY_HASH_KEY = env("NOTCHPAY_HASH_KEY", "")
NOTCHPAY_DELAI_SECONDES = env_int("NOTCHPAY_DELAI_SECONDES", 10)
# Remboursement API : uniquement après validation du contrat et du bac à sable.
NOTCHPAY_REMBOURSEMENT_API = env("NOTCHPAY_REMBOURSEMENT_API", "0") == "1"
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# --- Courriel ------------------------------------------------------------
DEFAULT_FROM_EMAIL = env("NEVARYS_EMAIL_EXPEDITEUR", "NÉVARYS <ne-pas-repondre@example.com>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL
EMAIL_TIMEOUT = 10

# --- Journalisation ------------------------------------------------------
# Une ligne par événement, sans corps de requête ni donnée client.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "ligne": {
            "class": "core.journal.FormateurUTC",
            "format": "%(asctime)s %(levelname)s [%(id_requete)s] %(name)s %(message)s",
        }
    },
    "filters": {"sans_secret": {"()": "core.journal.FiltreSansSecret"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "ligne", "filters": ["sans_secret"]}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "django.security.DisallowedHost": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "axes": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        # fido2 écrit l'identifiant brut des passkeys en INFO : jamais dans nos journaux.
        "fido2": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}


# --- Comptes clients (D01, validé le 2026-11-27) -----------------------------------------
NEVARYS_CLIENT_OTP_MINUTES = env_int("NEVARYS_CLIENT_OTP_MINUTES", 10)
NEVARYS_CLIENT_OTP_ESSAIS = env_int("NEVARYS_CLIENT_OTP_ESSAIS", 5)
NEVARYS_CLIENT_CONNEXION_ECHECS_MAX = env_int("NEVARYS_CLIENT_CONNEXION_ECHECS_MAX", 5)
NEVARYS_CLIENT_CONNEXION_FENETRE_MIN = env_int("NEVARYS_CLIENT_CONNEXION_FENETRE_MIN", 15)
NEVARYS_CLIENT_INACTIVITE_MINUTES = env_int("NEVARYS_CLIENT_INACTIVITE_MINUTES", 60)

# --- Limitation de débit (E02-A A02) -------------------------------------------------------
# Clé HMAC dédiée (≥ 32 octets en production, générée hors dépôt, jamais versionnée). Vide : repli dérivé de
# SECRET_KEY avec un contexte propre (dev, test, recette). Rotation : NEVARYS_CLE_LIMITES devient la nouvelle clé,
# l'ancienne passe dans NEVARYS_CLE_LIMITES_PRECEDENTE (lecture seule) pendant au moins la plus longue fenêtre.
NEVARYS_CLE_LIMITES = env("NEVARYS_CLE_LIMITES", "")
NEVARYS_CLE_LIMITES_PRECEDENTE = env("NEVARYS_CLE_LIMITES_PRECEDENTE", "")
# Rotation de DJANGO_SECRET_KEY : anciennes clés (séparées par des virgules) utilisées UNIQUEMENT pour reconnaître les
# codes de cartes cadeaux déjà distribués. Elles ne signent ni sessions ni jetons (≠ SECRET_KEY_FALLBACKS).
NEVARYS_ANCIENNES_CLES_CARTES = [c for c in env("NEVARYS_ANCIENNES_CLES_CARTES", "").split(",") if c]
# Compteurs à empreinte SHA-256 héritée : lecture seule jusqu'à cette date (ISO 8601 avec fuseau), puis ignorés.
NEVARYS_LIMITES_HERITAGE_JUSQU = env("NEVARYS_LIMITES_HERITAGE_JUSQU", "")
# Ne peut être désactivée en production (forcée à True dans production.py). Usage de test uniquement ailleurs.
NEVARYS_LIMITES_ACTIVES = env_bool("NEVARYS_LIMITES_ACTIVES", True)
# Seuils EXPÉRIMENTAUX (E01-H, approuvés « pour expérimentation » le 2026-12-19, A-F5) : fenêtre fixe en minutes.
# Non approuvés pour la production ; à calibrer par mesure dans un environnement isolé (voir rapport A02).
NEVARYS_DEBIT = {
    "devis": {"fenetre_min": 10, "ip": 120, "jeton": 60},
    "box_valider": {"fenetre_min": 10, "ip": 120, "jeton": 60},
    "creer": {"fenetre_min": 10, "ip": 30, "jeton": 10, "contact": 10},
    "commande": {"fenetre_min": 10, "ip": 30, "session": 10},
}
# V03 : politique de panne unique et fermée (503 sans effet), toutes opérations confondues. Aucun compartiment local.
# Époque de configuration (V03-01) : incrémentée à chaque rotation de NEVARYS_CLE_LIMITES (voir la procédure).
NEVARYS_EPOQUE_LIMITES = env_int("NEVARYS_EPOQUE_LIMITES", 1)
# Barrière de configuration : vérifiée à chaque lot. Imposée en production (nevarys/settings/production.py).
NEVARYS_VERIFIER_CONFIGURATION_LIMITES = env_bool("NEVARYS_VERIFIER_CONFIGURATION_LIMITES", False)
# Budget global de lignes d'identités admises (V03-02). Au-delà : 503, sans nouvelle identité. 0 = sans plafond.
NEVARYS_LIMITES_BUDGET_LIGNES = env_int("NEVARYS_LIMITES_BUDGET_LIGNES", 500000)

# LOT 04 : espace affilié (identité distincte des clients et de WORKSHOP). Paramètres pilotes, non définitifs.
NEVARYS_AFFILIE_ECHECS_MAX = env_int("NEVARYS_AFFILIE_ECHECS_MAX", 5)
NEVARYS_AFFILIE_FENETRE_MIN = env_int("NEVARYS_AFFILIE_FENETRE_MIN", 15)
NEVARYS_AFFILIE_INACTIVITE_MINUTES = env_int("NEVARYS_AFFILIE_INACTIVITE_MINUTES", 30)
NEVARYS_AFFILIE_REAUTH_MINUTES = env_int("NEVARYS_AFFILIE_REAUTH_MINUTES", 10)
NEVARYS_AFFILIE_CANDIDATURES_PAR_RESEAU = env_int("NEVARYS_AFFILIE_CANDIDATURES_PAR_RESEAU", 5)
# E02 V02 : second facteur (TOTP) obligatoire pour les affiliés ACTIFS. La production refuse de démarrer sans lui.
NEVARYS_AFFILIE_MFA_OBLIGATOIRE = env_bool("NEVARYS_AFFILIE_MFA_OBLIGATOIRE", True)
# Durée de validité d'une demande de réinitialisation du second facteur, approuvée par une autre personne (R-123).
NEVARYS_REINIT_2F_DELAI_H = env_int("NEVARYS_REINIT_2F_DELAI_H", 24)
# PRÉPARÉ, inactif : code envoyé à l'adresse vérifiée avant la première association (exige un canal réel).
NEVARYS_AFFILIE_ENROLEMENT_RENFORCE = env_bool("NEVARYS_AFFILIE_ENROLEMENT_RENFORCE", False)
# LOT 05 (R-53) : canal des messages d'affiliés. « aucun » = rien n'est envoyé (aucun canal réel n'est branché) ;
# « simule » = boîte locale en mémoire (développement, tests, démonstration isolée seulement).
NEVARYS_AFFILIE_CANAL = env("NEVARYS_AFFILIE_CANAL", "aucun")
# LOT 05 : affichage des commissions SIMULÉES dans l'espace affilié (désactivé ; local et démonstration seulement).
NEVARYS_COMMISSIONS_AFFILIES_SIMULATION = env_bool("NEVARYS_COMMISSIONS_AFFILIES_SIMULATION", False)
# LOT 07 (R-63) : un compte WORKSHOP non rattaché à une personne ne décide rien de financier (imposé en production).
NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE = env_bool("NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE", False)
# LOT 07 : hypothèses de sûreté (non commerciales, configurables) — péremption des demandes sensibles et plafond
# d'attributions manuelles par personne et par 24 h.
NEVARYS_EXPIRATION_DEMANDE_SENSIBLE_JOURS = env_int("NEVARYS_EXPIRATION_DEMANDE_SENSIBLE_JOURS", 7)
NEVARYS_ATTRIBUTIONS_MANUELLES_PAR_JOUR = env_int("NEVARYS_ATTRIBUTIONS_MANUELLES_PAR_JOUR", 30)
NEVARYS_ENVOIS_CODE_PAR_JOUR = env_int(
    "NEVARYS_ENVOIS_CODE_PAR_JOUR", 5
)  # codes de vérification de bénéficiaire / 24 h
NEVARYS_RAPPROCHEMENT_LIMITE = env_int(
    "NEVARYS_RAPPROCHEMENT_LIMITE", 1500
)  # lot de commissions contrôlées une à une (R-64)
NEVARYS_PAYOUT_ADAPTATEUR = "simule"  # LOT 06 : seul le simulateur local existe (aucun prestataire réel)
NEVARYS_RETRAITS_SIMULATION = env_bool("NEVARYS_RETRAITS_SIMULATION", False)  # LOT 06 : affichage simulé aux affiliés
NEVARYS_PAYOUT_SECRET_SIMULE = env(
    "NEVARYS_PAYOUT_SECRET_SIMULE", ""
)  # secret FICTIF du simulateur (jamais dans le dépôt)
NEVARYS_AFFILIE_SESSION_MAX_HEURES = env_int("NEVARYS_AFFILIE_SESSION_MAX_HEURES", 12)  # R-59 : durée absolue
# Durées de conservation : 0 = non défini (rien n'est effacé). À fixer après validation juridique.
NEVARYS_CLIENT_CONSERVATION_COMMANDES_JOURS = env_int("NEVARYS_CLIENT_CONSERVATION_COMMANDES_JOURS", 0)
# Tables de blocage de connexion (identifiant, adresse IP) : 0 = conservées, tant que la durée n'est pas validée.
NEVARYS_JOURNAUX_CONNEXION_JOURS = env_int("NEVARYS_JOURNAUX_CONNEXION_JOURS", 0)

# --- Avis clients (D03) ------------------------------------------------------------------
NEVARYS_AVIS_MINIMUM_MOYENNE = env_int(
    "NEVARYS_AVIS_MINIMUM_MOYENNE", 3
)  # avis publiés requis pour afficher une moyenne

# Jeton d'accès de l'application (D04) : durée de vie en jours.
NEVARYS_CLIENT_JETON_JOURS = env_int("NEVARYS_CLIENT_JETON_JOURS", 30)

# Assistant IA (D04) : préparé, AUCUN fournisseur actif. Valeur vide = « aucun ». Activation : autorisation distincte.
NEVARYS_ASSISTANT_FOURNISSEUR = env("NEVARYS_ASSISTANT_FOURNISSEUR", "")

# --- CRM (D02) : seuils d'analyse, jamais un avantage commercial (D07 reste soumis à validation des marges) ---
NEVARYS_CRM_SEUIL_VIP = env_int(
    "NEVARYS_CRM_SEUIL_VIP", 250_000
)  # FCFA payés sur 12 mois (aligné sur le niveau Gold de D07)
NEVARYS_CRM_FIDELE_COMMANDES = env_int("NEVARYS_CRM_FIDELE_COMMANDES", 3)
NEVARYS_CRM_NOUVEAU_JOURS = env_int("NEVARYS_CRM_NOUVEAU_JOURS", 30)
NEVARYS_CRM_INACTIF_JOURS = env_int("NEVARYS_CRM_INACTIF_JOURS", 180)

# --- Après-vente (D17) : délais et documents soumis à validation juridique/fiscale ---
# 0 = délai non défini : aucune limite appliquée, texte provisoire
NEVARYS_RETOUR_JOURS = env_int("NEVARYS_RETOUR_JOURS", 0)
NEVARYS_FACTURE_DEFINITIVE = env_bool("NEVARYS_FACTURE_DEFINITIVE", False)  # faux : justificatif marqué « provisoire »

# --- Abonnements à renouvellement manuel (D05) ---
NEVARYS_ABONNEMENT_GRACE_JOURS = env_int(
    "NEVARYS_ABONNEMENT_GRACE_JOURS", 7
)  # suspension automatique si l'échéance reste impayée

# --- Promotions (D06) : paramètres de recette, modifiables, jamais une activation commerciale ---
NEVARYS_PROMO_SEUIL_VALIDATION = env_int("NEVARYS_PROMO_SEUIL_VALIDATION", 20)  # % au-delà duquel la Direction valide
NEVARYS_PROMO_ESSAIS_CODE = env_int("NEVARYS_PROMO_ESSAIS_CODE", 10)  # essais de code par IP et par 10 minutes

# Cartes cadeaux (D09) : valeurs de recette, validité sous réserve de validation juridique.
NEVARYS_CARTE_VALIDITE_MOIS = 12
NEVARYS_CARTE_ESSAIS_CODE = 10  # recherches de code par heure et par adresse IP

# Messagerie (D10) : pièces jointes privées (JPEG, PNG, PDF ; 5 Mo), hors de l'espace public.
NEVARYS_PIECES_ROOT = Path(env("NEVARYS_PIECES_ROOT", str(BASE_DIR / "var" / "pieces")))
NEVARYS_PIECE_MAX_OCTETS = 5 * 1024 * 1024
NEVARYS_PIECES_MAX_PAR_MESSAGE = 3
NEVARYS_MESSAGES_PAR_HEURE = 6  # ouvertures de conversation par heure et par adresse IP

# Contenus éditoriaux (D11) : vidéos hébergées par NÉVARYS (MP4 ou WebM), hors espace public, servies avec Range.
NEVARYS_VIDEOS_ROOT = Path(env("NEVARYS_VIDEOS_ROOT", str(BASE_DIR / "var" / "videos")))
NEVARYS_VIDEO_MAX_OCTETS = 80 * 1024 * 1024

# Rapports (D12) : fichiers générés, privés, servis aux seules personnes autorisées.
NEVARYS_RAPPORTS_ROOT = Path(env("NEVARYS_RAPPORTS_ROOT", str(BASE_DIR / "var" / "rapports")))

# Politique de versions de l'appli mobile (GET /api/app/config) : sous le minimum, elle invite à mettre à jour.
NEVARYS_APP_VERSION_MIN = env("NEVARYS_APP_VERSION_MIN", "1.0.0")
NEVARYS_APP_VERSION_LATEST = env("NEVARYS_APP_VERSION_LATEST", "1.0.0")
