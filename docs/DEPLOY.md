# Backend Deployment Guide — Zoho Catalyst AppSail (`docs/DEPLOY.md`)

> [!IMPORTANT]
> **Status:** Pre-deployment RC prep (`main`). **No cloud service has been touched yet**, and Docker image measurements remain **PENDING** until the `scripts/collect_results.py` hard GATE passes.

## 1. Verified Zoho Catalyst AppSail Custom Runtime Constraints

Facts verified from official Zoho Catalyst AppSail documentation (`catalyst.zoho.com`):

| Constraint | Value | Advisior Implementation |
| --- | --- | --- |
| **Dynamic listening port** | `X_ZOHO_CATALYST_LISTEN_PORT` env var | Exec-form `CMD ["sh","-c","exec uvicorn app.main:app --host 0.0.0.0 --port ${X_ZOHO_CATALYST_LISTEN_PORT:-9000}"]` |
| **Container startup timeout** | **10 seconds** (process killed if port not bound) | `crops.json` rules load synchronously (~5 ms); ML model, KB index, DB check, and `startup_validate()` run in a non-blocking background task inside `lifespan` (`STARTUP_VALIDATE_TIMEOUT_SECONDS=3.0`). Target listen time: **`< 5 s`**. |
| **HTTP request timeout** | **30 seconds** | `ASK_OVERALL_TIMEOUT_SECONDS=20.0`, `PROVIDER_TIMEOUT_SECONDS=15.0`, Ask returns `503 warming_up` + `Retry-After: 3` if KB is still loading after `3.0 s`. |
| **Default container disk** | **256 MB** (ephemeral) | `backend/app/data` is `16.83 MB` (`44` files). Recommend raising AppSail disk above `256 MB` — exact recommendation recorded after image & load measurement below. |
| **Architecture** | `linux/amd64` | Build explicitly with `docker buildx build --platform linux/amd64`. |

## 2. Persistence & Pilot Guardrail (`CatalystDataStoreAdapter` Deferred for RC1)

- `backend/app/services/storage.py` currently implements `SQLiteStorageAdapter` only.
- **`CatalystDataStoreAdapter` is deferred for `v1.0.0-rc1` only** and must be implemented & tested against Development after Deploy 2 and before any promotion to Production.
- When `APP_ENV=production` and `PERSISTENT_STORE_VERIFIED=false`:
  - `POST /v1/feedback` does **not** write to ephemeral SQLite and returns `stored: false` with `"Not stored in this pilot until persistent storage (Catalyst Data Store) is verified."`.
  - `GET /v1/stats` returns `HTTP 503` (disabled).
  - Web Push scheduling remains inactive (`push_effectively_enabled=false`).

## 3. Production Environment Configuration

- Use `backend/.env.production.example` as the template for runtime env vars (never bake `.env` into Docker images; never pass local dev `backend/.env` to RC/production containers).
- Every feature flag defaults to **`false`** (`WHATSAPP_ENABLED`, `EXPERT_REVIEW_ENABLED`, `SENTRY_ENABLED`, `SATELLITE_NDVI_ENABLED`, `PERSISTENT_STORE_VERIFIED`, `DEBUG_TOOLS`).
- Startup **fails closed** (`RuntimeError`) if `WHATSAPP_ENABLED=true` without all required Twilio or Meta credential & signature-verification secrets.

## 4. Measured Container Metrics (`v1.0.0-rc1`)

> Metrics are recorded strictly after `scripts/collect_results.py` reports **READY** and the `linux/amd64` image is built and benchmarked locally.

| Metric | Value | Notes |
| --- | --- | --- |
| Git SHA / Tag | PENDING | Tagged `v1.0.0-rc1` after gate PASS |
| Image size (`linux/amd64`) | PENDING | Multi-stage `python:3.11-slim` + `requirements.prod.txt` |
| Listen time (`< 5 s` target) | PENDING | Measured to first `GET /health` `200 OK` |
| Full warm-up time (`/ready`) | PENDING | `rules`, `model`, `kb`, `db`, `provider_validation` |
| Idle memory | PENDING | `docker stats --no-stream` |
| Load-test peak memory | PENDING | `scripts/run_load_test.py` (50 concurrent users) |
| Recommended AppSail RAM / Disk | PENDING | Above `256 MB` default disk |
| Rollback tarball path (outside repo) | PENDING | `docker save` outside `C:\dev\advisior` |

## 5. Build, Scan & Rollback Commands (Run Only After Gate PASS)

```bash
docker buildx build --platform linux/amd64 -t advisior-backend:<sha> -t advisior-backend:v1.0.0-rc1 --load backend
docker history advisior-backend:<sha>
# Export filesystem scan via zricethezav/gitleaks
docker run --rm --env-file <prod-env-file> -e X_ZOHO_CATALYST_LISTEN_PORT=9000 -p 9000:9000 advisior-backend:v1.0.0-rc1
docker save -o C:\dev\advisior-backend-v1.0.0-rc1.tar advisior-backend:v1.0.0-rc1
```
