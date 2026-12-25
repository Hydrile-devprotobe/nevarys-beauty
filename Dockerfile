# syntax=docker/dockerfile:1.7
# Image NÉVARYS : construite et testée en CI, déployée par digest.
# Cibles : « runtime » (production, recette) et « dev » (Compose local).

# Debian 13, épinglée par empreinte (E02 partie 03 V02, A-M2). Retour arrière : release précédente par digest.
ARG PYTHON_IMAGE=python:3.13-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

# --- Dépendances --------------------------------------------------------
FROM ${PYTHON_IMAGE} AS deps
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Autorité de certification facultative (proxy d'entreprise) :
#   docker build --secret id=ca_bundle,src=/chemin/ca.pem …
RUN --mount=type=secret,id=ca_bundle,required=false \
    if [ -f /run/secrets/ca_bundle ]; then export PIP_CERT=/run/secrets/ca_bundle; fi; \
    pip install --no-cache-dir uv==0.11.32
COPY pyproject.toml uv.lock ./
RUN --mount=type=secret,id=ca_bundle,required=false --mount=type=cache,target=/root/.cache/uv \
    if [ -f /run/secrets/ca_bundle ]; then export SSL_CERT_FILE=/run/secrets/ca_bundle; fi; \
    uv sync --frozen --no-dev --no-install-project

# --- Construction : code et statiques ------------------------------------
FROM deps AS build
COPY . .
RUN DJANGO_SETTINGS_MODULE=nevarys.settings.build /opt/venv/bin/python manage.py collectstatic --noinput \
    && /opt/venv/bin/python -m compileall -q accounts campaigns catalog core inventory media nevarys operations orders payments storefront workshop \
    && chmod -R a+rX,go-w /app

# --- Développement local -------------------------------------------------
FROM deps AS dev
RUN --mount=type=secret,id=ca_bundle,required=false --mount=type=cache,target=/root/.cache/uv \
    if [ -f /run/secrets/ca_bundle ]; then export SSL_CERT_FILE=/run/secrets/ca_bundle; fi; \
    uv sync --frozen --no-install-project
ENV PATH=/opt/venv/bin:$PATH DJANGO_SETTINGS_MODULE=nevarys.settings.local
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# --- Production ----------------------------------------------------------
FROM ${PYTHON_IMAGE} AS runtime
ARG NEVARYS_COMMIT=inconnu
ENV NEVARYS_COMMIT=${NEVARYS_COMMIT}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH=/opt/venv/bin:$PATH \
    DJANGO_SETTINGS_MODULE=nevarys.settings.production
RUN groupadd --system --gid 10001 nevarys && useradd --system --uid 10001 --gid nevarys --home-dir /app nevarys \
    && mkdir -p /data/medias /data/medias-public && chown nevarys:nevarys /data/medias /data/medias-public
# Adaptateur local (recette) : espaces privé et public sur deux volumes.
# En production : Cloud Storage (NEVARYS_MEDIA_STOCKAGE=media.stockage.StockageGCS).
ENV NEVARYS_MEDIA_ROOT=/data/medias NEVARYS_MEDIA_PUBLIC_ROOT=/data/medias-public
VOLUME ["/data/medias", "/data/medias-public"]
WORKDIR /app
COPY --from=deps /opt/venv /opt/venv
COPY --from=build --chown=root:root /app /app
USER nevarys:nevarys
EXPOSE 8000
# Sonde locale : l'hôte « localhost » ne sert que /healthz et /readyz.
HEALTHCHECK --interval=30s --timeout=4s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen(u.Request('http://127.0.0.1:8000/healthz', headers={'Host': 'localhost'}), timeout=3)"]
CMD ["gunicorn", "--config", "deploy/gunicorn.conf.py", "nevarys.wsgi"]
