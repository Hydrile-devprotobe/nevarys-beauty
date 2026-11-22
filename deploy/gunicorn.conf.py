"""Gunicorn pour la VM 2 vCPU / 4 Go : workers synchrones, mémoire bornée."""

import os

bind = os.environ.get("GUNICORN_BIND", "0.0.0.0:8000")
workers = int(os.environ.get("GUNICORN_WORKERS", "2"))
threads = 1
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "30"))
graceful_timeout = 20
keepalive = 5
max_requests = 1000
max_requests_jitter = 100
worker_tmp_dir = "/dev/shm"  # noqa: S108 — battements des workers en mémoire (recommandation Gunicorn en conteneur)
# Seul Caddy, sur le réseau privé Compose, joint Gunicorn.
forwarded_allow_ips = os.environ.get("GUNICORN_FORWARDED_ALLOW_IPS", "*")
accesslog = "-"
errorlog = "-"
# Chemin sans chaîne de requête ; jetons de suivi masqués (core/journal_gunicorn.py).
logger_class = "core.journal_gunicorn.JournalSansSecret"
access_log_format = '%(h)s "%(m)s %(U)s %(H)s" %(s)s %(B)s %(M)sms host=%({host}i)s'
