# RouteLLM API image.
# Reproducible: installs the exact environment validated by the test suite
# (requirements.lock.txt). Build context is the repository root.
FROM python:3.14-slim

WORKDIR /srv/routellm

# Dependencies first for layer caching. The lock file is a full pip freeze,
# so the image matches the development environment byte-for-byte.
COPY requirements.lock.txt ./
RUN pip install --no-cache-dir -r requirements.lock.txt

# Application code plus the read-only assets the API serves:
#   data/evaluation/  -> Experiments page (real benchmark reports)
#   models/           -> trained classifier (falls back to rules if absent)
COPY --chown=routellm:routellm app/ ./app/
COPY --chown=routellm:routellm data/evaluation/ ./data/evaluation/
COPY --chown=routellm:routellm models/ ./models/

# Non-root runtime. data/ must stay writable (SQLite creates the database,
# WAL and shm files next to the baked-in evaluation reports), everything
# else is read-only.
RUN useradd --create-home --uid 10001 routellm \
    && chmod 777 /srv/routellm/data

ENV API_HOST=0.0.0.0 \
    API_PORT=8000 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

USER routellm
EXPOSE 8000

# /health is always unauthenticated, so probes work with auth enabled too.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

# UVICORN_ROOT_PATH is set by docker-compose (traffic arrives at /api via
# nginx). Left unset here so `docker run` without a proxy behaves normally.
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
