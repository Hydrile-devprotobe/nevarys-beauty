"""Application WSGI servie par Gunicorn (réglages de production par défaut)."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "nevarys.settings.production")

application = get_wsgi_application()
