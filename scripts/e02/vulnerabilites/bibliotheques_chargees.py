"""Lancé DANS l'image : importe toute l'application, puis liste les bibliothèques partagées réellement chargées."""

import os
import sys

sys.path.insert(0, "/app")
os.chdir("/app")

import django  # noqa: E402

django.setup()

import ssl  # noqa: E402
import zlib  # noqa: E402, F401

import cryptography  # noqa: E402, F401
import fido2  # noqa: E402, F401
import gunicorn.app.base  # noqa: E402, F401
import gunicorn.workers.gthread  # noqa: E402, F401
import gunicorn.workers.sync  # noqa: E402, F401
import PIL.Image  # noqa: E402
import psycopg  # noqa: E402, F401
import qrcode  # noqa: E402, F401
from django.core.wsgi import get_wsgi_application  # noqa: E402
from django.urls import get_resolver  # noqa: E402

for urlconf in ("nevarys.urls_beauty", "nevarys.urls_workshop"):
    assert get_resolver(urlconf).url_patterns
get_wsgi_application()
ssl.create_default_context()
PIL.Image.init()
with open("/proc/self/maps") as cartes:
    print("\n".join(sorted({ligne.split()[-1] for ligne in cartes if ".so" in ligne and len(ligne.split()) >= 6})))
