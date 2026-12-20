# Backend Deployment Guide — Zoho Catalyst AppSail (`docs/DEPLOY.md`)

> [!IMPORTANT]
> **Status:** Pre-deployment RC prep (`main`). **No cloud service has been touched, NO `v1.0.0-rc1` tag, NO tarball yet.** Production/RC image build waits strictly for `scripts/collect_results.py` to print `READY` on a clean commit and for confirmation of Catalyst AppSail's selectable Disk cap.

## 1. Verified Zoho Catalyst AppSail Custom Runtime Constraints

Facts verified from official Zoho Catalyst AppSail documentation (`catalyst.zoho.com`):

| Constraint | Value | Advisior Implementation |
| --- | --- | --- |
| **Dynamic listening port** | `X_ZOHO_CATALYST_LISTEN_PORT` env var | Exec-form `CMD ["sh","-c","exec uvicorn app.bootstrap:app --host 0.0.0.0 --port ${X_ZOHO_CATALYST_LISTEN_PORT:-9000}"]` |
| **Container startup timeout** | **10 seconds** (process killed if port not bound) | `app.bootstrap:app` (minimal stdlib ASGI shell) binds immediately and answers `GET /health` (`200`) and `GET /ready` (`warming_up`). `app.main:app` imports in a background thread; `crops.json` loads synchronously once imported; ML/KB/DB/`startup_validate()` run in background warm-up. |
| **HTTP request timeout** | **30 seconds** | `ASK_OVERALL_TIMEOUT_SECONDS=20.0`, `PROVIDER_TIMEOUT_SECONDS=15.0`, Open-Meteo insights deadline `20.0 s`, Ask returns `503 warming_up` + `Retry-After: 3` if KB is still loading after `3.0 s`. |
| **RAM options** | `128, 256, 512 (default), 1024, 2048 MB` | Recommend **`1024 MB`** RAM (measured idle `146–154 MiB` inside `512 MB` cap). |
| **Default container disk** | **`256 MB`** (ephemeral; modifiable in Console → Configurations → App Execution Settings) | **Remaining unknown:** exact maximum selectable Disk option in Catalyst India DC Console UI (must confirm `>= 1024 MB` is selectable!). |
| **Idle scale-down window** | **`~5 min`** (inferred from docs; cold start incurred after scale-down) | **Remaining unknown:** exact image pull time on Catalyst India DC cold nodes. |
| **Config file** | `catalyst.json` only (no `app-config.json` for container image) | Zero secrets in `catalyst.json`, Dockerfile, or image. |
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
- `DB_PATH` points to writable ephemeral `/tmp/advisior.db` (does not survive scale-down).
- Planned `FRONTEND_ORIGIN`: `https://advisior.pages.dev` (unallocated publicly at last check).

## 4. Import Profile (`python -X importtime -c "import app.main"`, Before Lazy Imports)

Measured locally before moving heavy ML/stats imports into functions/warm-up:

| Rank | Top Cumulative Import | Cumulative (ms) | Top Self Import | Self (ms) |
| ---: | --- | ---: | --- | ---: |
| 1 | `app.main` | `14,418.38` | `scipy.stats._resampling` | `1,096.26` |
| 2 | `app.routers.ask` | `8,636.97` | `app.main` | `423.56` |
| 3 | `app.services.ask` | `8,214.40` | `scipy.stats._stats_py` | `272.85` |
| 4 | `app.services.insights` | `8,149.76` | `scipy.stats._continuous_distns` | `227.90` |
| 5 | `app.services.season_risk` | `8,132.32` | `app.schemas` | `191.98` |
| 6 | `sklearn` | `6,300.02` | `scipy.special._support_alternative_backends` | `166.71` |
| 7 | `sklearn.base` | `6,269.86` | `scipy.ndimage._support_alternative_backends` | `159.35` |
| 8 | `sklearn.utils.validation` | `5,600.42` | `aiohttp.connector` | `157.23` |
| 9 | `scipy.stats` | `4,038.41` | `app.routers.community` | `150.19` |
| 10 | — | — | `fastapi.openapi.models` | `140.37` |
| 11 | — | — | `pandas.compat._constants` | `110.68` |
| 12 | — | — | `fastapi.exceptions` | `100.76` |
| 13 | — | — | `scipy.stats._stats_mstats_common` | `94.92` |
| 14 | — | — | `scipy.stats._morestats` | `86.32` |
| 15 | — | — | `scipy.stats._new_distributions` | `79.24` |

After moving `joblib`, `pandas`, `numpy`, `scipy`, `sklearn`, and `pywebpush` into lazy function/warm-up imports (local measurement):
- `import app.bootstrap`: **`0.407 s`**
- `import app.main`: **`2.578 s`** (`sklearn`, `pandas`, `numpy`, `scipy` all `False` in `sys.modules` immediately after import)

## 5. Fresh-Container Benchmark Comparison (`linux/amd64`, `--cpus=0.5 --memory=512m`)

> [!NOTE]
> Measured on **Docker Desktop for Windows** (emulated Linux VM overhead makes cold container startup slower than native Linux cloud nodes). All runs use untagged local image `advisior-backend:spike`.

| Configuration | Image Size | Run | First `/health 200` | `/ready` Fully Warm | Memory (`idle / 512 MiB`) | Target Check (`<= 4 s` / `<= 20 s`) |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| **Before** (`app.main`, no `compileall`, ID `99c1a32dd943`) | `664 MB` | 1 | `38.734 s` | — | `160.6 MiB` (uncapped earlier spike) | **FAIL** (exceeds `10 s` Catalyst limit) |
| Before | `664 MB` | 2 | `33.437 s` | — | — | **FAIL** |
| Before | `664 MB` | 3 | `29.688 s` | — | — | **FAIL** |
| **After** (`app.bootstrap` + lazy imports + `compileall`, ID `337e42b9beaf`) | `816 MB` | 1 | `4.641 s` | `30.0 s` | `153.6 MiB` | `< 10 s` Catalyst limit (cold Docker Desktop disk cache) |
| After | `816 MB` | 2 | **`3.656 s`** | **`19.359 s`** | `148.5 MiB` | **PASS** (`<= 4 s`, `<= 20 s`) |
| After | `816 MB` | 3 | **`3.672 s`** | **`19.031 s`** | `146.4 MiB` | **PASS** (`<= 4 s`, `<= 20 s`) |

Additional spike checks (earlier uncapped `advisior-backend:spike` run):
- Model load & predict (`soil_card`): **`ml_used=True`** (`TOP1: Jowar`) with `scikit-learn==1.9.1`, `numpy==2.4.6`.
- KB & model warm-up: `kb=ready(24)`, `model=ready`.
- Pilot persistence guard (`APP_ENV=production`): `POST /v1/feedback` → `stored=False`; `GET /v1/stats` → `503`.
- Forbidden files in `/app`: **None**.

## 6. `compileall` Benchmark, Footprint & AppSail Disk Reality (Item 4)

Measured empirically with 3 fresh containers each under `--cpus=0.5 --memory=512m` (`linux/amd64`, Docker Desktop Windows):

| Variant | `/opt/venv` + `/app` on disk | Run 1 (`health` / `ready`) | Run 2 (`health` / `ready`) | Run 3 (`health` / `ready`) | Idle Mem |
| --- | ---: | --- | --- | --- | ---: |
| **Whole-venv `compileall`** (`advisior-backend:spike`) | `440 + 20 = 460 MB` (`816 MB` image, `190 MB` compressed) | `4.641 s` / `30.0 s` | **`3.656 s` / `19.359 s`** | **`3.672 s` / `19.031 s`** | `146–154 MiB` |
| **Selective `compileall`** (`/app` + `sklearn`, `scipy`, `pandas`, `numpy`, `fastapi`, `starlette`, `pydantic`, `httpx` only) | `425 + 20 = 445 MB` (`-15 MB`) | `4.454 s` / `> 45 s` (timed out) | `7.234 s` / `> 45 s` (timed out) | `7.532 s` / `> 45 s` (timed out) | `150–155 MiB` |

- **Decision (`compileall`):** **Keep whole-venv `compileall` in `backend/Dockerfile`.** Selective compilation saves only **`15 MB`** on disk while slowing `/ready` warm-up by **`> 25 s`** (exceeding the `> 3 s` threshold to keep whole-venv compile) because Python recompiles transitive dependencies at runtime under `0.5 vCPU`.
- **Plain disk statement (AppSail `App Execution Settings`):**
  - Official Catalyst docs list Memory options **`128, 256, 512 (default), 1024, 2048 MB` (max)** and **default Disk `256 MB`** (increase if `"No space left on device"` occurs; no public upper GB cap is published in the docs snippet).
  - **This image WILL NOT FIT in the default `256 MB` disk** (`460 MB` unpacked venv+app; `816 MB` Docker image usage). Confirm in the India DC Console UI that Disk **`>= 1024 MB`** is selectable; otherwise pivot to Google Cloud Run (`docs/DEPLOY_CLOUDRUN.md`).
- **Export decision:** Keep `sklearn`/`pandas` lazily loaded (no ONNX/numpy export needed for startup speed), unless Catalyst Console rejects `>= 1024 MB` disk.

## 7. Build, Scan & Rollback Commands (Run Only After Gate `READY` + Decision Confirmed)

```bash
docker buildx build --platform linux/amd64 -t advisior-backend:<sha> -t advisior-backend:v1.0.0-rc1 --load backend
docker history advisior-backend:<sha>
# Export filesystem scan via zricethezav/gitleaks
docker run --rm --env-file <prod-env-file> -e X_ZOHO_CATALYST_LISTEN_PORT=9000 -p 9000:9000 advisior-backend:v1.0.0-rc1
docker save -o C:\dev\advisior-backend-v1.0.0-rc1.tar advisior-backend:v1.0.0-rc1
```
