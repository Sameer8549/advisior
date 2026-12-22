# Deployed Environment Record — Zoho Catalyst AppSail India (`docs/DEPLOYED.md`)

> **Environment:** **Development ONLY** (never Production; `v1.0.0-rc1` tag NOT created; WhatsApp strictly `OFF` everywhere).
> **Secrets:** Zero secrets, tokens, or API keys are stored in this document or in `catalyst.json`.

## 1. Deployment Identity

| Field | Value |
| --- | --- |
| **Platform / DC** | Zoho Catalyst AppSail (India DC `--dc in`, org `60074625517`) |
| **Project** | `advisior` (`43505000001127001`) |
| **Service Name** | `advisior-api` (`43505000001133001`, Docker Archive protocol, port `9000`) |
| **Development URL (Backend)** | `https://advisior-api-50049283067.development.catalystappsail.in` |
| **Frontend URL (Cloudflare Pages)** | `https://advisior.pages.dev` *(preview: `https://0bfce8f1.advisior.pages.dev`, same-origin proxy → Development backend)* |
| **Deployed Git SHA** | `19cc13a` (`BUILD_TIME=2026-12-22T02:19:37Z`) |
| **Image (`linux/amd64`)** | `advisior-backend:dev` (`sha256:6475412c50c0e24f6f75f3ce881c29694e16088001a79bfd674a282c38123d68`, `810,426,798` bytes) |
| **Archive (outside repo)** | `C:\dev\advisior-backend-dev.tar` (`188,797,952` bytes / `180.0 MiB`) |
| **Image Security Scans** | `FORBIDDEN_FILES=NONE`; `zricethezav/gitleaks` scanned `8.28 MB` (`/app`) → **`0` leaks found** |
| **Upload Duration** | `1m 36s` (`catalyst deploy --only appsail:advisior-api --verbose`) |
| **Config File** | Secret-free [`catalyst.json`](../catalyst.json) (`.catalystrc` gitignored) |

## 2. App Execution Settings & Env Vars (Names Only)

- **App Execution Settings (confirmed via Console screenshot):**
  - **Memory:** `1024 MB`
  - **Disk:** `1024 MB` *(selected — image is `810.2 MB` uncompressed, will not fit default `256 MB`)*
  - **Port:** `9000`
  - **Startup Command:** `sh -c 'exec /opt/venv/bin/uvicorn app.bootstrap:app --host 0.0.0.0 --port ${X_ZOHO_CATALYST_LISTEN_PORT:-9000}'`
    *(Root cause caught in Catalyst stderr logs: Catalyst overrides `PATH` at launch, dropping `/opt/venv/bin` → `sh: 1: exec: uvicorn: not found`. Also fixed permanently in [`backend/Dockerfile`](../backend/Dockerfile).)*
- **Non-secret Development env vars set:**
  - `APP_ENV=production`, `FRONTEND_ORIGIN=https://advisior.pages.dev`, `DB_PATH=/tmp/advisior.db` *(ephemeral fallback/health check only)*, `STORAGE_BACKEND=catalyst_datastore`, `PERSISTENT_STORE_VERIFIED=true`, `TRUSTED_PROXY_COUNT=1` *(confirmed via live `xff_count=1` on both Wi-Fi and Hotspot)*
  - Data Store env vars (`DATASTORE_*` avoids AppSail reserved `CATALYST` prefix): `DATASTORE_DC=in`, `DATASTORE_PROJECT_ID=43505000001127001`, `DATASTORE_ENVIRONMENT=Development`, plus secret OAuth values entered privately in Console only (`DATASTORE_CLIENT_ID`, `DATASTORE_CLIENT_SECRET`, `DATASTORE_REFRESH_TOKEN`).
  - Feature flags all `false`: `WHATSAPP_ENABLED`, `WHATSAPP_SEND_VOICE_REPLIES`, `EXPERT_REVIEW_ENABLED`, `SENTRY_ENABLED`, `SATELLITE_NDVI_ENABLED`, `SEASON_RISK_ENABLE_RANKING`, `ENABLE_TRENDS_TOOL`, `DEBUG_TOOLS`
  - Provider model IDs: `SARVAM_STT_MODEL`, `SARVAM_TTS_MODEL`, `SARVAM_TTS_SPEAKER`, `SARVAM_TRANSLATE_MODEL`, `GROQ_MODEL_REASONING`, `GROQ_MODEL_FAST`, `GROQ_MODEL_STT`, `GROQ_MODEL_GUARD`
- **Secret env vars (entered privately in Console only):** `SARVAM_API_KEY`, `GNANI_API_KEY`, `GROQ_API_KEY`, `DATA_GOV_IN_API_KEY`
- **New hardening defaults added in `f1bd6c8` (all optional; override via env if desired):**
  - `TTS_CACHE_DIR` (empty → OS temp dir `advisior_tts_cache`; optional cache never crashes requests)
  - `RATE_LIMIT_EXPENSIVE_PER_MIN=10` (applies to `/v1/voice/*`, `/v1/ask`, `/v1/soil-card/*`)
  - In-memory UTC-day provider budgets (**reset on container cold start** until persistent storage exists): `DAILY_BUDGET_SARVAM=200`, `DAILY_BUDGET_GNANI=200`, `DAILY_BUDGET_GROQ=300`, `DAILY_BUDGET_DATA_GOV_IN=500`
  - `PROXY_DEBUG_TOKEN` (empty → `/v1/debug/proxy-hops` returns `404`; requires `DEBUG_TOOLS=true` AND constant-time `X-Proxy-Debug-Token` header)

## 3. Local Container Benchmark (`--cpus=0.5 --memory=512m`, `31ee939` image)

| Run | First `/health 200` | Fully Warm `/ready` | Idle Memory |
| ---: | ---: | ---: | ---: |
| 1 | `3.216 s` | `22.542 s` | `144.7 MiB / 512 MiB` |
| 2 | `3.787 s` | `14.811 s` | `144.4 MiB / 512 MiB` |
| 3 | `3.132 s` | `13.984 s` | `144.2 MiB / 512 MiB` |

## 4. Live Cold-Start & Warm-Up Measurements (Catalyst India DC)

- **Cold start after ~20 min idle (`10:25Z` → `10:57Z`):** first request responded from `app.bootstrap` in **`3.652 s`** (`HTTP 503 warming_up`).
- **Initial post-fix startup (`31ee939`):** `GET /health` `200` in **`1.827 s`**; `GET /ready` all 5 warm-up items `ready` in **`5.01 s`**.
- **Post-redeploy (`f1bd6c8`):** `GET /health` `200` (`0.29 s` warm); `GET /ready` `200` with `version: {"git_sha": "f1bd6c8", "build_time": "2026-12-21T10:35:29Z"}` and all 5 warm-up items `ready`.

## 5. Live Smoke Test Results (`advisior-api` Development)

| Check | Status | Observed Evidence |
| --- | :---: | --- |
| `GET /ready` (5 providers) | **PASS** | `sarvam` (`346–350 ms`), `gnani` (`127 ms`), `groq` (`274–312 ms`, 11 models verified), `open_meteo` (`608–690 ms`), `agmarknet` (`965–996 ms`, `total=14231`) |
| `GET /v1/version` | **PASS** | `git_sha=f1bd6c8`, `build_time=2026-12-21T10:35:29Z`, `rules_version=2026.12.0-todo-verify` |
| `GET /v1/crops` | **PASS** | `HTTP 200`, `count=8` |
| `GET /v1/flags` | **PASS** | All 12 flags `False` |
| WhatsApp (Twilio Sandbox demo, `19cc13a`) | **PASS** *(demo only)* | Opted in via `WHATSAPP_ALLOW_SANDBOX_IN_PROD=true` (default `false`) on Development only. Verified live (`2026-12-22T02:59Z`): `/ready` `200` (`catalyst_datastore_ok`, `0` WhatsApp warnings, `WHATSAPP_PHONE_HASH_SALT` set); `/v1/config/public` (backend & `pages.dev`) returns `enabled:true, mode:"sandbox", number:"14155238886", prefill:"join firm-forget"`; bad-signature `POST /v1/whatsapp/webhook` → `403`; invalid card token → `404`. *(Twilio Sandbox hard limit: 50 msgs/day, 72h join; approved sender still required for Catalyst Production.)* |
| `GET /v1/debug/proxy-hops` (disabled) | **PASS** | Confirmed `HTTP 404` both initially and again after temporary check (`DEBUG_TOOLS=false`, `PROXY_DEBUG_TOKEN` deleted). |
| Proxy-hop check (Wi-Fi + Phone Hotspot) | **PASS** *(with note)* | Clean requests returned `{"xff_count": 1, "forwarding_headers": ["x-forwarded-for"]}` on **both** Wi-Fi and Phone Hotspot (`TRUSTED_PROXY_COUNT=1`). **Security finding:** sending 2-entry and 3-entry spoofed `X-Forwarded-For` headers returned `xff_count: 2` and `3` verbatim (ZGS does not append real IP), so direct traffic to `*.catalystappsail.in` relies on the **Cloudflare Pages Function proxy** (`CF-Connecting-IP` overwrite) plus global daily provider budgets (`DAILY_BUDGET_*`). Hotspot burst hit `{200: 59, 429: 9}` (`Retry-After: 39 s` at `11:32:07Z`); follow-up Wi-Fi check returned `200` at `11:33:10Z` (`63 s` later, after the 39 s window rolled over). |
| Persistent storage (`CatalystDataStoreAdapter`, `74e921e`) | **PASS** | Verified live (`2026-12-22T02:00Z`) on both Catalyst Dev and `https://advisior.pages.dev`: `/ready` `200` (`checks.persistence.status="ok"`, `probe_detail="catalyst_datastore_ok"`, `data_loss_risk=false`); `GET /v1/stats` `200` (`total_feedback: 0` → `1`); `POST /v1/feedback` `200` (`stored: true`, `id="fb_67c9946d67be"`); `pages.dev /v1/stats` `200` (`total_feedback: 1`, `average_rating: 5.0`); `pages.dev /v1/config/public` (`whatsapp.enabled: false`). *(Delete synthetic row `fb_67c9946d67be` in Data Store Console if clean zero stats are desired.)* |
| `POST /v1/recommend` (golden + ML) | **PASS** | **`35/35` golden cases**, **`ml_used=True`** (`Jowar`, `sklearn==1.9.1`, `590 ms`) |
| `GET /v1/weather` | **PASS** | `HTTP 200`, `daily=7`, `source=Open-Meteo` (`765 ms`) |
| `GET /v1/insights` | **PASS** | `HTTP 200`, all 18 keys, `rain_status=ok` (`1394 ms`) |
| `POST /v1/voice/speak` (`f1bd6c8`) | **PASS** | `HTTP 200`, `provider=sarvam`, `521.82 ms`, `90,360` bytes `audio/wav` *(fixed `500` caused by unwritable `/app/app/data/tts_cache`)* |
| `POST /v1/voice/transcribe` (real WAV) | **PASS** | `HTTP 200`, `provider=sarvam`, `232.99 ms`, exact transcript `"Hello farmer, welcome to Crop Advisor."` |
| `POST /v1/ask` SSE | **PASS** | **`first_token=1.94 s`**, **`total=2.46 s`**, grounded PM-KISAN answer with `[scheme:pm_kisan]` |
| `POST /v1/soil-card/parse` (non-soil fixture) | **PASS** *(fixture note)* | `HTTP 200` (`9.30 s`), `{fallback:"manual", fallback_reason:"no_values_extracted"}`. **Root cause:** `backend/tests/fixtures/soil_card.jpg` (`1188x1570`, `329 KB`) is actually `"Rashtriya Avishkar Saptah 2022-23 Guidelines"`, not a real Soil Health Card. Timeout lowered to **`18.0 s`**. |
| `POST /v1/soil-card/parse` (real sample soil report) | **PASS** *(JPEG; WebP rejected)* | Public AgSource sample converted in memory to JPEG (`2.48 s`): **`status="partial"`**, **`ph=6.6`**, **`p=64.0`**, **`k=285.0`**, **`n=null`** (blank `--` on report, flagged in `uncertain_fields`), `confidence=0.69`, `in_memory_only=true`. Raw `.webp` returned `fallback_reason="unreadable_image"` (JPEG/PNG only). *(Unit note: US AgSource reports P/K in `ppm`, whereas Indian Soil Health Cards use `kg/ha`.)* |
| Rate limit burst (`65x /v1/languages`) | **PASS** | `{200: 59, 429: 6}`, `Retry-After: 53` |
| Security headers | **PASS** | `nosniff`, `DENY`, HSTS `max-age=64072000`, `x-request-id`, `referrer-policy` *(ZGS duplicates `nosniff`/`DENY` — harmless)* |
| Cross-origin browser CORS (`OPTIONS`) | **FAIL → FIXED (`advisior.pages.dev`)** | Direct Chromium test from `https://advisior.pages.dev` to `*.catalystappsail.in` failed (`net::ERR_FAILED`, ZGS intercepts `OPTIONS`). **Fixed & verified live (`90d389f`, `3e16981`):** deployed Cloudflare Pages same-origin proxy (`frontend/functions/*`, `frontend/wrangler.toml`, `CSP: connect-src 'self'`). Live Playwright Chromium check on `https://advisior.pages.dev` passed: `/health` `200`, `/ready` `200` (all 5 providers `ok`), `/v1/crops` `200` (`8`), `/v1/config/public` (`enabled:false`), `/v1/whatsapp/webhook` `404`, `POST /v1/recommend` `200` (`Jowar`), `POST /v1/ask` SSE (`first_token=1.33 s`, `total=1.49 s`, `x-accel-buffering: no`), `POST /v1/voice/speak` `200` (`sarvam`, `70,304` b64 chars), `document.cookie=""`, zero CORS/CSP/page errors. |

## 6. Pending Follow-Ups Before Production Promotion

1. **Replace `backend/tests/fixtures/soil_card.jpg`** — synthetic watermarked `kg/ha` Indian SHC fixture created (`158 KB`, gitignored); retry live Sarvam Vision test once upstream latency recovers or with a real anonymized Indian SHC scan.
2. **Simultaneous two-network `429` proof (optional):** re-run `A=429` / `B=200` within the same 30 s window.
3. **`CatalystDataStoreAdapter` (DONE on Development, `2026-12-22`):** live-verified end-to-end on `74e921e` (`catalyst_datastore_ok`, `POST /v1/feedback` `stored: true`, `GET /v1/stats` `200` via both Catalyst Dev and `https://advisior.pages.dev`). Before promoting to **Production**, replicate the 12 Data Store tables in Production and update `DATASTORE_ENVIRONMENT=Production`.
