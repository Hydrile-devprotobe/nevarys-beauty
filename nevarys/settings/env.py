"""Lecture typée des variables d'environnement, sans dépendance externe.

Les valeurs ne sont jamais journalisées : les messages d'erreur citent
seulement le nom des variables manquantes ou invalides.
"""

import os
from urllib.parse import unquote, urlsplit

from django.core.exceptions import ImproperlyConfigured


def env(name, default=None):
    value = os.environ.get(name)
    return default if value is None or value == "" else value


def env_bool(name, default=False):
    value = env(name)
    if value is None:
        return default
    if value.lower() in {"1", "true", "yes", "oui", "on"}:
        return True
    if value.lower() in {"0", "false", "no", "non", "off"}:
        return False
    raise ImproperlyConfigured(f"{name} doit valoir 1/0, true/false ou oui/non.")


def env_int(name, default):
    value = env(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ImproperlyConfigured(f"{name} doit être un entier.") from exc


def env_list(name, default=()):
    value = env(name)
    if value is None:
        return list(default)
    return [item.strip().lower() for item in value.split(",") if item.strip()]


def database_from_env(default_url=None):
    """Construit DATABASES['default'] depuis DATABASE_URL ou POSTGRES_*."""
    url = env("DATABASE_URL", default_url)
    if url:
        parts = urlsplit(url)
        if parts.scheme not in {"postgres", "postgresql"}:
            raise ImproperlyConfigured("DATABASE_URL doit utiliser le schéma postgres://.")
        name = parts.path.lstrip("/")
        config = {
            "NAME": unquote(name),
            "USER": unquote(parts.username or ""),
            "PASSWORD": unquote(parts.password or ""),
            "HOST": parts.hostname or "",
            "PORT": str(parts.port or "5432"),
        }
    else:
        config = {
            "NAME": env("POSTGRES_DB", ""),
            "USER": env("POSTGRES_USER", ""),
            "PASSWORD": env("POSTGRES_PASSWORD", ""),
            "HOST": env("POSTGRES_HOST", ""),
            "PORT": env("POSTGRES_PORT", "5432"),
        }
    return {
        "ENGINE": "django.db.backends.postgresql",
        **config,
        "CONN_MAX_AGE": env_int("DB_CONN_MAX_AGE", 60),
        "CONN_HEALTH_CHECKS": True,
        # La connexion s'authentifie par mot de passe (SCRAM) : libpq ne doit jamais appeler son code GSSAPI embarqué.
        "OPTIONS": {
            "connect_timeout": env_int("DB_CONNECT_TIMEOUT", 5),
            "gssencmode": "disable",
            "require_auth": "!gss,!sspi",
        },
    }


def ajouter_alias_proprietaire(databases):
    """R-61 : alias « proprietaire » (migrations et maintenance) si DATABASE_URL_PROPRIETAIRE est défini. L'identité
    « default » est alors celle du rôle applicatif de moindre privilège ; `manage.py migrate --database
    proprietaire`."""
    url = env("DATABASE_URL_PROPRIETAIRE")
    if not url:
        return databases
    parts = urlsplit(url)
    if parts.scheme not in {"postgres", "postgresql"}:
        raise ImproperlyConfigured("DATABASE_URL_PROPRIETAIRE doit utiliser le schéma postgres://.")
    databases["proprietaire"] = {
        **databases["default"],
        "NAME": unquote(parts.path.lstrip("/")),
        "USER": unquote(parts.username or ""),
        "PASSWORD": unquote(parts.password or ""),
        "HOST": parts.hostname or "",
        "PORT": str(parts.port or "5432"),
    }
    return databases
