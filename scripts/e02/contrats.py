"""Photographie des contrats (E02 V02 §1) : routes, modèles, migrations, permissions, commandes.

Usage : DJANGO_SETTINGS_MODULE=nevarys.settings.test python scripts/e02/contrats.py > contrats.json
Sert à montrer qu'un déplacement de code ne change aucune interface : comparer deux sorties."""

import inspect
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import django  # noqa: E402

django.setup()

from django.apps import apps  # noqa: E402
from django.core.management import get_commands  # noqa: E402
from django.db.migrations.loader import MigrationLoader  # noqa: E402
from django.urls import URLResolver, get_resolver  # noqa: E402


def routes(urlconf):
    def parcourir(motifs, prefixe, espace):
        for m in motifs:
            if isinstance(m, URLResolver):
                yield from parcourir(m.url_patterns, prefixe + str(m.pattern), m.namespace or espace)
            else:
                vue = inspect.unwrap(m.callback)
                vue = getattr(vue, "view_class", vue)
                methodes = [
                    c.cell_contents
                    for c in (getattr(m.callback, "__closure__", None) or ())
                    if isinstance(c.cell_contents, list)
                ]
                yield {
                    "route": prefixe + str(m.pattern),
                    "nom": f"{espace}:{m.name}" if espace else m.name,
                    "vue": getattr(vue, "__name__", type(vue).__name__),
                    "csrf_exempte": bool(getattr(m.callback, "csrf_exempt", False)),
                    "methodes": methodes[:1],
                }

    return sorted(parcourir(get_resolver(urlconf).url_patterns, "", ""), key=lambda r: (r["route"], str(r["nom"])))


print(
    json.dumps(
        {
            "routes_beauty": routes("nevarys.urls_beauty"),
            "routes_workshop": routes("nevarys.urls_workshop"),
            "applications": sorted(a.label for a in apps.get_app_configs()),
            "modeles": {
                m._meta.label: sorted(f"{f.name}:{type(f).__name__}" for f in m._meta.get_fields())
                for m in apps.get_models()
            },
            "permissions": sorted(
                f"{m._meta.label}.{code}" for m in apps.get_models() for code, _n in m._meta.permissions
            ),
            "migrations": sorted(f"{a}.{n}" for a, n in MigrationLoader(None).disk_migrations),
            "commandes": sorted(c for c, app in get_commands().items() if not app.startswith("django")),
        },
        ensure_ascii=False,
        indent=1,
    )
)
