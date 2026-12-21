# Multi-stage production Dockerfile for Zoho Catalyst AppSail (linux/amd64)
# Build explicitly with: docker buildx build --platform linux/amd64 -t advisior-backend:<sha> --load backend

FROM python:3.11-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /build

COPY requirements.prod.txt .
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install -r requirements.prod.txt \
    && /opt/venv/bin/pip uninstall -y pip setuptools wheel || true \
    && /opt/venv/bin/python -m compileall -q -f /opt/venv/lib/python3.11/site-packages

FROM python:3.11-slim AS runtime

ARG GIT_SHA=unknown
ARG BUILD_TIME=unknown

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    GIT_SHA=${GIT_SHA} \
    BUILD_TIME=${BUILD_TIME}

RUN groupadd --system appuser \
    && useradd --system --gid appuser --home-dir /app --shell /sbin/nologin appuser

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=appuser:appuser app /app/app
# Precompile app bytecode at build time so runtime never writes .pyc files under /app
RUN python -m compileall -q -f /app/app && chown -R appuser:appuser /app/app

USER appuser

EXPOSE 9000

CMD ["sh", "-c", "exec /opt/venv/bin/uvicorn app.bootstrap:app --host 0.0.0.0 --port ${X_ZOHO_CATALYST_LISTEN_PORT:-9000}"]
