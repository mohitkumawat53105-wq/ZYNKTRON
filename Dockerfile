# MavRoutiq image — API plus the built React dashboard, one container.
# Reproducible: the API stage installs the exact environment validated by
# the test suite (requirements.lock.txt). Build context is the repository root.
#
# Stage 1 builds frontend/dist; stage 2 serves it from FastAPI, so a single
# `docker run -p 8000:8000` (or one PaaS web service) is a complete website:
# UI and API on one origin, refresh works on every deep link.

# ── Stage 1: React dashboard ────────────────────────────────────────
FROM node:22-slim AS frontend

WORKDIR /build/frontend

# Dependencies first for layer caching: install from the lock file only.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

# Build inputs: entry page, bundler/ts/tailwind configs, static assets, source.
COPY frontend/index.html frontend/vite.config.ts frontend/postcss.config.js ./
COPY frontend/tsconfig.json frontend/tsconfig.app.json frontend/tsconfig.node.json ./
COPY frontend/tailwind.config.ts ./
COPY frontend/public ./public
COPY frontend/src ./src

# VITE_API_BASE_URL stays unset: production builds default to same-origin
# API calls, which is what lets one port serve UI + API without CORS.
RUN npm run build

# ── Stage 2: API runtime ────────────────────────────────────────────
FROM python:3.14-slim

WORKDIR /srv/mavroutiq

# Dependencies first for layer caching. The lock file is a full pip freeze,
# so the image matches the development environment byte-for-byte.
COPY requirements.lock.txt ./
RUN pip install --no-cache-dir -r requirements.lock.txt

# Non-root runtime. The account must exist before COPY --chown can resolve
# it by name. data/ must stay writable (SQLite creates the database, WAL and
# shm files next to the baked-in evaluation reports).
RUN useradd --create-home --uid 10001 mavroutiq \
    && mkdir -p /srv/mavroutiq/data

# Application code plus the read-only assets the API serves:
#   data/evaluation/  -> Experiments page (real benchmark reports)
#   models/           -> trained classifier (falls back to rules if absent)
COPY --chown=mavroutiq:mavroutiq app/ ./app/
COPY --chown=mavroutiq:mavroutiq data/evaluation/ ./data/evaluation/
COPY --chown=mavroutiq:mavroutiq models/ ./models/

# The built dashboard. app/main.py serves frontend/dist when present, with an
# index.html fallback (and an Accept-based shell middleware) so browser refresh
# works on deep links such as /playground or /history.
COPY --from=frontend --chown=mavroutiq:mavroutiq /build/frontend/dist ./frontend/dist

RUN chmod 777 /srv/mavroutiq/data

ENV API_HOST=0.0.0.0 \
    API_PORT=8000 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

USER mavroutiq
EXPOSE 8000

# /health is always unauthenticated, so probes work with auth enabled too.
# PORT-aware: PaaS hosts (Render) inject $PORT and probe that port; plain
# `docker run` keeps the 8000 default.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT', '8000'), timeout=4)"

# UVICORN_ROOT_PATH is set by docker-compose (traffic arrives at /api via
# nginx). Left unset here so `docker run` without a proxy behaves normally.
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
