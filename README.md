<div align="center">

# 🌱 Advisior — Crop Advisor

**A voice-first, multilingual Progressive Web App & WhatsApp advisor giving Indian farmers deterministic crop advice, live weather & sowing windows, Agmarknet mandi prices & MSP, Soil Health Card OCR, grounded AI Q&A, and dynamic shareable crop cards.**

[![Live App](https://img.shields.io/badge/Live%20PWA-advisior.pages.dev-0b7a43?style=for-the-badge&logo=cloudflarepages&logoColor=white)](https://advisior.pages.dev)
[![Backend API](https://img.shields.io/badge/API-Catalyst%20India%20Dev-ffb000?style=for-the-badge&logo=zoho&logoColor=1b1230)](https://advisior-api-50049283067.development.catalystappsail.in/ready)
[![Languages](https://img.shields.io/badge/Languages-5%20(en%20%7C%20kn%20%7C%20hi%20%7C%20te%20%7C%20ta)-3a2fd8?style=for-the-badge)](#supported-languages--crops)
[![Crops](https://img.shields.io/badge/Crops-8%20Deterministic%20Rules-c21555?style=for-the-badge)](#supported-languages--crops)

![React 19](https://img.shields.io/badge/React-19-19c7d9?style=flat-square&logo=react&logoColor=1b1230)
![Vite 8](https://img.shields.io/badge/Vite-8.1.7-646cff?style=flat-square&logo=vite&logoColor=white)
![Tailwind CSS v4](https://img.shields.io/badge/Tailwind-v4-38bdf8?style=flat-square&logo=tailwindcss&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.166.0-009688?style=flat-square&logo=fastapi&logoColor=white)
![Python 3.11](https://img.shields.io/badge/Python-3.11--slim-3776ab?style=flat-square&logo=python&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.9.1-f7931e?style=flat-square&logo=scikitlearn&logoColor=white)
![Catalyst Data Store](https://img.shields.io/badge/Persistence-12%20Catalyst%20Tables-0b7a43?style=flat-square)
![Secrets Scan](https://img.shields.io/badge/Gitleaks-0%20Leaks-b8f04a?style=flat-square&logo=shield&logoColor=1b1230)

[Try Live App](https://advisior.pages.dev) · [System Architecture](#system-architecture) · [Flowcharts](#request--system-flowcharts) · [Features](#features-matrix) · [API Surface](#backend-api-surface) · [Evidence & Benchmarks](#benchmarks--evaluation-evidence) · [Quick Start](#quick-start) · [Docs Index](#documentation-index)

> **College mini-project (HKBK College of Engineering — ISE)** engineered with real live integrations, strict data provenance, honest uncertainty, and zero simulated data.

</div>

---

## Table of Contents

- [Core Principles](#core-principles)
- [Live Deployments & Status](#live-deployments--status)
- [System Architecture](#system-architecture)
- [Request & System Flowcharts](#request--system-flowcharts)
  - [Crop Recommendation & Dynamic Share Card](#a-crop-recommendation--dynamic-share-card-flow)
  - [Ask-the-Advisor Streaming SSE & Safety Guard](#b-ask-the-advisor-streaming-sse--safety-guard)
  - [Fast-Listen Container Startup & Warm-Up](#c-fast-listen-container-startup--warm-up)
  - [WhatsApp Bot Pipeline & Security Controls](#d-whatsapp-bot-pipeline--security-controls)
- [Features Matrix](#features-matrix)
- [Supported Languages & Crops](#supported-languages--crops)
- [Backend API Surface](#backend-api-surface)
- [Persistent Data Layer (12 Tables)](#persistent-data-layer-12-tables)
- [Benchmarks & Evaluation Evidence](#benchmarks--evaluation-evidence)
- [Security, Privacy & Resilience](#security-privacy--resilience)
- [Repository Structure](#repository-structure)
- [Quick Start](#quick-start)
- [Verification & CI Pipeline](#verification--ci-pipeline)
- [Documentation Index](#documentation-index)
- [Honest Limitations & Roadmap](#honest-limitations--roadmap)

---

## Core Principles

1. **Real, never simulated:** No mock or placeholder values exist in production code or UI. Every live metric displays its source and timestamp, or an explicit `"unavailable"` / `"rate_limited"` state.
2. **Deterministic crop ranking:** Crop matching is computed by transparent, versioned rules (`crops.json`). LLMs **never** rank crops and refuse dosing, medical, legal, loan, or price-prediction queries.
3. **Strict 5-language scope:** English (`en`), Kannada (`kn`), Hindi (`hi`), Telugu (`te`), and Tamil (`ta`) — enforced by automated CI parity checks and self-hosted subsetted `@fontsource/anek-*` fonts.
4. **Privacy first (zero PII):** Audio clips, Soil Health Card images, transcripts, and raw phone numbers are processed in memory and never stored or logged. Phone sessions use salted hashes (`WHATSAPP_PHONE_HASH_SALT`).
5. **Fail-closed security & honest degradation:** Missing credentials, invalid webhook signatures, expired media tokens, or unverified persistent stores fail closed rather than silently pretending to succeed.

---

## Live Deployments & Status

> [!NOTE]
> The live environment below runs on **Zoho Catalyst AppSail India (`Development`)** behind a **Cloudflare Pages same-origin proxy**. Catalyst **Production** promotion has intentionally not occurred yet.

| Component | Target / URL | Status | Verified Details |
| :--- | :--- | :---: | :--- |
| **Frontend PWA** | [`https://advisior.pages.dev`](https://advisior.pages.dev) | 🟢 Live | React 19 + Vite 8 + Cloudflare Pages Functions same-origin proxy (`CSP: connect-src 'self'`), `1080×1350` dynamic visual Share Card |
| **Backend API** | [`advisior-api` (Catalyst IN Dev)](https://advisior-api-50049283067.development.catalystappsail.in/ready) | 🟢 Live | FastAPI `linux/amd64` container (`19cc13a`, `1024 MB` RAM / `1024 MB` Disk / Port `9000`), `app.bootstrap` fast-listen launcher |
| **Persistent Store** | Zoho Catalyst Data Store (`dc=in`) | 🟢 Live | `CatalystDataStoreAdapter` verified end-to-end across **12/12 tables** (`probe_detail="catalyst_datastore_ok"`, `POST /v1/feedback` → `stored: true`, `GET /v1/stats` → `200`) |
| **Live Providers** | Sarvam · Gnani · Groq · Open-Meteo · Agmarknet | 🟢 All 5 OK | Verified in `/ready`: `sarvam 242 ms`, `gnani 93 ms`, `groq 276 ms` (11 models), `open_meteo 603 ms`, `agmarknet 872 ms` |
| **WhatsApp Channel** | Twilio Sandbox (`+1 415 523 8886`) | 🟡 Demo Only | Enabled on Dev via opt-in `WHATSAPP_ALLOW_SANDBOX_IN_PROD=true` (default `false`), `X-Twilio-Signature` enforced (`403`), `0` startup warnings. **50 msgs/day cap & 72h join (`join firm-forget`).** |
| **Catalyst Production** | Not yet promoted | ⏳ Pending | Blocked on approved WhatsApp sender (Meta Business Verification / Twilio Prod Sender), Production Data Store tables, and real Indian SHC scan check |

---

## System Architecture

```mermaid
flowchart LR
    subgraph Client["Farmer Device (Browser / PWA)"]
        UI["React 19 + Vite 8 + Tailwind v4<br/>Self-hosted Anek Fonts (5 langs)"]
        SW["Service Worker + Offline Rules<br/>MapLibre Plot Storage (Device-Only)"]
        SHARE["Canvas PNG Generator<br/>1080×1350 Dynamic Share Card"]
    end

    subgraph Edge["Cloudflare Pages Edge (advisior.pages.dev)"]
        STATIC["Static SPA Assets<br/>_headers (CSP: connect-src 'self')"]
        PROXY["Pages Functions Proxy<br/>/v1/*, /health, /ready<br/>CF-Connecting-IP overwrite · Cookie strip"]
    end

    subgraph Backend["Zoho Catalyst AppSail India (linux/amd64, Port 9000)"]
        BOOT["app.bootstrap<br/>Instant /health 200 · Background Load"]
        MW["Security, Rate-Limit & Budget Middleware<br/>Global Redacted Exception Handler"]
        CORE["FastAPI Core (17 Routers)<br/>Rules Engine · ML Adjustment · Ask SSE<br/>Voice · Soil OCR · Insights · Mandi · Planner"]
        WA["WhatsApp Bot (Twilio & Meta)<br/>HMAC-SHA1 Sig Check · Signed Card PNGs"]
    end

    subgraph Storage["Persistence Layer (Zero-PII)"]
        DS["Zoho Catalyst Data Store (IN)<br/>REST + ZCQL POST /query (12 Tables)<br/>OAuth2 Refresh Token Cache"]
        SQL["SQLite Fallback (Local Dev)"]
    end

    subgraph External["External Live Providers"]
        SARVAM["Sarvam AI<br/>STT · TTS · Translate · Vision OCR"]
        GNANI["Gnani Vachana<br/>Indic STT/TTS Backup"]
        GROQ["Groq<br/>LLM Streaming · Guard · Whisper STT"]
        METEO["Open-Meteo<br/>Split Forecast & Archive Breakers"]
        GOV["data.gov.in / Agmarknet<br/>Live Mandi Prices & APY Yield"]
        CDSE["CDSE Sentinel-2 (Flagged)<br/>10 m NDVI with Cloud Gaps"]
    end

    TWILIO["Twilio WhatsApp Sandbox<br/>(Webhook POST / Signed Media GET)"]

    UI --> STATIC
    UI --> PROXY
    UI --> SW
    UI --> SHARE
    PROXY -->|"HTTPS + Stream SSE"| BOOT
    TWILIO -->|"X-Twilio-Signature"| BOOT
    BOOT --> MW --> CORE
    MW --> WA
    CORE --> DS
    WA --> DS
    CORE -.->|"dev only"| SQL
    CORE --> SARVAM
    CORE --> GNANI
    CORE --> GROQ
    CORE --> METEO
    CORE --> GOV
    CORE -.->|"SATELLITE_NDVI_ENABLED"| CDSE
    WA --> CORE
    WA -->|"Outbound Replies & Cards"| TWILIO
```

> **Why the Cloudflare Pages Function proxy?** Zoho Catalyst's `ZGS` edge intercepts cross-origin `OPTIONS` preflight requests before FastAPI sees them and passes client-supplied `X-Forwarded-For` verbatim. Routing `/v1/*`, `/health`, and `/ready` through [`frontend/functions/`](frontend/functions/) gives strict `connect-src 'self'`, strips upstream cookies, preserves unbuffered SSE streaming, and prevents direct client-IP spoofing on the public web app. See [`docs/DEPLOY_FRONTEND.md`](docs/DEPLOY_FRONTEND.md).

---

## Request & System Flowcharts

### A. Crop Recommendation & Dynamic Share Card Flow

```mermaid
sequenceDiagram
    actor F as Farmer (Phone / Desktop)
    participant UI as Advisior PWA
    participant API as FastAPI Backend
    participant EXT as Open-Meteo & Agmarknet
    participant DS as Catalyst Data Store

    F->>UI: Voice / Tap 4 Answers (+ optional Soil Card / GPS)
    UI->>API: POST /v1/recommend
    API->>API: Deterministic Rules Engine (crops.json)
    API->>API: Guarded ML Check (skipped if soil_test supplied)
    API-->>UI: Top 3 Crops + Fit Score + Reasons + Warnings
    par Live Context
        UI->>API: GET /v1/weather (rounded coords)
        UI->>API: GET /v1/insights (rain history, MSP, mandi, risk)
        API->>EXT: Circuit-broken + single-flight requests
        EXT-->>API: Live JSON + fetched_at timestamps
        API->>DS: Cache immutable archive blocks
        API-->>UI: Live blocks (or honest unavailable/rate_limited)
    end
    F->>UI: Tap "Share"
    UI->>UI: Serialize CropPlant SVG + Dynamic Stats -> 1080×1350 PNG
    alt Mobile Web Share API
        UI->>F: Native Share Sheet (PNG + Localized Summary + App Link)
    else Desktop Fallback
        UI->>F: Auto-download PNG + Open WhatsApp + Copy Link Button
    end
```

### B. Ask-the-Advisor Streaming SSE & Safety Guard

```mermaid
flowchart TD
    Q["Farmer Question<br/>(Text or Voice -> STT)"] --> GUARD{"Input Safety Guard<br/>(Dosing / Medical / Legal /<br/>Loan / Price Prediction?)"}
    GUARD -->|"Out of scope"| REFUSE["Safe Localized Refusal<br/>+ Redirect to KVK / Expert"]
    GUARD -->|"Safe farming query"| KB["Wait for KB Index (24 chunks)<br/>(503 warming_up if still loading)"]
    KB --> CTX["Assemble Grounded Context:<br/>Retrieved Chunks + Crop Match +<br/>Schemes + Weather / MSP"]
    CTX --> LLM["Groq Streaming SSE<br/>(first token ~1.3–1.9 s)"]
    LLM --> OUT["Stream Localized Tokens<br/>with Inline Citations [scheme:...]"]
    OUT --> END["Persist ZERO text/PII<br/>Client renders audio via TTS"]
```

### C. Fast-Listen Container Startup & Warm-Up

```mermaid
stateDiagram-v2
    [*] --> Bootstrap: uvicorn app.bootstrap:app (port 9000)
    Bootstrap --> HealthOK: GET /health -> 200 (< 4 s @ 0.5 vCPU)
    Bootstrap --> Warming: Background thread imports app.main
    Warming --> SyncRules: Load crops.json synchronously
    SyncRules --> BGTasks: Parallel background warm-up
    state BGTasks {
        [*] --> ProbeDB: Storage / Catalyst Data Store probe
        [*] --> LoadML: Load scikit-learn 1.9.1 model
        [*] --> LoadKB: Load 24-chunk KB index
        [*] --> ValidateProv: Probe 5 providers (timeout-capped)
    }
    BGTasks --> Ready: GET /ready -> 200 (all required checks OK)
    BGTasks --> Degraded: GET /ready -> 503 (e.g. Data Store / KB error)
    Warming --> Failed: Import error surfaced in /ready (never crash-loops)
```

### D. WhatsApp Bot Pipeline & Security Controls

```mermaid
flowchart LR
    IN["POST /v1/whatsapp/webhook<br/>(Twilio or Meta Cloud API)"] --> SIG{"Constant-Time<br/>HMAC Signature Valid?"}
    SIG -->|"No"| R403["403 Forbidden<br/>(Logged, no payload)"]
    SIG -->|"Yes"| TYPE{"Status Callback<br/>Only?"}
    TYPE -->|"Yes"| ACK200["200 OK Immediate"]
    TYPE -->|"No"| IDEM{"Claim Message ID<br/>(Catalyst Data Store)"}
    IDEM -->|"Duplicate"| ACK200
    IDEM -->|"New"| CAP{"STOP / Opt-Out?<br/>24h Window & Monthly Cap?"}
    CAP -->|"Blocked"| STOP["Honest Cap / Opt-Out Notice<br/>(No retry loop)"]
    CAP -->|"Allowed"| ROUTE{"Input Type"}
    ROUTE -->|"OGG/Opus Voice"| STT["In-Memory STT +<br/>Confirm Before Acting"]
    ROUTE -->|"Location Pin"| WX["Weather + Outlook + Mandi"]
    ROUTE -->|"Buttons / Flow"| FLOW["5-Lang Guided<br/>Find My Crop"]
    ROUTE -->|"Free Question"| ASK["Grounded /v1/ask<br/>+ Safety Rules"]
    STT & WX & FLOW & ASK --> CARD["Optional HMAC-Signed<br/>GET /v1/whatsapp/card/<token>.png<br/>(Exact-regex rate-limit exemption)"]
    CARD --> SEND["Send Reply (No 4xx retry)<br/>Update Salted-Hash Session"]
```

---

## Features Matrix

| Feature | Status | Details |
| :--- | :---: | :--- |
| **Voice-first 5-language UX** | ✅ Live | Sarvam AI primary + Gnani Vachana & Groq Whisper fallbacks; browser fallback on provider failure |
| **Deterministic Crop Ranking** | ✅ Live | 8 crops ranked by transparent rules (`crops.json`), golden-tested `35/35`, tie-aware Compare sheet |
| **Guarded ML Adjustment** | ✅ Live | Legacy baseline (`sklearn==1.9.1`) skipped when farmer supplies `soil_test`; Season-Risk HGB display-only |
| **Live Weather & Sowing Windows** | ✅ Live | Open-Meteo 7-day forecast + 30-year rainfall archive with separate circuit breakers, single-flight caching & deadline caps |
| **Agmarknet Mandi & MSP History** | ✅ Live | Official `data.gov.in` mandi snapshots + MSP/FRP notifications + Income History comparison card |
| **Soil Health Card OCR** | ✅ Live | In-memory image extraction (JPEG/PNG, `18 s` timeout, manual confirmation — never stored) |
| **Grounded Ask-the-Advisor (SSE)** | ✅ Live | Streaming responses with inline `[scheme:...]` citations and strict safety refusals |
| **Dynamic Visual Share Card** | ✅ Live | `1080×1350` PNG poster with live CropPlant SVG, stats, Mandi/MSP, Weather, Soil Test & `advisior.pages.dev` deep link |
| **My Fields Planner & Check-ins** | ✅ Live | Saved fields, stage actions, season history, `.ics` calendar export, backed by Catalyst Data Store |
| **Offline PWA & Self-Hosted Fonts** | ✅ Live | Service Worker cache, offline deterministic ranking, subsetted `@fontsource/anek-*` fonts (zero Google Fonts CDN) |
| **WhatsApp Bot (Twilio / Meta)** | 🟡 Demo (Dev) | Guided flow, voice notes, location, Ask Q&A, signed card PNGs, `STOP`/`START`/delete-my-data; Twilio Sandbox on Dev only |
| **Satellite NDVI Plot Check** | 🚩 Flagged OFF | MapLibre polygon drawing + CDSE Sentinel-2 10 m NDVI with cloud gaps; device-only polygons |
| **Expert Review Workbench** | 🚩 Flagged OFF | Token-gated review workflow, audit trail, sign-off records for agricultural experts |
| **Web Push Reminders** | 🚩 Flagged OFF | Requires `VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY` + verified persistent store |
| **3D Soil Cross-Section** | ⛔ Removed | Deliberately removed by owner decision on `2026-12-20`; replaced by accessible soil-data panels |

---

## Supported Languages & Crops

### Strict 5 Languages
| Code | Language | Native Name | Font Package |
| :---: | :--- | :--- | :--- |
| `en` | English | English | `@fontsource/anek-latin` |
| `kn` | Kannada | ಕನ್ನಡ | `@fontsource/anek-kannada` |
| `hi` | Hindi | हिन्दी | `@fontsource/anek-devanagari` |
| `te` | Telugu | తెలుగు | `@fontsource/anek-telugu` |
| `ta` | Tamil | தமிழ் | `@fontsource/anek-tamil` |

### 8 Supported Crops (`crops.json`)
| ID | Crop | English | Kannada | Hindi | Telugu | Tamil |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `tur` | Tur | Pigeon pea | ತೊಗರಿ | अरहर | కంది | துவரை |
| `jowar` | Jowar | Sorghum | ಜೋಳ | ज्वार | సొర్ఘం | சோளம் |
| `cotton` | Cotton | Cotton | ಹತ್ತಿ | कपास | పత్తి | பருத்தி |
| `rice` | Rice | Paddy / Rice | ಭತ್ತ | धान | వరి / బియ్యం | நெல் / அரிசி |
| `maize` | Maize | Maize | ಮೆಕ್ಕೆಜೋಳ | मक्का | మొక్కజొన్న | சோளம் |
| `ragi` | Ragi | Finger millet | ರಾಗಿ | रागी | చిరుమణి | தினை |
| `groundnut` | Groundnut | Groundnut | ಕಡಲೆಕಾಯಿ | मूंगफली | వేరుశనగ | நிலக்கடலை |
| `sugarcane` | Sugarcane | Sugarcane | ಕಬ್ಬು | गन्ना | చెరకు | கரும்பு |

---

## Backend API Surface

17 FastAPI routers under [`backend/app/routers/`](backend/app/routers/) (44 OpenAPI endpoints verified with `scripts/check_no_simulation.py`):

| Group | Router(s) | Key Endpoints & Notes |
| :--- | :--- | :--- |
| **Health & Meta** | `health.py`, `flags.py`, `languages.py` | `GET /health`, `GET /ready` (probes rules, ML, KB, DB, `persistence`, 5 providers), `GET /v1/version`, `GET /v1/flags`, `GET /v1/config/public`, `GET /v1/languages` |
| **Core Agronomy** | `crops.py`, `soil.py`, `soil_card.py` | `GET /v1/crops`, `POST /v1/recommend`, `POST /v1/soil-card/parse` (expensive limiter `10/min`, `18 s` timeout, in-memory only) |
| **Live Context** | `weather.py`, `insights.py`, `mandi.py`, `ndvi.py` | `GET /v1/weather`, `GET /v1/insights` (18 keys, 20 s deadline), `GET /v1/mandi`, `POST /v1/field/ndvi` (flagged) |
| **Voice & AI** | `voice.py`, `ask.py` | `POST /v1/voice/transcribe`, `POST /v1/voice/speak` (`{fallback:"browser"}` on error), `POST /v1/ask` (SSE streaming, expensive limiter `10/min`) |
| **Fields & Community** | `planner.py`, `push.py`, `community.py` | Saved fields CRUD, season history, `.ics` export, `POST /v1/feedback` (honest `stored` flag), `GET /v1/stats`, `GET /v1/share/text` (5-lang options + `app_url`), `GET /v1/kvk` |
| **Channel & Review** | `whatsapp.py`, `review.py` | `GET/POST /v1/whatsapp/webhook`, `GET /v1/whatsapp/card/{token}.png` *(mounted only when `WHATSAPP_ENABLED=true`)*, `/v1/review/*` *(flagged)* |

---

## Persistent Data Layer (12 Tables)

Implemented in [`backend/app/services/catalyst_datastore.py`](backend/app/services/catalyst_datastore.py) using Zoho Catalyst Data Store REST (`/table/{table}/row`) and official ZCQL (`POST /query`), with cached OAuth 2.0 refresh tokens, automatic `401` retry, ZCQL escaping, and secret redaction. Uses `DATASTORE_*` env vars to avoid AppSail's reserved `CATALYST_` prefix.

| Domain | Tables |
| :--- | :--- |
| **Field Planner** | `saved_fields`, `field_action_states`, `field_season_history` |
| **Notifications & Feedback** | `push_subscriptions`, `feedback` |
| **Historical Cache** | `insights_archive_cache` |
| **WhatsApp State (Zero-PII)** | `whatsapp_sessions` *(salted hash)*, `whatsapp_seen_messages` *(idempotency)*, `whatsapp_outbound_usage` *(monthly cap)* |
| **Expert Review Workbench** | `expert_review_items`, `expert_review_audit`, `expert_review_signoff` |

Full column schemas and verification steps: [`docs/CATALYST_DATASTORE.md`](docs/CATALYST_DATASTORE.md).

---

## Benchmarks & Evaluation Evidence

All charts below are generated directly from verified repository artifacts (`docs/report_figures/`):

| System Latency & SLO | Mobile Lighthouse |
| :---: | :---: |
| ![Performance Latency Chart](docs/report_figures/performance_latency_chart.svg) | ![Lighthouse Scores Chart](docs/report_figures/lighthouse_scores_chart.svg) |

| Ask-the-Advisor Evaluation | Voice Accuracy |
| :---: | :---: |
| ![Ask Evaluation Chart](docs/report_figures/ask_eval_chart.svg) | ![Voice Accuracy Chart](docs/report_figures/voice_accuracy_chart.svg) |

| Season-Risk Model Validation (`LOYO` & `LDGO`) | Reference Architecture Diagram |
| :---: | :---: |
| ![Model Validation Chart](docs/report_figures/model_validation_chart.svg) | ![Architecture Diagram](docs/report_figures/architecture_diagram.svg) |

> **Honest verification snapshot:**
> - **Latest live Catalyst Dev (`19cc13a`, `2026-12-22T02:59Z`):** `/ready` `200`, `catalyst_datastore_ok`, `35/35` golden cases (`ml_used=true`), Ask SSE `first_token=1.33–1.94 s`, `voice/speak` `522 ms`, `voice/transcribe` `233 ms`, cold start `3.65 s`.
> - **Season-Risk Model (`docs/MODEL_CARD.md`):** `hist_gradient_boosting` (`4,386` rows, `36` districts, `1997–2014`) did **not** beat both baselines in both LOYO and LDGO — therefore kept strictly **display-only** (`applied_to_ranking=false`).
> - **Full gate snapshot (`docs/TEST_RESULTS.md`, `2026-12-19`):** Lighthouse mobile `perf=99, a11y=100, best-practices=100, seo=91`; `tsc`, `vitest`, `build`, `language scope`, `openapi types`, `no simulation` **PASS**. Several earlier checks (`ruff`, `pip-audit`, `pnpm audit`, Playwright matrix, live pytest) need a single clean consolidated re-run — see [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md).

---

## Security, Privacy & Resilience

- **Secret hygiene:** `zricethezav/gitleaks` scanned exported container `/app` (`8.28 MB`) → **`0` leaks found**; `scripts/check_secrets.py` verifies tracked files and full git history.
- **Webhook integrity:** Constant-time `X-Twilio-Signature` (HMAC-SHA1 against configured `WHATSAPP_PUBLIC_BASE_URL`, never request headers) and Meta `X-Hub-Signature-256`; forged webhooks rejected with `403`.
- **Stateless signed card URLs:** HMAC tokens require `WHATSAPP_MEDIA_SIGNING_SECRET` (`≥32` chars, supports rotation via `*_PREVIOUS`); rate-limit exemption matches **exact full-path regex** (`/v1/whatsapp/card/<token>.png`).
- **Edge protection:** Cloudflare Pages Function strips upstream `Set-Cookie`, enforces `CSP: connect-src 'self'`, and overwrites client IP via `CF-Connecting-IP` (mitigating Catalyst `ZGS` verbatim `X-Forwarded-For` passthrough).
- **Cost & abuse controls:** Strict per-endpoint expensive limits (`10/min` on voice, Ask, soil-card), global UTC-day provider caps (`DAILY_BUDGET_*`), WhatsApp monthly cap (`800/month`), and `25 s` max request deadlines.
- **Honest error handling:** Global FastAPI exception handler returns generic JSON + `request_id` (no stack traces) and logs only secret-redacted single-line details.
- **Non-root minimal container:** Multi-stage `python:3.11-slim`, `requirements.prod.txt` only, precompiled bytecode, runs as `appuser`, `.dockerignore` excludes `.env*`, `*.db`, `tests`, `docs`, `scripts`, caches.

---

## Repository Structure

```text
advisior/
├── AGENTS.md                       # Permanent engineering, data, privacy & safety rules
├── PROGRESS.md                     # Detailed phase implementation log
├── README.md                       # This overview, architecture & flowcharts
├── catalyst.json                   # Secret-free Zoho Catalyst AppSail config (port 9000)
├── .gitleaks.toml                  # Secret-scan allowlist (test fixtures only)
├── .github/workflows/              # CI & nightly live-check workflows
├── backend/
│   ├── Dockerfile                  # Multi-stage linux/amd64 image (app.bootstrap entrypoint)
│   ├── requirements.prod.txt       # Pinned runtime-only dependencies
│   ├── requirements-dev.txt        # Dev, lint, audit & test dependencies
│   ├── .env.example                # Local env template (names only)
│   ├── .env.production.example     # Production env template (all optional flags OFF)
│   ├── app/
│   │   ├── bootstrap.py            # Fast-listen ASGI launcher (< 4 s /health)
│   │   ├── main.py                 # App factory, background warm-up & router mounting
│   │   ├── config.py               # Pydantic settings & fail-closed validators
│   │   ├── middleware.py           # Security headers, rate limiting & exact card regex
│   │   ├── providers/              # Sarvam, Gnani, Groq, Open-Meteo, Agmarknet
│   │   ├── routers/                # 17 modular FastAPI routers
│   │   └── services/               # Rules, ML, Ask, Voice, Soil OCR, Catalyst Data Store, WhatsApp
│   └── tests/                      # Unit, golden (35 cases), WhatsApp & live-budget tests
├── frontend/
│   ├── functions/                  # Cloudflare Pages Function same-origin proxy
│   ├── public/                     # _headers (CSP), sw.js, manifest
│   ├── wrangler.toml               # Secret-free Cloudflare Pages config
│   ├── src/
│   │   ├── api/                    # Typed client, generated OpenAPI types & public config hook
│   │   ├── components/             # Bottom sheets, plants SVG, charts, WhatsApp cards
│   │   ├── engine/                 # Offline rules, compare logic, dynamic 1080×1350 shareCard
│   │   ├── i18n/                   # Strict 5-language JSON catalogs (en, kn, hi, te, ta)
│   │   ├── screens/                # 11 modular PWA screens
│   │   └── tests/                  # Vitest suites (i18n, shareCard, proxy, WhatsApp gates)
│   └── e2e/                        # Playwright suites (a11y, overlap, sheets, contrast, baselines)
├── ml/                             # Training scripts, dataset cards & LOYO/LDGO metrics
├── load/                           # Locust load-test profile
├── scripts/                        # Setup, verification, OpenAPI codegen, Data Store & WA tunnel tools
└── docs/                           # Architecture, deployment, spike, audit & report docs
```

---

## Quick Start

### 1. Local Windows Development (Recommended Outside OneDrive)
```powershell
git clone https://github.com/Sameer8549/advisior.git C:\dev\advisior
cd C:\dev\advisior
Copy-Item backend\.env.example backend\.env   # fill SARVAM, GNANI, GROQ, DATA_GOV_IN keys
powershell -ExecutionPolicy Bypass -File scripts/setup_windows.ps1
```
Run frontend + backend together:
```powershell
cd frontend
pnpm dev:all
```

### 2. Build & Run the Production Backend Container (`linux/amd64`)
```powershell
docker buildx build --platform linux/amd64 `
  --build-arg GIT_SHA=$(git rev-parse --short HEAD) `
  --build-arg BUILD_TIME=$(Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ") `
  -t advisior-backend:dev --load backend

docker run --rm --cpus=0.5 --memory=512m `
  --env-file backend/.env.production.local `
  -e X_ZOHO_CATALYST_LISTEN_PORT=9000 `
  -p 9000:9000 advisior-backend:dev
```

### 3. Deploy Frontend (`https://advisior.pages.dev`)
```powershell
cd C:\dev\advisior\frontend
$env:VITE_API_URL = '/'
pnpm build
npx wrangler pages deploy dist --project-name advisior --branch main
```

### 4. Local Twilio WhatsApp Sandbox Session (With Webhook-Only Tunnel)
```powershell
cd C:\dev\advisior
.\scripts\wa_session.ps1
```

---

## Verification & CI Pipeline

| Command | Purpose |
| :--- | :--- |
| `powershell -File scripts/verify_windows.ps1` | Runs full gate (`scripts/collect_results.py`) and regenerates [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md) |
| `python scripts/check_no_simulation.py` | Blocks mock/placeholder patterns & verifies frontend API paths against OpenAPI |
| `python scripts/check_language_scope.py` | Enforces strict 5-language scope (`en`, `kn`, `hi`, `te`, `ta`) |
| `python scripts/check_secrets.py` | Scans tracked files and full git history for leaked secrets or `.env` files |
| `python scripts/verify_catalyst_datastore.py` | Live smoke test of all 12 Catalyst Data Store tables + `feedback` round-trip |
| `cd frontend && pnpm exec tsc --noEmit && pnpm exec vitest run` | TypeScript strict check + unit test suites |

---

## Documentation Index

- **Deployment & Operations:** [`DEPLOYED.md`](docs/DEPLOYED.md) · [`DEPLOY.md`](docs/DEPLOY.md) · [`DEPLOY_FRONTEND.md`](docs/DEPLOY_FRONTEND.md) · [`CATALYST_DATASTORE.md`](docs/CATALYST_DATASTORE.md) · [`PRE_DEPLOY_CHECKLIST.md`](docs/PRE_DEPLOY_CHECKLIST.md) · [`SLO.md`](docs/SLO.md) · [`RUN_ON_LAPTOP.md`](docs/RUN_ON_LAPTOP.md)
- **Product & Channels:** [`FEATURES.md`](docs/FEATURES.md) · [`PROVIDERS.md`](docs/PROVIDERS.md) · [`WHATSAPP.md`](docs/WHATSAPP.md) · [`WHATSAPP_TEST.md`](docs/WHATSAPP_TEST.md) · [`SATELLITE_SPIKE.md`](docs/SATELLITE_SPIKE.md) · [`PHONE_TESTING.md`](docs/PHONE_TESTING.md)
- **Quality, Data & ML:** [`TEST_RESULTS.md`](docs/TEST_RESULTS.md) · [`MODEL_CARD.md`](docs/MODEL_CARD.md) · [`ASK_EVAL.md`](docs/ASK_EVAL.md) · [`VOICE_REPORT.md`](docs/VOICE_REPORT.md) · [`DATA_SOURCES.md`](docs/DATA_SOURCES.md) · [`SIMULATION_AUDIT.md`](docs/SIMULATION_AUDIT.md) · [`KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md)
- **Ethics, Study & Report:** [`ETHICS_AND_LIMITATIONS.md`](docs/ETHICS_AND_LIMITATIONS.md) · [`LICENSES.md`](docs/LICENSES.md) · [`USER_STUDY.md`](docs/USER_STUDY.md) · [`REPORT_NOTES.md`](docs/REPORT_NOTES.md) · [`DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md)

---

## Honest Limitations & Roadmap

- **Not a substitute for agronomist advice:** All recommendations, mandi snapshots, weather windows, and scheme summaries are informational estimates — farmers should verify decisions with their nearest ICAR Krishi Vigyan Kendra (KVK).
- **Before Catalyst Production promotion:**
  1. Replace the Twilio Sandbox demo (`50 msgs/day`, 72 h join) with an approved WhatsApp sender (Meta Business Verification or Twilio Production Sender).
  2. Replicate the 12 Data Store tables in Catalyst `Production` and switch `DATASTORE_ENVIRONMENT=Production`.
  3. Complete live verification with a real anonymized Indian Soil Health Card (`kg/ha` units).
  4. Run a consolidated single-commit `scripts/collect_results.py` pass across all lint, audit, live, Playwright, and Lighthouse gates.
- **Academic Attribution:** Built as an ISE mini-project at **HKBK College of Engineering, Bengaluru**. Open-source data licenses and attributions are catalogued in [`docs/LICENSES.md`](docs/LICENSES.md) and [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).
